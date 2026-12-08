// DWD-ICON-Modelldaten (über Open-Meteo /v1/dwd-icon, Zeiten in UTC angefordert) und Ensemble (ECMWF ENS + NCEP GEFS).

const utc = s => new Date(s.length === 16 ? s + ':00Z' : s + 'Z');

export function parseIcon(json) {
  const h = json?.hourly;
  if (!h || !Array.isArray(h.time)) throw new Error('ICON: keine Stundenwerte');
  const off = (json.utc_offset_seconds || 0) * 1000; // bei timezone=GMT = 0
  const n = h.time.length, out = [];
  const g = (k, i) => (h[k] ? h[k][i] : null) ?? null;
  for (let i = 0; i < n; i++) {
    if (g('temperature_2m', i) == null) continue; // Ende der Modellreichweite
    out.push({
      zeit: new Date(utc(h.time[i]).getTime() - off),
      temp: g('temperature_2m', i), taupunkt: g('dew_point_2m', i), feuchte: g('relative_humidity_2m', i), gefuehltModell: g('apparent_temperature', i),
      niederschlag: g('precipitation', i), regen: g('rain', i), schneeCm: g('snowfall', i), schauer: g('showers', i), wmo: g('weather_code', i),
      wolken: g('cloud_cover', i), wolkenTief: g('cloud_cover_low', i), wolkenMittel: g('cloud_cover_mid', i), wolkenHoch: g('cloud_cover_high', i),
      druck: g('pressure_msl', i), windKmh: g('wind_speed_10m', i), windRichtung: g('wind_direction_10m', i), boeenKmh: g('wind_gusts_10m', i),
      wind80: g('wind_speed_80m', i), wind120: g('wind_speed_120m', i), richtung80: g('wind_direction_80m', i), richtung120: g('wind_direction_120m', i),
      cape: g('cape', i), nullgradgrenze: g('freezing_level_height', i), schneefallgrenze: g('snowfall_height', i), istTag: g('is_day', i), sonneSek: g('sunshine_duration', i),
    });
  }
  return out;
}

// ---- Ensemble ----
export function perzentil(werte, p) {
  const a = werte.filter(v => v != null && Number.isFinite(v)).sort((x, y) => x - y);
  if (!a.length) return null;
  const pos = (a.length - 1) * p, lo = Math.floor(pos), hi = Math.ceil(pos);
  return a[lo] + (a[hi] - a[lo]) * (pos - lo);
}

// Verlässlichkeit aus der Bandbreite (10.–90. Perzentil des Höchstwerts)
export function verlaesslichkeit(spanne) {
  if (spanne == null) return { stufe: 0, text: 'UNBEKANNT', punkte: '○○○' };
  if (spanne <= 3) return { stufe: 3, text: 'SICHER', punkte: '●●●' };
  if (spanne <= 6) return { stufe: 2, text: 'MITTEL', punkte: '●●○' };
  return { stufe: 1, text: 'UNSICHER', punkte: '●○○' };
}

export function parseEnsemble(json) {
  const d = json?.daily;
  if (!d || !Array.isArray(d.time)) throw new Error('Ensemble: keine Tageswerte');
  const keys = Object.keys(d);
  const sammeln = praefix => keys.filter(k => k.startsWith(praefix + '_') && (k.includes('ecmwf') || k.includes('gefs') || k.includes('gfs')));
  const kMax = sammeln('temperature_2m_max'), kMin = sammeln('temperature_2m_min'), kRR = sammeln('precipitation_sum');
  const tage = d.time.map((t, i) => {
    const max = kMax.map(k => d[k][i]).filter(v => v != null);
    const min = kMin.map(k => d[k][i]).filter(v => v != null);
    const rr = kRR.map(k => d[k][i]).filter(v => v != null);
    if (!max.length) return null;
    const p10 = perzentil(max, 0.1), p90 = perzentil(max, 0.9);
    return {
      datum: t, laeufe: max.length,
      max: { p10, p50: perzentil(max, 0.5), p90 }, min: { p10: perzentil(min, 0.1), p50: perzentil(min, 0.5), p90: perzentil(min, 0.9) },
      regenWk: rr.length ? Math.round(100 * rr.filter(v => v >= 0.5).length / rr.length) : null, regenMedian: perzentil(rr, 0.5),
      verl: verlaesslichkeit(p90 - p10),
    };
  }).filter(Boolean);
  const laeufe = Math.max(0, ...tage.map(t => t.laeufe));
  return { tage, laeufe, modelle: ['ECMWF ENS', 'NCEP GEFS'] };
}
