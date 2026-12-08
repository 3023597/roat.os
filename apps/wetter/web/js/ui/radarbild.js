// Radarbilder aus den echten RV-HDF5-Daten selbst rendern (eigene Farbskala, exakt umprojiziert auf Web-Mercator).
// Vergangenheit: _000-Bild älterer RV-Pakete (composite_rv_YYYYMMDD_HHMM.tar), Zukunft: Vorhersagebilder des neuesten Pakets.
import { holen } from '../core/net.js';
import { tarEintraege } from '../core/archiv.js';
import { dekodiereRvBild, stereVorwaerts, istNodata } from '../core/radar.js';

const BASIS = 'https://opendata.dwd.de/weather/radar/composite/rv/';
// Ausschnitt (umschließt das DWD-Gitter)
export const RAHMEN = { w: 1.2, e: 19.0, s: 45.5, n: 56.05 };
const merc = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
const invMerc = y => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180 / Math.PI;

// Farbskala mm/h: 0,1 · 1 · 5 · 10 · 30 · 75+ (Cyan, Grün, Gelb, Orange, Rot, Magenta)
const STUFEN = [[0.1, [63, 211, 255]], [1, [46, 230, 138]], [5, [255, 226, 61]], [10, [255, 159, 28]], [30, [255, 61, 61]], [75, [224, 64, 251]]];
const PALETTE = (() => { // 0..150 mm/h in 0,1-Schritten -> RGBA
  const p = new Uint8ClampedArray(1501 * 4);
  for (let i = 0; i <= 1500; i++) {
    const v = i / 10;
    if (v < 0.1) continue;
    let k = STUFEN.length - 1; while (k > 0 && v < STUFEN[k][0]) k--;
    const [g0, c0] = STUFEN[k], [g1, c1] = STUFEN[Math.min(k + 1, STUFEN.length - 1)];
    const t = k === STUFEN.length - 1 ? 0 : Math.min(1, Math.log(v / g0) / Math.log(g1 / g0));
    for (let j = 0; j < 3; j++) p[i * 4 + j] = c0[j] + (c1[j] - c0[j]) * t * 0.6;
    p[i * 4 + 3] = Math.min(235, 150 + v * 12);
  }
  return p;
})();

let indexKarte = null, kartenSchluessel = '';
function baueIndex(bild, W, H) {
  const key = [bild.proj.x_0, bild.proj.y_0, bild.xsize, bild.ysize, W, H].join('|');
  if (indexKarte && kartenSchluessel === key) return indexKarte;
  const idx = new Int32Array(W * H).fill(-1);
  const y0 = merc(RAHMEN.n), y1 = merc(RAHMEN.s);
  for (let r = 0; r < H; r++) {
    const lat = invMerc(y0 + (y1 - y0) * (r + 0.5) / H);
    for (let c = 0; c < W; c++) {
      const lon = RAHMEN.w + (RAHMEN.e - RAHMEN.w) * (c + 0.5) / W;
      const p = stereVorwaerts(lat, lon, bild.proj);
      const gc = Math.floor(p.x / bild.xscale), gr = Math.floor(-p.y / bild.yscale);
      if (gc >= 0 && gc < bild.xsize && gr >= 0 && gr < bild.ysize) idx[r * W + c] = gr * bild.xsize + gc;
    }
  }
  indexKarte = idx; kartenSchluessel = key;
  return idx;
}

async function bildZuUrl(bild, W, H) {
  const idx = baueIndex(bild, W, H);
  const out = new ImageData(W, H), d = out.data, werte = bild.werte;
  for (let i = 0; i < idx.length; i++) {
    const g = idx[i]; if (g < 0) continue;
    const roh = werte[g];
    if (istNodata(roh, bild.nodata)) { d[i * 4] = 120; d[i * 4 + 1] = 140; d[i * 4 + 2] = 170; d[i * 4 + 3] = 18; continue; }
    if (roh === bild.undetect) continue;
    const mmh = (roh * bild.gain + bild.offset) * 12;
    if (mmh < 0.1) continue;
    const k = Math.min(1500, Math.round(mmh * 10)) * 4;
    d[i * 4] = PALETTE[k]; d[i * 4 + 1] = PALETTE[k + 1]; d[i * 4 + 2] = PALETTE[k + 2]; d[i * 4 + 3] = PALETTE[k + 3];
  }
  const cv = new OffscreenCanvas(W, H); cv.getContext('2d').putImageData(out, 0, 0);
  const blob = await cv.convertToBlob({ type: 'image/png' });
  return URL.createObjectURL(blob);
}

