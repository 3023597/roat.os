// Deutsche Zahlen-, Datums- und Einheitenformatierung.
const MINUS = '−';

export function zahl(v, nachkomma = 0) {
  if (v == null || !Number.isFinite(v)) return '–';
  const s = Math.abs(v).toFixed(nachkomma).replace('.', ',');
  const r = Number(Math.abs(v).toFixed(nachkomma)) === 0 ? s : (v < 0 ? MINUS + s : s);
  return r;
}

export function grad(v) { // "12°"
  if (v == null || !Number.isFinite(v)) return '–';
  let r = Math.round(v);
  if (Object.is(r, -0)) r = 0;
  return (r < 0 ? MINUS + Math.abs(r) : String(r)) + '°';
}

// Zeitzonen-Hilfen (Intl mit Cache)
const fmtCache = new Map();
function fmt(tz, opts) {
  const key = tz + JSON.stringify(opts);
  let f = fmtCache.get(key);
  if (!f) { f = new Intl.DateTimeFormat('de-DE', { timeZone: tz, ...opts }); fmtCache.set(key, f); }
  return f;
}

export function teile(date, tz) {
  const p = fmt(tz, { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short' })
    .formatToParts(date);
  const o = {};
  for (const x of p) o[x.type] = x.value;
  return { j: +o.year, m: +o.month, t: +o.day, h: +o.hour, mi: +o.minute, wt: o.weekday.replace('.', '').slice(0, 2) };
}

export function uhrzeit(date, tz) {
  if (!date || isNaN(date)) return '–';
  const p = teile(date, tz);
  return String(p.h).padStart(2, '0') + ':' + String(p.mi).padStart(2, '0');
}
export function stunde(date, tz) { return String(teile(date, tz).h).padStart(2, '0'); }

export function tagKurz(date, tz) { // "Sa 31.10."
  const p = teile(date, tz);
  return `${p.wt} ${p.t}.${p.m}.`;
}
export function datumKurz(date, tz) { const p = teile(date, tz); return `${p.t}.${p.m}.`; }
export function wochentag(date, tz) { return teile(date, tz).wt; }
export function tagSchluessel(date, tz) { const p = teile(date, tz); return p.j * 10000 + p.m * 100 + p.t; }

// Offset der Zeitzone in Minuten für ein Datum
export function tzOffsetMin(date, tz) {
  const p = teile(date, tz);
  const asUtc = Date.UTC(p.j, p.m - 1, p.t, p.h, p.mi);
  return Math.round((asUtc - Math.floor(date.getTime() / 60000) * 60000) / 60000);
}
// Lokale Mitternacht (Tagesbeginn) des Tages von `date` in tz als Date
export function tagesbeginn(date, tz) {
  const p = teile(date, tz);
  const basis = Date.UTC(p.j, p.m - 1, p.t, 0, 0);
  let t = basis - tzOffsetMin(new Date(basis), tz) * 60000;
  t = basis - tzOffsetMin(new Date(t), tz) * 60000; // zweiter Schritt für Tage mit Zeitumstellung
  return new Date(t);
}

// ---------- Einheiten ----------
export const BFT_GRENZEN_KMH = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118];
export const BFT_NAMEN = ['Windstille', 'leiser Zug', 'leichte Brise', 'schwache Brise', 'mäßige Brise', 'frische Brise',
  'starker Wind', 'steifer Wind', 'stürmischer Wind', 'Sturm', 'schwerer Sturm', 'orkanartiger Sturm', 'Orkan'];
export function beaufort(kmh) {
  if (kmh == null) return null;
  let b = 0;
  while (b < 12 && kmh >= BFT_GRENZEN_KMH[b]) b++;
  return b;
}

export function wind(kmh, einheit = 'kmh') {
  if (kmh == null || !Number.isFinite(kmh)) return { wert: '–', einheit: einheitName(einheit) };
  switch (einheit) {
    case 'ms': return { wert: zahl(kmh / 3.6, kmh / 3.6 < 10 ? 1 : 0), einheit: 'm/s' };
    case 'bft': return { wert: String(beaufort(kmh)), einheit: 'Bft' };
    case 'kn': return { wert: zahl(kmh / 1.852, 0), einheit: 'kn' };
    default: return { wert: zahl(kmh, 0), einheit: 'km/h' };
  }
}
export function windText(kmh, einheit) { const w = wind(kmh, einheit); return w.wert + ' ' + w.einheit; }
function einheitName(e) { return { ms: 'm/s', bft: 'Bft', kn: 'kn' }[e] || 'km/h'; }

export function mm(v) { // "0,0 mm"
  if (v == null || !Number.isFinite(v)) return '–';
  return zahl(v, v >= 10 ? 0 : 1) + ' mm';
}
export function mmh(v) { return v == null ? '–' : zahl(v, v >= 10 ? 0 : 1) + ' mm/h'; }
export function hpa(v) { return v == null ? '–' : zahl(v, 0) + ' hPa'; }
export function km(m) {
  if (m == null || !Number.isFinite(m)) return '–';
  if (m >= 10000) return zahl(m / 1000, 0) + ' km';
  if (m >= 1000) return zahl(m / 1000, 1) + ' km';
  return zahl(Math.round(m / 10) * 10, 0) + ' m';
}
export function meter(m) { return m == null ? '–' : zahl(Math.round(m / 10) * 10, 0) + ' m'; }
export function prozent(v) { return v == null ? '–' : zahl(v, 0) + ' %'; }

export const RICHTUNGEN = ['N', 'NNO', 'NO', 'ONO', 'O', 'OSO', 'SO', 'SSO', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
export function himmelsrichtung(deg) { if (deg == null) return '–'; return RICHTUNGEN[Math.round(((deg % 360) + 360) % 360 / 22.5) % 16]; }

export function alterText(ms) { // "vor 12 min"
  const min = Math.round(ms / 60000);
  if (min < 1) return 'gerade eben';
  if (min < 60) return `vor ${min} min`;
  const h = Math.round(min / 60);
  if (h < 48) return `vor ${h} Std`;
  return `vor ${Math.round(h / 24)} Tagen`;
}
