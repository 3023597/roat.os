// Eigene Wetterfelder für die große Karte: Temperatur (2 m), Luftfeuchte (2 m) und Wind (10 m) aus DWD ICON (über Open-Meteo),
// als Gitter abgefragt, weich interpoliert und als Bild auf die Karte gelegt – mit gut lesbaren Farbskalen.
// (Die DWD-WMS-Ebenen dafür färben in groben Stufen bzw. zeigen winzige schwarze Windfähnchen und waren kaum sichtbar.)
import { holen } from '../core/net.js';
import { imDwdGebiet } from '../core/geo.js';

const SCHRITT = 1.25; // ~260 Gitterpunkte: weit genug für den ganzen Kartenausschnitt, sparsam mit Open-Meteo-Abrufen
const MAXAGE_FELD = 3600; // ICON-Stundenwerte: einmal je Stunde neu reicht

export function feldBereich(ort) {
  if (!ort || imDwdGebiet(ort.lat, ort.lon)) return { w: -3.75, e: 25, s: 44.5, n: 57 };
  const lon0 = Math.round(ort.lon / SCHRITT) * SCHRITT, lat0 = Math.round(ort.lat / SCHRITT) * SCHRITT;
  return { w: lon0 - 15, e: lon0 + 15, s: Math.max(-80, lat0 - 6.25), n: Math.min(80, lat0 + 6.25) };
}

export async function ladeFeld(bereich) {
  const lons = [], lats = [];
  for (let x = bereich.w; x <= bereich.e + 1e-6; x += SCHRITT) lons.push(+x.toFixed(3));
  for (let y = bereich.s; y <= bereich.n + 1e-6; y += SCHRITT) lats.push(+y.toFixed(3));
  const pl = [], po = [];
  for (const la of lats) for (const lo of lons) { pl.push(la); po.push(lo); }
  const url = 'https://api.open-meteo.com/v1/dwd-icon?latitude=' + pl.join(',') + '&longitude=' + po.join(',')
    + '&current=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=GMT&wind_speed_unit=kmh';
  const r = await holen(url, { maxAge: MAXAGE_FELD, art: 'json' });
  const arr = Array.isArray(r.daten) ? r.daten : [r.daten];
  const nx = lons.length, ny = lats.length;
  const t = new Float32Array(nx * ny), f = new Float32Array(nx * ny), u = new Float32Array(nx * ny), v = new Float32Array(nx * ny), ff = new Float32Array(nx * ny);
  let zeit = null;
  arr.forEach((p, i) => {
    const c = p.current || {};
    t[i] = c.temperature_2m ?? NaN;
    f[i] = c.relative_humidity_2m ?? NaN;
    const s = c.wind_speed_10m ?? NaN, d = (c.wind_direction_10m ?? 0) * Math.PI / 180;
    ff[i] = s;
    // Windvektor in Zugrichtung (Richtungsangabe = woher)
    u[i] = -s * Math.sin(d); v[i] = -s * Math.cos(d);
    if (!zeit && c.time) zeit = new Date(c.time + 'Z');
  });
  return { bereich, lons, lats, nx, ny, t, f, u, v, ff, zeit, stand: r.stand };
}

// ---------- Interpolation ----------
const merY = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
const latAusY = y => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) * 180 / Math.PI;
function bilinear(feld, g, fx, fy) {
  const x0 = Math.max(0, Math.min(g.nx - 2, Math.floor(fx))), y0 = Math.max(0, Math.min(g.ny - 2, Math.floor(fy)));
  const ax = Math.min(1, Math.max(0, fx - x0)), ay = Math.min(1, Math.max(0, fy - y0));
  const i = y0 * g.nx + x0;
  const a = feld[i], b = feld[i + 1], c = feld[i + g.nx], d = feld[i + g.nx + 1];
  return (a * (1 - ax) + b * ax) * (1 - ay) + (c * (1 - ax) + d * ax) * ay;
}
// Pixelraster in Web-Mercator (so liegt das Bild auf der Karte deckungsgleich)
function raster(g, breite) {
  const { w, e, s, n } = g.bereich;
  const ys = merY(s), yn = merY(n);
  const hoehe = Math.round(breite * (yn - ys) / ((e - w) * Math.PI / 180));
  const fy = new Float32Array(hoehe);
  for (let r = 0; r < hoehe; r++) fy[r] = (latAusY(yn - (r + 0.5) / hoehe * (yn - ys)) - s) / SCHRITT;
  const fx = new Float32Array(breite);
  for (let c = 0; c < breite; c++) fx[c] = ((w + (c + 0.5) / breite * (e - w)) - w) / SCHRITT;
  return { breite, hoehe, fx, fy, koordinaten: [[w, n], [e, n], [e, s], [w, s]] };
}
// weich auslaufender Rand statt harter Rechteckkante
function rand(R, q, r) {
  const b = Math.min(q, R.breite - 1 - q, r, R.hoehe - 1 - r) / (R.breite * 0.05);
  return b >= 1 ? 1 : b <= 0 ? 0 : b * b * (3 - 2 * b);
}
function farbe(stopps, wert) {
  if (!(wert === wert)) return [0, 0, 0, 0];
  if (wert <= stopps[0][0]) return stopps[0][1];
  for (let k = 1; k < stopps.length; k++) {
    if (wert <= stopps[k][0]) {
      const [a, ca] = stopps[k - 1], [b, cb] = stopps[k], f = (wert - a) / (b - a);
      return ca.map((x, j) => x + (cb[j] - x) * f);
    }
  }
  return stopps[stopps.length - 1][1];
}
const hex = (h, a = 255) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16), a];

