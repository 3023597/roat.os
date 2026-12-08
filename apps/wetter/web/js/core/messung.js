// DWD-Stationsmessungen (POI-CSV, stündlich): /weather/weather_reports/poi/<WMO-ID>-BEOB.csv
// Aufbau: 3 Kopfzeilen (englische Namen, Einheiten, deutsche Namen), Datum dd.mm.yy, Uhrzeit UTC, Dezimalkomma, fehlend "---".

const SPALTEN = {
  wolken: 'cloud_cover_total', taupunkt: 'dew_point_temperature_at_2_meter_above_ground', temp: 'dry_bulb_temperature_at_2_meter_above_ground',
  wolkenbasis: 'height_of_base_of_lowest_cloud_above_station', sichtKm: 'horizontal_visibility', boeenKmh: 'maximum_wind_speed_last_hour',
  windRichtung: 'mean_wind_direction_during_last_10 min_at_10_meters_above_ground', windKmh: 'mean_wind_speed_during last_10_min_at_10_meters_above_ground',
  niederschlag1h: 'precipitation_amount_last_hour', wetter: 'present_weather', druck: 'pressure_reduced_to_mean_sea_level', feuchte: 'relative_humidity',
  schnee: 'total_snow_depth', sonneMin: 'total_time_of_sunshine_during_last_hour',
};

const zahl = s => { if (s == null) return null; s = s.trim(); if (!s || /^-+$/.test(s)) return null; const v = Number(s.replace(',', '.')); return Number.isFinite(v) ? v : null; };

export function parsePoiCsv(text) {
  const zeilen = text.split(/\r?\n/).filter(z => z.trim());
  if (zeilen.length < 4) throw new Error('Messwerte-CSV: zu wenige Zeilen');
  const kopf = zeilen[0].split(';');
  const idx = {};
  for (const [k, name] of Object.entries(SPALTEN)) idx[k] = kopf.indexOf(name);
  if (idx.temp < 0) throw new Error('Messwerte-CSV: Temperaturspalte fehlt');
  const station = zeilen[1].split(';')[0].trim();
  const reihen = [];
  for (const z of zeilen.slice(3)) {
    const f = z.split(';');
    const d = f[0].match(/^(\d\d)\.(\d\d)\.(\d\d)$/), t = (f[1] || '').match(/^(\d\d):(\d\d)$/);
    if (!d || !t) continue;
    const zeit = new Date(Date.UTC(2000 + +d[3], +d[2] - 1, +d[1], +t[1], +t[2]));
    const r = { zeit };
    for (const k of Object.keys(SPALTEN)) r[k] = idx[k] >= 0 ? zahl(f[idx[k]]) : null;
    reihen.push(r);
  }
  reihen.sort((a, b) => b.zeit - a.zeit); // neueste zuerst
  return { station, reihen };
}

// Neueste Messung mit Temperatur; Luftdruck-Tendenz über 3 Stunden
export function aktuelleMessung(poi) {
  const r = poi.reihen.find(x => x.temp != null);
  if (!r) return null;
  const vor3 = poi.reihen.find(x => x.druck != null && Math.abs((r.zeit - x.zeit) / 3600e3 - 3) < 0.6);
  const tendenz = (r.druck != null && vor3) ? r.druck - vor3.druck : null;
  return { ...r, sicht: r.sichtKm == null ? null : r.sichtKm * 1000, druckTendenz3h: tendenz };
}

// Wetterzustand aus "present_weather" der POI-Datei. Das ist NICHT der Synop-ww-Code, sondern die
// DWD-Zustandstabelle 1–31 (so auch in der Home-Assistant-DWD-Integration genutzt). Unbekannte Werte -> null.
const POI_WETTER = [null, 'Wolkenlos', 'Heiter', 'Bewölkt', 'Bedeckt', 'Nebel', 'Gefrierender Nebel', 'Leichter Regen', 'Regen',
  'Kräftiger Regen', 'Gefrierender Regen', 'Kräftiger gefrierender Regen', 'Schneeregen', 'Kräftiger Schneeregen', 'Leichter Schneefall',
  'Schneefall', 'Kräftiger Schneefall', 'Graupel', 'Regenschauer', 'Kräftiger Regenschauer', 'Schneeregenschauer', 'Kräftiger Schneeregenschauer',
  'Schneeschauer', 'Kräftiger Schneeschauer', 'Graupelschauer', 'Kräftiger Graupelschauer', 'Gewitter ohne Niederschlag', 'Gewitter',
  'Kräftiges Gewitter', 'Gewitter mit Hagel', 'Kräftiges Gewitter mit Hagel', 'Sturmböen'];
export function poiWetterText(code) {
  if (code == null || code < 1 || code > 31) return null;
  return POI_WETTER[Math.round(code)];
}
