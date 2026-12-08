// Wetterzustand, Symbole, gefühlte Temperatur, Stufen in Worten.

// Zustand aus WMO-ww (MOSMIX "ww" bzw. Open-Meteo "weather_code") + Bewölkung + Tag/Nacht
// Rückgabe: { art, text, symbol }
export function zustand({ ww = null, wmo = null, wolken = null, niederschlag = 0, tag = true, temp = null }) {
  const c = ww ?? wmo;
  const N = wolken ?? 50;
  let art, text;
  if (c != null && c >= 95) { art = 'gewitter'; text = c >= 96 && c <= 99 && wmo != null ? 'Gewitter mit Hagel' : 'Gewitter'; }
  else if (c != null && (c === 56 || c === 57 || c === 66 || c === 67)) { art = 'gefrierend'; text = c <= 57 ? 'Gefrierender Niesel' : 'Gefrierender Regen'; }
  else if (c != null && (c === 68 || c === 69 || c === 83 || c === 84)) { art = 'schneeregen'; text = c >= 83 ? 'Schneeregenschauer' : 'Schneeregen'; }
  else if (c != null && ((c >= 70 && c <= 79) || c === 85 || c === 86)) { art = 'schnee'; text = c >= 85 ? 'Schneeschauer' : (c === 75 || c === 74 ? 'Starker Schneefall' : c === 71 || c === 70 ? 'Leichter Schneefall' : 'Schneefall'); }
  else if (c != null && c >= 80 && c <= 82) { art = c === 82 ? 'starkregen' : 'schauer'; text = c === 82 ? 'Kräftige Schauer' : c === 80 ? 'Leichte Schauer' : 'Regenschauer'; }
  else if (c != null && c >= 61 && c <= 65) { art = c >= 64 ? 'starkregen' : 'regen'; text = c >= 64 ? 'Starker Regen' : c <= 61 ? 'Leichter Regen' : 'Regen'; }
  else if (c != null && c >= 50 && c <= 55) { art = 'niesel'; text = c >= 54 ? 'Starker Niesel' : 'Niesel'; }
  else if (c != null && (c >= 40 && c <= 49)) { art = 'nebel'; text = c === 48 || c === 49 ? 'Nebel mit Reifansatz' : 'Nebel'; }
  else if (niederschlag >= 0.2) { art = 'regen'; text = 'Leichter Regen'; }
  else if (N < 12.5) { art = 'klar'; text = tag ? 'Sonnig' : 'Klar'; }
  else if (N < 37.5) { art = 'heiter'; text = tag ? 'Überwiegend sonnig' : 'Überwiegend klar'; }
  else if (N < 62.5) { art = 'wolkig'; text = 'Teils bewölkt'; }
  else if (N < 87.5) { art = 'wolkig'; text = 'Überwiegend bewölkt'; }
  else { art = 'bedeckt'; text = 'Bedeckt'; }
  if (art === 'regen' && temp != null && temp <= 0.5 && c == null) { art = 'schnee'; text = 'Schneefall'; }
  return { art, text, symbol: symbolFuer(art, tag, N) };
}

export function symbolFuer(art, tag, N = 50) {
  switch (art) {
    case 'klar': return tag ? 'sonne' : 'mond';
    case 'heiter': return tag ? 'sonne-wolke' : 'mond-wolke';
    case 'wolkig': return N < 62.5 ? (tag ? 'sonne-wolke' : 'mond-wolke') : 'wolken';
    case 'bedeckt': return 'wolke';
    case 'schauer': return tag ? 'schauer-tag' : 'schauer-nacht';
    default: return art; // nebel, niesel, regen, starkregen, schnee, schneeregen, gefrierend, gewitter
  }
}

// Gefühlte Temperatur: Windchill (T ≤ 10 °C, v > 4,8 km/h), Hitzeindex (T ≥ 26 °C, rF ≥ 40 %), sonst Lufttemperatur
export function gefuehlt(temp, windKmh, feuchte) {
  if (temp == null) return null;
  if (temp <= 10 && windKmh != null && windKmh > 4.8) {
    const v = Math.pow(windKmh, 0.16);
    return Math.min(temp, 13.12 + 0.6215 * temp - 11.37 * v + 0.3965 * temp * v);
  }
  if (temp >= 26 && feuchte != null && feuchte >= 40) {
    const T = temp * 9 / 5 + 32, R = feuchte;
    const HI = -42.379 + 2.04901523 * T + 10.14333127 * R - 0.22475541 * T * R - 0.00683783 * T * T - 0.05481717 * R * R
      + 0.00122874 * T * T * R + 0.00085282 * T * R * R - 0.00000199 * T * T * R * R;
    return Math.max(temp, (HI - 32) * 5 / 9);
  }
  return temp;
}