export const TEMP_STOPPS = [
  [-20, hex('#5B2A86')], [-10, hex('#3B4CC0')], [-5, hex('#4F7FE0')], [0, hex('#8ED1F0')], [3, hex('#9FE3C0')], [7, hex('#C8EE8A')],
  [12, hex('#F4E66A')], [17, hex('#F9B54C')], [22, hex('#F2803A')], [27, hex('#E04A2E')], [32, hex('#B5192B')], [38, hex('#6E0F2A')],
];
export const WIND_STOPPS = [
  [0, [63, 211, 255, 0]], [8, [63, 211, 255, 40]], [15, [63, 211, 255, 90]], [25, [69, 224, 138, 120]], [40, [255, 226, 61, 150]],
  [55, [255, 159, 28, 170]], [75, [255, 61, 61, 185]], [100, [224, 64, 251, 200]],
];

export async function temperaturBild(g) {
  const R = raster(g, 2000);
  const c = new OffscreenCanvas(R.breite, R.hoehe), ctx = c.getContext('2d');
  const img = ctx.createImageData(R.breite, R.hoehe), d = img.data;
  const werte = new Float32Array(R.breite * R.hoehe);
  for (let r = 0; r < R.hoehe; r++) for (let q = 0; q < R.breite; q++) werte[r * R.breite + q] = bilinear(g.t, g, R.fx[q], R.fy[r]);
  for (let i = 0; i < werte.length; i++) {
    const f = farbe(TEMP_STOPPS, werte[i]);
    // Isothermen alle 2 °C als feine dunkle Linie
    const st = Math.floor(werte[i] / 2), rechts = i % R.breite < R.breite - 1 ? Math.floor(werte[i + 1] / 2) : st, unten = i + R.breite < werte.length ? Math.floor(werte[i + R.breite] / 2) : st;
    const linie = st !== rechts || st !== unten;
    d[i * 4] = linie ? f[0] * 0.55 : f[0]; d[i * 4 + 1] = linie ? f[1] * 0.55 : f[1]; d[i * 4 + 2] = linie ? f[2] * 0.55 : f[2]; d[i * 4 + 3] = 255 * rand(R, i % R.breite, Math.floor(i / R.breite));
  }
  ctx.putImageData(img, 0, 0);
  return await bildErgebnis(c, R);
}

// Relative Luftfeuchte: trocken = sandfarben, mittel = grün, feucht = blau, gesättigt = tiefblau
export const FEUCHTE_STOPPS = [
  [10, hex('#8C4A1E')], [25, hex('#C98A3D')], [40, hex('#E8C46A')], [55, hex('#B9DE7A')], [70, hex('#5FD0A0')],
  [80, hex('#3FB8E0')], [90, hex('#2F7FE0')], [100, hex('#2A3FB8')],
];

export async function feuchteBild(g) {
  const R = raster(g, 2000);
  const c = new OffscreenCanvas(R.breite, R.hoehe), ctx = c.getContext('2d');
  const img = ctx.createImageData(R.breite, R.hoehe), d = img.data;
  const werte = new Float32Array(R.breite * R.hoehe);
  for (let r = 0; r < R.hoehe; r++) for (let q = 0; q < R.breite; q++) werte[r * R.breite + q] = bilinear(g.f, g, R.fx[q], R.fy[r]);
  for (let i = 0; i < werte.length; i++) {
    const f = farbe(FEUCHTE_STOPPS, werte[i]);
    // Linien gleicher Feuchte alle 10 %
    const st = Math.floor(werte[i] / 10), rechts = i % R.breite < R.breite - 1 ? Math.floor(werte[i + 1] / 10) : st, unten = i + R.breite < werte.length ? Math.floor(werte[i + R.breite] / 10) : st;
    const linie = st !== rechts || st !== unten;
    d[i * 4] = linie ? f[0] * 0.55 : f[0]; d[i * 4 + 1] = linie ? f[1] * 0.55 : f[1]; d[i * 4 + 2] = linie ? f[2] * 0.55 : f[2]; d[i * 4 + 3] = f[3] * rand(R, i % R.breite, Math.floor(i / R.breite));
  }
  ctx.putImageData(img, 0, 0);
  return await bildErgebnis(c, R);
}

