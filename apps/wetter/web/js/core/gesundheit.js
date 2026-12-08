// DWD-Gesundheitsdaten: UV-Gefahrenindex (38 Orte) und Pollenflug (Teilregionen).
import { entfernungKm, inDeutschland } from './geo.js';

const UV_ORTE = {
  'Ulm': [48.40, 9.99], 'Konstanz': [47.66, 9.18], 'Sankt Peter-Ording': [54.31, 8.64], 'München': [48.14, 11.58], 'Stuttgart': [48.78, 9.18],
  'Nürnberg': [49.45, 11.08], 'Kiel': [54.32, 10.12], 'Weinbiet': [49.38, 8.12], 'Kassel': [51.31, 9.48], 'Großer Arber': [49.11, 13.13],
  'Dresden': [51.05, 13.74], 'Hannover': [52.38, 9.73], 'Berlin': [52.52, 13.40], 'List auf Sylt': [55.02, 8.43], 'Zugspitze': [47.42, 10.99],
  'Bremen': [53.08, 8.80], 'Würzburg': [49.79, 9.95], 'Leipzig': [51.34, 12.37], 'Arkona': [54.68, 13.43], 'Norderney': [53.71, 7.15],
  'Kahler Asten': [51.18, 8.49], 'Regensburg': [49.01, 12.10], 'Hahn': [49.95, 7.26], 'Cottbus': [51.76, 14.33], 'Frankfurt/Main': [50.11, 8.68],
  'Osnabrück': [52.28, 8.05], 'Freiburg': [47.99, 7.84], 'Weimar': [50.98, 11.33], 'Rostock': [54.09, 12.14], 'Bonn': [50.74, 7.10],
  'Wernigerode': [51.84, 10.79], 'Seehausen': [52.89, 11.73], 'Waren': [53.52, 12.68], 'Marienleuchte': [54.50, 11.24], 'Düsseldorf': [51.23, 6.77],
  'Hamburg': [53.55, 9.99], 'Magdeburg': [52.12, 11.63], 'Neubrandenburg': [53.56, 13.26],
};
const BERGE = new Set(['Zugspitze', 'Großer Arber', 'Kahler Asten', 'Weinbiet']);

export function uvFuer(json, lat, lon) {
  if (!inDeutschland(lat, lon) || !Array.isArray(json?.content)) return null;
  let best = null;
  for (const c of json.content) {
    const k = UV_ORTE[c.city]; if (!k || BERGE.has(c.city)) continue;
    const d = entfernungKm(lat, lon, k[0], k[1]);
    if (!best || d < best.km) best = { ort: c.city, km: d, heute: c.forecast?.today, morgen: c.forecast?.tomorrow, uebermorgen: c.forecast?.dayafter_to };
  }
  if (!best || best.km > 150) return null;
  return { ...best, stand: json.last_update, text: uvText(best.heute) };
}
export function uvText(i) {
  if (i == null) return '–';
  if (i <= 2) return 'niedrig'; if (i <= 5) return 'mäßig'; if (i <= 7) return 'hoch'; if (i <= 10) return 'sehr hoch'; return 'extrem';
}

const POLLEN_REGIONEN = [
  [10, 11, 54.4, 8.9], [10, 12, 54.0, 9.9], [20, -1, 53.8, 12.6], [30, 31, 52.9, 7.9], [30, 32, 52.5, 10.0], [40, 41, 51.5, 7.0], [40, 42, 52.0, 8.7],
  [40, 43, 51.0, 8.0], [50, -1, 52.4, 13.4], [60, 61, 52.0, 11.8], [60, 62, 51.7, 10.8], [70, 71, 51.1, 11.0], [70, 72, 50.6, 10.8], [80, 81, 51.3, 13.0],
  [80, 82, 50.6, 13.0], [90, 91, 51.0, 9.4], [90, 92, 50.1, 8.7], [100, 101, 49.7, 7.9], [100, 102, 50.3, 7.4], [100, 103, 49.4, 6.95], [110, 111, 48.6, 8.0],
  [110, 112, 48.5, 9.6], [110, 113, 48.1, 8.3], [120, 121, 47.8, 11.5], [120, 122, 48.7, 12.0], [120, 123, 49.4, 12.0], [120, 124, 49.8, 10.0],
];
export const POLLEN_STUFE = { '0': 0, '0-1': 0.5, '1': 1, '1-2': 1.5, '2': 2, '2-3': 2.5, '3': 3 };

export function pollenFuer(json, lat, lon) {
  if (!inDeutschland(lat, lon) || !Array.isArray(json?.content)) return null;
  const r = POLLEN_REGIONEN.map(x => ({ reg: x[0], teil: x[1], km: entfernungKm(lat, lon, x[2], x[3]) })).sort((a, b) => a.km - b.km)[0];
  const c = json.content.find(x => x.region_id === r.reg && x.partregion_id === r.teil) || json.content.find(x => x.region_id === r.reg);
  if (!c) return null;
  const arten = Object.entries(c.Pollen || {}).map(([name, v]) => ({
    name: name.replace('Graeser', 'Gräser').replace('Beifuss', 'Beifuß'), heute: v.today, morgen: v.tomorrow, stufe: POLLEN_STUFE[v.today] ?? 0,
    text: beschreibung(json.legend, v.today),
  })).sort((a, b) => b.stufe - a.stufe);
  return { region: c.partregion_name || c.region_name, arten, maxStufe: arten.length ? arten[0].stufe : 0, stand: json.last_update };
}
function beschreibung(legend, v) {
  if (!legend) return v;
  for (let i = 1; i <= 7; i++) if (legend['id' + i] === v) return legend['id' + i + '_desc'];
  return v;
}
