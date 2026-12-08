// DWD-Radarkomposit RV (Analyse + Vorhersage bis +120 min) – seit 2026 als ODIM-HDF5 im TAR.
// /weather/radar/composite/rv/composite_rv_LATEST.tar enthält 25 Dateien *_000-hd5 … *_120-hd5.
// Werte: quantity ACRR (mm je 5 min) = roh * gain + offset; nodata/undetect beachten.
import { tarEintraege } from './archiv.js';

let h5mod = null;
// nodata ist im HDF5 als Gleitkommazahl abgelegt (4294967295.0); bei float32-Rundung wird daraus 4294967296 -> tolerant vergleichen
export function istNodata(roh, nodata) {
  if (nodata == null || nodata === -1) return roh === 0xFFFFFFFF; // -1 = 0xFFFFFFFF als vorzeichenbehaftete Zahl gelesen
  return roh === nodata || (nodata > 1e6 && Math.abs(roh - nodata) <= 2);
}
let zaehler = 0;
export function setzeH5(modul) { h5mod = modul; }

// Polarstereographische Projektion (Ellipsoid, Snyder 1987, Gl. 15-9, 21-33, 21-34)
export function parseProjdef(s) {
  const p = {};
  for (const m of s.matchAll(/\+(\w+)=([^\s]+)/g)) p[m[1]] = isNaN(+m[2]) ? m[2] : +m[2];
  return p;
}
export function stereVorwaerts(lat, lon, p) {
  const a = p.a, b = p.b ?? p.a;
  const e2 = 1 - (b * b) / (a * a), e = Math.sqrt(e2);
  const r = x => x * Math.PI / 180;
  const t = phi => Math.tan(Math.PI / 4 - phi / 2) / Math.pow((1 - e * Math.sin(phi)) / (1 + e * Math.sin(phi)), e / 2);
  const phic = r(p.lat_ts);
  const mc = Math.cos(phic) / Math.sqrt(1 - e2 * Math.sin(phic) ** 2);
  const rho = a * mc * t(r(lat)) / t(phic);
  const dl = r(lon - p.lon_0);
  return { x: rho * Math.sin(dl) + (p.x_0 || 0), y: -rho * Math.cos(dl) + (p.y_0 || 0) };
}

async function h5Bereit() {
  if (!h5mod) throw new Error('HDF5-Modul nicht geladen');
  const r = await h5mod.ready;
  return r.FS;
}

function attr(gruppe, name) {
  const a = gruppe?.attrs?.[name];
  if (!a) return null;
  let v = a.value;
  if (Array.isArray(v) || ArrayBuffer.isView(v)) v = v[0];
  if (typeof v === 'bigint') v = Number(v);
  return v;
}

// Dekodiert eine einzelne RV-HDF5-Datei
export async function dekodiereRvBild(bytes) {
  const FS = await h5Bereit();
  const pfad = `/rv_${Date.now()}_${zaehler++}.h5`;
  FS.writeFile(pfad, bytes);
  const f = new h5mod.File(pfad, 'r');
  try {
    const where = f.get('where'), what = f.get('what');
    const dsWhat = f.get('dataset1/what');
    const dWhat = f.get('dataset1/data1/what');
    const daten = f.get('dataset1/data1/data');
    if (!daten) throw new Error('RV: Datensatz dataset1/data1/data fehlt');
    const proj = parseProjdef(String(attr(where, 'projdef')));
    const xsize = attr(where, 'xsize'), ysize = attr(where, 'ysize');
    const xscale = attr(where, 'xscale'), yscale = attr(where, 'yscale');
    const start = String(attr(dsWhat, 'startdate')) + String(attr(dsWhat, 'starttime'));
    const ende = String(attr(dsWhat, 'enddate')) + String(attr(dsWhat, 'endtime'));
    const zt = s => new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8), +s.slice(8, 10), +s.slice(10, 12), +s.slice(12, 14) || 0));
    const basis = zt(String(attr(what, 'date')) + String(attr(what, 'time')));
    return {
      basis, start: zt(start), ende: zt(ende),
      gain: attr(dWhat, 'gain'), offset: attr(dWhat, 'offset'), nodata: attr(dWhat, 'nodata'), undetect: attr(dWhat, 'undetect'),
      quantity: String(attr(dWhat, 'quantity')),
      xsize, ysize, xscale, yscale, proj, werte: daten.value,
    };
  } finally {
    f.close();
    try { FS.unlink(pfad); } catch { /* egal */ }
  }
}

export function pixelFuer(bild, lat, lon) {
  const { x, y } = stereVorwaerts(lat, lon, bild.proj);
  const col = Math.floor(x / bild.xscale);
  // Das DWD-Gitter liegt mit der oberen linken Ecke bei (0,0); y wird nach Süden negativ. Zeile 0 = Norden.
  const row = Math.floor(-y / bild.yscale);
  return { col, row, drin: col >= 0 && col < bild.xsize && row >= 0 && row < bild.ysize };
}

// mm/h am Punkt: Maximum im Umkreis (Standard 2 km), damit knapp vorbeiziehende Zellen nicht "verschwinden"
export function regenAmPunkt(bild, lat, lon, radiusPx = 2) {
  const p = pixelFuer(bild, lat, lon);
  if (!p.drin) return null;
  let max = 0, gueltig = 0;
  for (let dy = -radiusPx; dy <= radiusPx; dy++) for (let dx = -radiusPx; dx <= radiusPx; dx++) {
    const c = p.col + dx, r = p.row + dy;
    if (c < 0 || r < 0 || c >= bild.xsize || r >= bild.ysize) continue;
    const roh = bild.werte[r * bild.xsize + c];
    if (istNodata(roh, bild.nodata)) continue;
    gueltig++;
    if (roh === bild.undetect) continue;
    const mm5 = roh * bild.gain + bild.offset;
    if (mm5 > max) max = mm5;
  }
  if (!gueltig) return null;
  return Math.max(0, max * 12); // 5-min-Summe -> mm/h
}

// Gesamtpaket: Zeitreihe 0…+120 min am Ort
export async function rvZeitreihe(tarBytes, lat, lon) {
  const eintraege = tarEintraege(tarBytes).filter(e => /hd5$/.test(e.name)).sort((a, b) => a.name.localeCompare(b.name));
  if (!eintraege.length) throw new Error('RV-Paket enthält keine HDF5-Dateien');
  const reihe = [];
  for (const e of eintraege) {
    const bild = await dekodiereRvBild(e.daten);
    const mmh = regenAmPunkt(bild, lat, lon);
    reihe.push({ zeit: bild.ende, vorlauf: Math.round((bild.ende - bild.basis) / 60000), mmh });
  }
  return { basis: reihe.length ? new Date(reihe[0].zeit.getTime() - reihe[0].vorlauf * 60000) : null, reihe, abgedeckt: reihe.some(r => r.mmh != null) };
}
