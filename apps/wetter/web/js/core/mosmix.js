// MOSMIX: Stationskatalog, KMZ/KML-Parser, Stationswahl.
// Elementkürzel und Einheiten gegen opendata.dwd.de/weather/lib/MetElementDefinition.xml geprüft.
import { zipEintraege, latin1 } from './archiv.js';
import { entfernungKm } from './geo.js';

// Katalog: "ID    ICAO NAME                 LAT    LON     ELEV"; LAT/LON in Grad.Minuten (54.11 = 54°11')!
export function gradMinuten(v) {
  const neg = v < 0; const a = Math.abs(v);
  const g = Math.floor(a + 1e-9);
  const min = Math.round((a - g) * 100 * 1000) / 1000;
  const r = g + min / 60;
  return neg ? -r : r;
}

export function parseStationsKatalog(text) {
  const out = [];
  for (const zeile of text.split(/\r?\n/)) {
    const m = zeile.match(/^\s*([0-9A-Z]{3,5})\s+(\S{4})\s+(.+?)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+)\s*$/);
    if (!m) continue;
    out.push({ id: m[1], icao: m[2] === '----' ? null : m[2], name: m[3].trim(), lat: gradMinuten(+m[4]), lon: gradMinuten(+m[5]), hoehe: +m[6] });
  }
  if (out.length < 10) throw new Error('MOSMIX-Stationskatalog: zu wenige Stationen erkannt');
  return out;
}

export function naechsteStationen(stationen, lat, lon, anzahl = 5, filter = null) {
  return stationen
    .filter(s => !filter || filter(s))
    .map(s => ({ ...s, km: entfernungKm(lat, lon, s.lat, s.lon) }))
    .sort((a, b) => a.km - b.km)
    .slice(0, anzahl);
}

// WMO-Synop-Stationen (5 Ziffern) liefern POI-Messwerte
export const istSynop = s => /^\d{5}$/.test(s.id);

export async function kmzZuKml(buf) {
  const e = zipEintraege(buf).find(x => /\.kml$/i.test(x.name));
  if (!e) throw new Error('KMZ enthält keine KML-Datei');
  return latin1(await e.daten());
}

// Parst eine MOSMIX-KML. Bei all_stations-Dateien wird nur die gewünschte Station ausgewertet.
export function parseMosmixKml(kml, stationId = null) {
  const issue = (kml.match(/<dwd:IssueTime>([^<]+)<\/dwd:IssueTime>/) || [])[1];
  const prozess = (kml.match(/<dwd:GeneratingProcess>([^<]+)<\/dwd:GeneratingProcess>/) || [])[1] || '';
  const tsBlock = (kml.match(/<dwd:ForecastTimeSteps>([\s\S]*?)<\/dwd:ForecastTimeSteps>/) || [])[1];
  if (!tsBlock) throw new Error('MOSMIX: keine Zeitschritte gefunden');
  const zeiten = [...tsBlock.matchAll(/<dwd:TimeStep>([^<]+)<\/dwd:TimeStep>/g)].map(m => new Date(m[1]));

  let pmText;
  if (stationId) {
    const re = new RegExp('<kml:Placemark>\\s*<kml:name>' + String(stationId).trim() + '</kml:name>[\\s\\S]*?</kml:Placemark>');
    pmText = (kml.match(re) || [])[0];
    if (!pmText) throw new Error('MOSMIX: Station ' + stationId + ' nicht in der Datei');
  } else {
    pmText = (kml.match(/<kml:Placemark>[\s\S]*?<\/kml:Placemark>/) || [])[0];
    if (!pmText) throw new Error('MOSMIX: kein Placemark');
  }
  const id = (pmText.match(/<kml:name>([^<]+)<\/kml:name>/) || [])[1]?.trim();
  const name = (pmText.match(/<kml:description>([^<]+)<\/kml:description>/) || [])[1]?.trim();
  const koord = (pmText.match(/<kml:coordinates>([^<]+)<\/kml:coordinates>/) || [])[1]?.split(',').map(Number) || [];
  const werte = {};
  for (const m of pmText.matchAll(/<dwd:Forecast dwd:elementName="([^"]+)">\s*<dwd:value>([^<]*)<\/dwd:value>/g)) {
    const arr = m[2].trim().split(/\s+/).map(v => (v === '-' || v === '') ? null : Number(v));
    if (arr.length !== zeiten.length) continue; // defekte Zeile überspringen
    werte[m[1]] = arr;
  }
  if (!werte.TTT) throw new Error('MOSMIX: Temperatur (TTT) fehlt');
  return { ausgabe: issue ? new Date(issue) : null, prozess, station: { id, name, lon: koord[0], lat: koord[1], hoehe: koord[2] }, zeiten, werte };
}

// Umrechnung in App-Einheiten (°C, km/h, hPa, mm, m) für den Index i
const K = v => v == null ? null : v - 273.15;
export function mosmixStunde(m, i) {
  const w = m.werte, g = (k) => w[k] ? w[k][i] : null;
  return {
    zeit: m.zeiten[i],
    temp: K(g('TTT')), taupunkt: K(g('Td')), tmax12: K(g('TX')), tmin12: K(g('TN')),
    windKmh: g('FF') == null ? null : g('FF') * 3.6, boeenKmh: g('FX1') == null ? null : g('FX1') * 3.6, windRichtung: g('DD'),
    niederschlag: g('RR1c'), regenWk: g('R101'), druck: g('PPPP') == null ? null : g('PPPP') / 100,
    sicht: g('VV'), wolken: g('N'), wolkenEff: g('Neff'), wolkenTief: g('Nl'), wolkenMittel: g('Nm'), wolkenHoch: g('Nh'),
    ww: g('ww'), nebelWk: g('wwM'), gewitterWk: g('wwT'), schneeWk: g('wwS'), gefrierWk: g('wwF'), nieselWk: g('wwZ'),
    sonneSek: g('SunD1'), strahlung: g('Rad1h'), sicht1000Wk: g('VV10'),
  };
}
