// Export für „ROAT's Sidebar“: kleine Wetterliste der Favoritenorte als JSON-Array.
// Die Datei selbst schreibt der Windows-Teil (atomar, UTF-8 ohne BOM) – hier entsteht nur der Inhalt.
//
// Format je Ort:
//   { name, temp, icon, wind, windDirection, feelsLike, humidity, isDay, updated }
//   icon: sonnig | heiter | bewölkt | nebel | niesel | regen | schnee | schneeregen | gewitter | sturm
//   updated: Abrufzeitpunkt, ISO 8601 mit Zeitzone (z. B. 2026-12-08T16:55:00+01:00)

import { zustand, gefuehlt } from './wetter.js';

export const SIDEBAR_MAX_ORTE = 4;

// Sturm: mittlerer Wind ab Beaufort 8 (≥ 62 km/h) oder Böen ab Beaufort 9 (≥ 75 km/h). Gewitter hat Vorrang.
export const STURM_WIND_KMH = 62;
export const STURM_BOEEN_KMH = 75;

const ICON_AUS_ART = {
  klar: 'sonnig', heiter: 'heiter', wolkig: 'bewölkt', bedeckt: 'bewölkt', nebel: 'nebel',
  niesel: 'niesel', regen: 'regen', schauer: 'regen', starkregen: 'regen',
  gefrierend: 'regen', schnee: 'schnee', schneeregen: 'schneeregen', gewitter: 'gewitter',
};

/** Deutsches Symbolwort aus dem Wetterzustand (art aus DWD-ww/WMO-Code bzw. Bewölkung) plus Wind. */
export function sidebarIcon(art, windKmh = null, boeenKmh = null, wwCode = null) {
  let icon = ICON_AUS_ART[art] || 'bewölkt';
  if (art === 'gefrierend' && wwCode != null && wwCode <= 57) icon = 'niesel'; // gefrierender Niesel
  const sturm = (windKmh != null && windKmh >= STURM_WIND_KMH) || (boeenKmh != null && boeenKmh >= STURM_BOEEN_KMH);
  if (sturm && icon !== 'gewitter') icon = 'sturm';
  return icon;
}

const RICHTUNG8 = ['N', 'NO', 'O', 'SO', 'S', 'SW', 'W', 'NW'];
/** Windrichtung (Grad, woher) als deutsche 8er-Himmelsrichtung, z. B. 225° → „SW“. */
export function richtung8(grad) {
  if (grad == null || !Number.isFinite(grad)) return null;
  return RICHTUNG8[Math.round((((grad % 360) + 360) % 360) / 45) % 8];
}

/** ISO 8601 mit Zeitzonen-Versatz des PCs, z. B. 2026-12-08T16:55:00+01:00. */
export function isoMitZone(d) {
  const p = n => String(Math.abs(Math.trunc(n))).padStart(2, '0');
  const off = -d.getTimezoneOffset();
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
    + `${off >= 0 ? '+' : '-'}${p(off / 60)}:${p(off % 60)}`;
}

const runde = (v, n = 0) => (v == null || !Number.isFinite(v)) ? null : Math.round(v * 10 ** n) / 10 ** n;

/** Ein Eintrag des Feeds. */
export function feedEintrag({ name, temp, art, ww = null, windKmh, boeenKmh = null, windRichtung, gefuehltC, feuchte, tag, zeit }) {
  return {
    name,
    temp: runde(temp, 1),
    icon: sidebarIcon(art, windKmh, boeenKmh, ww),
    wind: runde(windKmh, 0),
    windDirection: richtung8(windRichtung),
    feelsLike: runde(gefuehltC, 1),
    humidity: runde(feuchte, 0),
    isDay: !!tag,
    updated: isoMitZone(zeit),
  };
}

/** Eintrag aus dem vollen App-Modell (aktiver Ort: DWD-Messung/MOSMIX/ICON wie in der App angezeigt). */
export function eintragAusModell(name, m) {
  const j = m.jetzt;
  return feedEintrag({
    name, temp: j.temp, art: j.zustand?.art, windKmh: j.windKmh, boeenKmh: j.boeenKmh, windRichtung: j.windRichtung,
    gefuehltC: j.gefuehlt, feuchte: j.feuchte, tag: j.tag, zeit: m.erstellt,
  });
}

/** Eintrag aus einem Punkt der DWD-ICON-Abfrage (Open-Meteo, Feld „current“). */
export function eintragAusIcon(name, c, zeit) {
  if (!c || c.temperature_2m == null) return null;
  const tag = c.is_day === 1;
  const z = zustand({ wmo: c.weather_code, wolken: c.cloud_cover, niederschlag: c.precipitation ?? 0, tag, temp: c.temperature_2m });
  return feedEintrag({
    name, temp: c.temperature_2m, art: z.art, ww: c.weather_code, windKmh: c.wind_speed_10m, boeenKmh: c.wind_gusts_10m,
    windRichtung: c.wind_direction_10m, gefuehltC: gefuehlt(c.temperature_2m, c.wind_speed_10m, c.relative_humidity_2m),
    feuchte: c.relative_humidity_2m, tag, zeit,
  });
}
