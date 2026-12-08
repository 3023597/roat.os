// DWD-10-Minuten-Messwerte (CDC "now"): Temperatur, Feuchte, Taupunkt, Wind, Böen, Niederschlag.
import { zipEintraege, latin1 } from './archiv.js';

export const ZEHN_BASIS = 'https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/10_minutes/';
export const ZEHN_URLS = {
  stationen: ZEHN_BASIS + 'air_temperature/now/zehn_now_tu_Beschreibung_Stationen.txt',
  tu: id => `${ZEHN_BASIS}air_temperature/now/10minutenwerte_TU_${id}_now.zip`,
  ff: id => `${ZEHN_BASIS}wind/now/10minutenwerte_wind_${id}_now.zip`,
  fx: id => `${ZEHN_BASIS}extreme_wind/now/10minutenwerte_extrema_wind_${id}_now.zip`,
  rr: id => `${ZEHN_BASIS}precipitation/now/10minutenwerte_nieder_${id}_now.zip`,
};

export function parseZehnStationen(text, jetzt = new Date()) {
  const out = [];
  const grenze = Number(new Date(jetzt.getTime() - 3 * 86400e3).toISOString().slice(0, 10).replace(/-/g, ''));
  for (const z of text.split(/\r?\n/)) {
    const m = z.match(/^\s*(\d{4,5})\s+(\d{8})\s+(\d{8})\s+(-?\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(.+?)\s{2,}(\S.*?)\s{2,}(\S+)/);
    if (!m) continue;
    if (Number(m[3]) < grenze) continue; // nicht mehr aktiv
    out.push({ id: m[1].padStart(5, '0'), hoehe: +m[4], lat: +m[5], lon: +m[6], name: m[7].trim(), land: m[8].trim(), abgabe: m[9] });
  }
  return out;
}

export async function parseZehnZip(buf) {
  const e = zipEintraege(buf).find(x => /\.txt$/i.test(x.name)) || zipEintraege(buf)[0];
  if (!e) throw new Error('10-Minuten-Datei leer');
  const text = latin1(await e.daten());
  const zeilen = text.split(/\r?\n/).filter(z => z.trim());
  const kopf = zeilen[0].split(';').map(s => s.trim());
  const reihen = [];
  for (const z of zeilen.slice(1)) {
    const f = z.split(';').map(s => s.trim());
    if (f.length < kopf.length - 1) continue;
    const d = f[1];
    const zeit = new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8), +d.slice(8, 10), +d.slice(10, 12)));
    const r = { zeit };
    kopf.forEach((k, i) => { if (i > 2 && k !== 'eor') { const v = Number(f[i]); r[k] = (!Number.isFinite(v) || v <= -999) ? null : v; } });
    reihen.push(r);
  }
  reihen.sort((a, b) => b.zeit - a.zeit);
  return reihen;
}

// Fasst die vier Produkte zur aktuellen Messung zusammen (neuester Zeitpunkt mit Temperatur)
export function zehnAktuell({ tu = [], ff = [], fx = [], rr = [] }) {
  const t = tu.find(r => r.TT_10 != null);
  if (!t) return null;
  const gleich = (liste) => liste.find(r => r.zeit.getTime() === t.zeit.getTime()) || liste[0];
  const w = gleich(ff), x = gleich(fx);
  const stunde = rr.filter(r => t.zeit - r.zeit < 3600e3 && t.zeit - r.zeit >= 0);
  const rr1h = stunde.length ? stunde.reduce((s, r) => s + (r.RWS_10 || 0), 0) : null;
  const rr10 = gleich(rr);
  return {
    zeit: t.zeit, temp: t.TT_10, taupunkt: t.TD_10, feuchte: t.RF_10, stationsdruck: t.PP_10,
    windKmh: w?.FF_10 != null ? w.FF_10 * 3.6 : null, windRichtung: w?.DD_10 ?? null,
    boeenKmh: x?.FX_10 != null ? x.FX_10 * 3.6 : null,
    niederschlag1h: rr1h, regenJetzt: rr10?.RWS_IND_10 === 1 || (rr10?.RWS_10 || 0) > 0,
  };
}