const urlCache = new Map(); // Zeit -> ObjectURL (Vergangenheit ändert sich nicht)

// Erzeugt die Bilder −90 min … +120 min (10-min-Raster) relativ zum neuesten RV-Paket. Jedes Bild: {zeit, vorlauf, url|null}
export async function radarFramesRendern({ breite = 760, fortschritt } = {}) {
  const yspan = merc(RAHMEN.n) - merc(RAHMEN.s), xspan = (RAHMEN.e - RAHMEN.w) * Math.PI / 180;
  const W = breite, H = Math.round(breite * yspan / xspan);
  const neu = await holen(BASIS + 'composite_rv_LATEST.tar', { maxAge: 240, art: 'bytes' });
  const eintraege = tarEintraege(neu.daten).filter(e => /hd5$/.test(e.name));
  const basisName = eintraege[0]?.name.match(/composite_rv_(\d{8})_(\d{4})/);
  if (!basisName) throw new Error('RV-Paket ohne Bilder');
  const bz = basisName[1] + basisName[2];
  const basis = new Date(Date.UTC(+bz.slice(0, 4), +bz.slice(4, 6) - 1, +bz.slice(6, 8), +bz.slice(8, 10), +bz.slice(10, 12)));
  const frames = [];
  for (let m = -90; m <= 120; m += 10) frames.push({ zeit: new Date(basis.getTime() + m * 60e3), vorlauf: m });
  const ergebnis = [];
  let n = 0;
  for (const f of frames) {
    n++;
    const ziel = f.zeit.getTime();
    const key = ziel <= basis.getTime() ? 'a' + ziel : 'v' + basis.getTime() + '_' + ziel;
    if (urlCache.has(key)) { ergebnis.push({ ...f, url: urlCache.get(key) }); continue; }
    try {
      let bytes;
      if (ziel <= basis.getTime()) {
        const t = new Date(ziel);
        const name = `composite_rv_${t.toISOString().slice(0, 10).replace(/-/g, '')}_${t.toISOString().slice(11, 16).replace(':', '')}`;
        if (ziel === basis.getTime()) bytes = eintraege.find(e => /_000-hd5$/.test(e.name))?.daten;
        else {
          const alt = await holen(BASIS + name + '.tar', { maxAge: 7 * 86400, art: 'bytes' });
          bytes = tarEintraege(alt.daten).find(e => /_000-hd5$/.test(e.name))?.daten;
        }
      } else {
        const vl = Math.round((ziel - basis.getTime()) / 60000);
        bytes = eintraege.find(e => e.name.endsWith(`_${String(vl).padStart(3, '0')}-hd5`))?.daten;
      }
      if (!bytes) { ergebnis.push({ ...f, url: null }); continue; }
      const bild = await dekodiereRvBild(bytes);
      const url = await bildZuUrl(bild, W, H);
      urlCache.set(key, url);
      ergebnis.push({ ...f, url });
    } catch { ergebnis.push({ ...f, url: null }); }
    fortschritt?.(n / frames.length);
  }
  // Alte Vorhersage-URLs freigeben
  for (const [k, u] of urlCache) if (k.startsWith('v') && !k.startsWith('v' + basis.getTime())) { URL.revokeObjectURL(u); urlCache.delete(k); }
  return { frames: ergebnis, basis, koordinaten: [[RAHMEN.w, RAHMEN.n], [RAHMEN.e, RAHMEN.n], [RAHMEN.e, RAHMEN.s], [RAHMEN.w, RAHMEN.s]] };
}