// Relative Feuchte aus Temperatur und Taupunkt (Magnus)
export function feuchteAus(temp, taupunkt) {
  if (temp == null || taupunkt == null) return null;
  const e = t => Math.exp(17.625 * t / (243.04 + t));
  return Math.max(0, Math.min(100, 100 * e(taupunkt) / e(temp)));
}

// Absolute Feuchte in g/m³ (Wasserdampfmenge in der Luft) aus Temperatur und relativer Feuchte (Magnus)
export function absoluteFeuchte(temp, rf) {
  if (temp == null || rf == null) return null;
  const e = 6.112 * Math.exp(17.62 * temp / (243.12 + temp)) * rf / 100; // Dampfdruck hPa
  return 216.7 * e / (273.15 + temp);
}
// Wie fühlt sich die Feuchte an? Maßgeblich ist der Taupunkt (Schwüle), bei sehr trockener Luft die relative Feuchte.
export function feuchteEmpfinden(taupunkt, rf, temp = null) {
  if (taupunkt == null) return { stufe: null, text: '–' };
  if (taupunkt >= 21) return { stufe: 4, text: 'drückend schwül' };
  if (taupunkt >= 18) return { stufe: 3, text: 'schwül' };
  if (taupunkt >= 16) return { stufe: 2, text: 'etwas schwül' };
  if (rf != null && rf < 30) return { stufe: 0, text: 'sehr trocken' };
  if (rf != null && rf < 45) return { stufe: 0, text: 'trocken' };
  if (rf != null && rf >= 80) return { stufe: 1, text: temp != null && temp <= 8 ? 'feucht, nasskalt' : 'feucht' };
  return { stufe: 1, text: 'angenehm' };
}
// Lüften: Raumluft 20 °C / 50 % enthält ca. 8,6 g/m³. Ist es draußen weniger, trocknet Lüften die Wohnung.
export const RAUM_ABS_FEUCHTE = 8.6;

// Wolkenbasis-Schätzung (Spread × 125 m)
export function wolkenbasisSchaetzung(temp, taupunkt) {
  if (temp == null || taupunkt == null) return null;
  return Math.max(0, (temp - taupunkt) * 125);
}

export function capeStufe(cape) {
  if (cape == null) return { stufe: 0, text: 'unbekannt' };
  if (cape < 100) return { stufe: 0, text: 'keine' };
  if (cape < 500) return { stufe: 1, text: 'gering' };
  if (cape < 1000) return { stufe: 2, text: 'mäßig' };
  if (cape < 2000) return { stufe: 3, text: 'erhöht' };
  return { stufe: 4, text: 'hoch' };
}

export function druckTendenzText(dp3h) {
  if (dp3h == null) return '';
  if (dp3h >= 1) return 'steigend';
  if (dp3h <= -1) return 'fallend';
  if (dp3h > 0.3) return 'leicht steigend';
  if (dp3h < -0.3) return 'leicht fallend';
  return 'gleichbleibend';
}

export function niederschlagsArt(temp, schneeWk, gefrierWk, wmo) {
  if (wmo != null && ((wmo >= 61 && wmo <= 65) || (wmo >= 80 && wmo <= 82) || (wmo >= 51 && wmo <= 55)) && (temp == null || temp > -1)) return 'Regen';
  if (wmo === 66 || wmo === 67 || wmo === 56 || wmo === 57 || (gefrierWk != null && gefrierWk >= 30)) return 'Gefrierender Regen';
  if ((wmo != null && wmo >= 71 && wmo <= 77) || wmo === 85 || wmo === 86 || (schneeWk != null && schneeWk >= 60)) return 'Schnee';
  if (temp != null && temp <= 0.5) return 'Schnee';
  if (temp != null && temp <= 2) return 'Schneeregen';
  return 'Regen';
}