export async function windBild(g) {
  const R = raster(g, 2000);
  const c = new OffscreenCanvas(R.breite, R.hoehe), ctx = c.getContext('2d');
  const img = ctx.createImageData(R.breite, R.hoehe), d = img.data;
  for (let r = 0; r < R.hoehe; r++) for (let q = 0; q < R.breite; q++) {
    const f = farbe(WIND_STOPPS, bilinear(g.ff, g, R.fx[q], R.fy[r])), i = (r * R.breite + q) * 4;
    d[i] = f[0]; d[i + 1] = f[1]; d[i + 2] = f[2]; d[i + 3] = f[3] * rand(R, q, r);
  }
  ctx.putImageData(img, 0, 0);
  // Pfeile in Zugrichtung, Länge nach Stärke
  const abstand = R.breite / (g.nx - 1) * 0.8;
  for (let py = abstand / 2; py < R.hoehe; py += abstand) for (let px = abstand / 2; px < R.breite; px += abstand) {
    const fx = px / R.breite * (g.nx - 1), fyLat = R.fy[Math.min(R.hoehe - 1, Math.floor(py))];
    const uu = bilinear(g.u, g, fx, fyLat), vv = bilinear(g.v, g, fx, fyLat), s = Math.hypot(uu, vv);
    if (!(s > 1) || rand(R, px, py) < 0.6) continue;
    const len = Math.min(abstand * 0.8, 14 + s * 0.6), wx = uu / s, wy = -vv / s;
    const x1 = px - wx * len / 2, y1 = py - wy * len / 2, x2 = px + wx * len / 2, y2 = py + wy * len / 2;
    const k = Math.min(12, 6 + s * 0.09);
    for (const [farbe_, dicke] of [['rgba(0,0,0,0.55)', 5.5], ['rgba(255,255,255,0.95)', 2.6]]) {
      ctx.strokeStyle = farbe_; ctx.fillStyle = farbe_; ctx.lineWidth = dicke; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(x2 + wx * 2, y2 + wy * 2);
      ctx.lineTo(x2 - wx * k - wy * k * 0.6, y2 - wy * k + wx * k * 0.6);
      ctx.lineTo(x2 - wx * k + wy * k * 0.6, y2 - wy * k - wx * k * 0.6); ctx.closePath(); ctx.fill();
    }
  }
  return await bildErgebnis(c, R);
}

async function bildErgebnis(c, R) { return { url: URL.createObjectURL(await c.convertToBlob({ type: 'image/png' })), koordinaten: R.koordinaten }; }

// ---------- Legenden ----------
function verlaufCss(stopps, min, max, alpha = false) {
  return 'linear-gradient(90deg,' + stopps.map(([w, f]) => `rgba(${f[0] | 0},${f[1] | 0},${f[2] | 0},${alpha ? Math.max(0.25, f[3] / 255).toFixed(2) : 1}) ${((w - min) / (max - min) * 100).toFixed(1)}%`).join(',') + ')';
}
export function temperaturLegende() {
  const ticks = [-10, 0, 10, 20, 30];
  return `<div class="titel">TEMPERATUR °C · 2 m</div><div class="farbband" style="background:${verlaufCss(TEMP_STOPPS, -20, 38)}"></div>
    <div class="skala-pos">${ticks.map(t => `<span style="left:${((t + 20) / 58 * 100).toFixed(1)}%">${t < 0 ? '−' + -t : t}</span>`).join('')}</div>`;
}
export function feuchteLegende() {
  const ticks = [20, 40, 60, 80, 100];
  return `<div class="titel">LUFTFEUCHTE % · 2 m · relativ</div><div class="farbband" style="background:${verlaufCss(FEUCHTE_STOPPS, 10, 100)}"></div>
    <div class="skala-pos">${ticks.map(t => `<span style="left:${((t - 10) / 90 * 100).toFixed(1)}%">${t}</span>`).join('')}</div>`;
}
export function windLegende() {
  const ticks = [0, 25, 50, 75, 100];
  return `<div class="titel">WIND km/h · 10 m · Pfeil = Zugrichtung</div><div class="farbband" style="background:${verlaufCss(WIND_STOPPS, 0, 100, true)}"></div>
    <div class="skala-pos">${ticks.map(t => `<span style="left:${t}%">${t}</span>`).join('')}</div>`;
}
export function warnLegende() {
  return `<div class="titel">AMTLICHE WARNUNGEN (DWD)</div><div class="farbkaesten">${[['#FFEB3B', 'Wetter'], ['#FB8C00', 'markant'], ['#E53935', 'Unwetter'], ['#880E4F', 'extrem']].map(([f, t]) => `<span><i style="background:${f}"></i>${t}</span>`).join('')}</div>`;
}
export function niederschlag24Legende() {
  const url = 'https://maps.dwd.de/geoserver/dwd/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetLegendGraphic&FORMAT=image/png&LAYER=dwd:SF-Produkt&LEGEND_OPTIONS=fontColor:0xF2F7FF;fontAntiAliasing:true;bgColor:0x0A1C33;dx:4;fontSize:11';
  return `<div class="titel">NIEDERSCHLAG 24 h (RADOLAN SF)</div><img class="dwd-legende" src="${url}" alt="" onerror="this.remove()">`;
}
