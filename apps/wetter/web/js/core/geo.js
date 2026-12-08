// Geodätische Hilfsfunktionen
const R = 6371.0088; // mittlerer Erdradius in km
const rad = d => d * Math.PI / 180;
const deg = r => r * 180 / Math.PI;

export function entfernungKm(lat1, lon1, lat2, lon2) {
  const dLat = rad(lat2 - lat1), dLon = rad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

// Zielpunkt bei Start, Richtung (Grad, 0 = Nord) und Entfernung (km)
export function zielpunkt(lat, lon, richtungGrad, distKm) {
  const d = distKm / R, b = rad(richtungGrad), p1 = rad(lat), l1 = rad(lon);
  const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(b));
  const l2 = l1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
  return { lat: deg(p2), lon: ((deg(l2) + 540) % 360) - 180 };
}

// Liegt der Punkt grob im Bereich der DWD-Radar-/Warnprodukte (Deutschland + Randgebiete)?
export function imDwdGebiet(lat, lon) {
  return lat >= 46.6 && lat <= 55.6 && lon >= 4.6 && lon <= 16.4;
}
// In Deutschland (grobe Hülle, für Warnungen)
export function inDeutschland(lat, lon) { return lat >= 47.2 && lat <= 55.1 && lon >= 5.8 && lon <= 15.1; }

// Temperatur-Höhenkorrektur (0,65 K / 100 m). Ergebnis: Korrektur in K, die auf den Stationswert addiert wird.
export function hoehenKorrektur(stationHoeheM, ortHoeheM) {
  if (stationHoeheM == null || ortHoeheM == null) return 0;
  return -(ortHoeheM - stationHoeheM) * 0.0065;
}
