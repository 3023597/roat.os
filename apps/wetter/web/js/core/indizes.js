// Indizes der Wetterseiten: Himmelsröte, Goldene Wolken, Nebel, Drohnenwetter. Gleiche Formeln wie in der Android-Version.

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));

// "Leinwand" aus mittelhohen/hohen Wolken: ideal 30–70 %
function leinwand(mittel, hoch) {
  const c = clamp((mittel ?? 0) * 0.7 + (hoch ?? 0), 0, 100);
  if (c < 5) return { f: 0.1, c };
  if (c < 30) return { f: 0.1 + 0.9 * Math.pow((c - 5) / 25, 1.5), c };
  if (c <= 70) return { f: 1, c };
  return { f: Math.max(0.2, 1 - 0.8 * (c - 70) / 30), c };
}

/**
 * Himmelsröte (Morgen-/Abendrot), Index 0–100.
 * e: { tief, mittel, hoch (lokal, %), tiefFern (Mittel der tiefen Wolken 50–300 km in Sonnenrichtung, %|null),
 *      niederschlag (mm/h), sicht (m), feuchte (%) }
 */
export function himmelsroete(e) {
  const gruende = [];
  const L = leinwand(e.mittel, e.hoch);
  if (L.c < 5) gruende.push('kaum mittelhohe/hohe Wolken als „Leinwand“');
  else if (L.c <= 70 && L.c >= 30) gruende.push(`gute Wolkenleinwand (${Math.round(L.c)} % mittel/hoch)`);
  else if (L.c > 70) gruende.push(`Wolkenleinwand sehr dicht (${Math.round(L.c)} %)`);
  else gruende.push(`dünne Wolkenleinwand (${Math.round(L.c)} %)`);
  const fTief = 1 - 0.85 * Math.pow(clamp((e.tief ?? 0) / 100), 1.3);
  if ((e.tief ?? 0) > 60) gruende.push('tiefe Wolken über dem Ort');
  const fern = e.tiefFern ?? e.tief ?? 0;
  const fHor = 1 - 0.9 * clamp(fern / 100);
  if (e.tiefFern != null) gruende.push(fern < 30 ? 'Horizont Richtung Sonne frei' : fern < 65 ? 'Horizont Richtung Sonne teils verdeckt' : 'Horizont Richtung Sonne zu');
  const rr = e.niederschlag ?? 0;
  const fRR = rr > 0.5 ? 0.3 : rr > 0.1 ? 0.6 : 1;
  if (rr > 0.1) gruende.push('Niederschlag');
  const vv = e.sicht;
  const fVis = vv == null ? 1 : vv < 2000 ? 0.35 : vv < 8000 ? 0.75 : 1;
  if (vv != null && vv < 8000) gruende.push(vv < 2000 ? 'Nebel/sehr trübe Luft' : 'diesige Luft');
  const wert = Math.round(100 * L.f * fTief * fHor * fRR * fVis);
  return { wert, stufe: stufeText(wert), gruende };
}

// Goldene Wolken: Wolken, die von tiefstehender Sonne golden angestrahlt werden (Index 0–100)
export function goldeneWolken(e) {
  const gruende = [];
  const ges = clamp((e.tief ?? 0) * 0.5 + (e.mittel ?? 0) * 0.8 + (e.hoch ?? 0) * 0.6, 0, 100);
  let f;
  if (ges < 8) { f = 0.1; gruende.push('zu wenige Wolken'); }
  else if (ges < 20) f = 0.1 + 0.9 * (ges - 8) / 12;
  else if (ges <= 65) { f = 1; gruende.push(`aufgelockerte Bewölkung (${Math.round(ges)} %)`); }
  else { f = Math.max(0.15, 1 - (ges - 65) / 40); gruende.push('Bewölkung recht dicht'); }
  const fern = e.tiefFern ?? e.tief ?? 0;
  const fHor = 1 - 0.85 * clamp(fern / 100);
  if (fern >= 65) gruende.push('Sonne am Horizont verdeckt');
  else if (e.tiefFern != null && fern < 30) gruende.push('Sonne kann unter den Wolken durchscheinen');
  const rr = e.niederschlag ?? 0;
  const fRR = rr > 0.5 ? 0.35 : rr > 0.1 ? 0.65 : 1;
  if (rr > 0.1) gruende.push('Niederschlag');
  const wert = Math.round(100 * f * fHor * fRR);
  return { wert, stufe: stufeText(wert), gruende };
}

function stufeText(w) { return w >= 70 ? 'sehr gut' : w >= 50 ? 'gut' : w >= 30 ? 'mäßig' : w >= 15 ? 'gering' : 'kaum'; }

// Nebelwahrscheinlichkeit: MOSMIX wwM (falls vorhanden) kombiniert mit eigener Abschätzung
export function nebelWahrscheinlichkeit({ wwM = null, temp = null, taupunkt = null, windKmh = null, feuchte = null, sicht = null }) {
  let eigen = null;
  if (temp != null && taupunkt != null) {
    const spread = Math.max(0, temp - taupunkt);
    const fS = clamp(1 - spread / 3);
    const fW = windKmh == null ? 0.7 : windKmh < 8 ? 1 : windKmh < 15 ? 0.6 : windKmh < 25 ? 0.25 : 0.1;
    const fF = feuchte == null ? 0.8 : feuchte >= 97 ? 1 : feuchte >= 93 ? 0.75 : feuchte >= 88 ? 0.4 : 0.1;
    eigen = 100 * fS * fW * fF;
    if (sicht != null && sicht < 1000) eigen = Math.max(eigen, 85);
  }
  const wert = wwM != null ? (eigen != null ? 0.7 * wwM + 0.3 * eigen : wwM) : eigen;
  return { wert: wert == null ? null : Math.round(wert), mosmix: wwM, eigen: eigen == null ? null : Math.round(eigen) };
}

// ---------- Drohnenwetter ----------
export const DROHNE_STANDARD = { maxWindMs: 10.7, maxBoeMs: 12.8, minTemp: 0, maxTemp: 40, minSichtM: 3000, minBasisM: 150, maxKp: 5, gewichtsklasse: 'C0 (< 250 g)' };

export function drohnenAmpel(s, g = DROHNE_STANDARD) {
  const gruende = []; let stufe = 0; // 0 ok, 1 Vorsicht, 2 nicht fliegen
  const hoch = (n, t) => { if (n > stufe) stufe = n; gruende.push(t); };
  const ms = v => v == null ? null : v / 3.6;
  const w10 = ms(s.windKmh), wH = ms(s.wind120 ?? s.wind80), b = ms(s.boeenKmh);
  if (w10 != null) { if (w10 > g.maxWindMs) hoch(2, `Wind ${w10.toFixed(1).replace('.', ',')} m/s am Boden`); else if (w10 > g.maxWindMs * 0.75) hoch(1, 'Wind nahe am Grenzwert'); }
  if (wH != null) { if (wH > g.maxWindMs * 1.2) hoch(2, `Wind in Flughöhe ${wH.toFixed(1).replace('.', ',')} m/s`); else if (wH > g.maxWindMs) hoch(1, `Wind in Flughöhe ${wH.toFixed(1).replace('.', ',')} m/s`); }
  if (b != null) { if (b > g.maxBoeMs * 1.15) hoch(2, `Böen ${b.toFixed(1).replace('.', ',')} m/s`); else if (b > g.maxBoeMs) hoch(1, 'böig'); }
  if ((s.niederschlag ?? 0) >= 0.1) hoch(2, 'Niederschlag'); else if ((s.regenWk ?? 0) >= 40) hoch(1, `Regenrisiko ${Math.round(s.regenWk)} %`);
  if (s.sicht != null) { if (s.sicht < 1000) hoch(2, 'Sicht unter 1 km'); else if (s.sicht < g.minSichtM) hoch(1, 'eingeschränkte Sicht'); }
  if (s.temp != null) { if (s.temp < g.minTemp - 10) hoch(2, 'sehr kalt – Akku'); else if (s.temp < g.minTemp) hoch(1, 'kalt – Akkuleistung sinkt'); else if (s.temp > g.maxTemp) hoch(1, 'sehr heiß'); }
  if (s.wolkenbasis != null) { if (s.wolkenbasis < 80) hoch(2, 'Wolkenbasis sehr tief'); else if (s.wolkenbasis < g.minBasisM) hoch(1, 'Wolkenbasis tief'); }
  if (s.tag === false) hoch(1, 'Dunkelheit');
  if (s.kp != null && s.kp >= g.maxKp) hoch(1, `Kp-Index ${s.kp} (GPS-Störungen möglich)`);
  if ((s.gewitterWk ?? 0) >= 30 || (s.cape ?? 0) >= 1000) hoch(2, 'Gewittergefahr');
  return { stufe, text: ['Fliegen ok', 'Vorsicht', 'Nicht fliegen'][stufe], gruende };
}

// Kp-Index (NOAA SWPC, optional): Array von Arrays oder Objekten
export function parseKp(json, jetzt = new Date()) {
  if (!Array.isArray(json) || json.length < 2) return null;
  let zeilen = json;
  if (Array.isArray(json[0])) { const kopf = json[0]; zeilen = json.slice(1).map(r => Object.fromEntries(kopf.map((k, i) => [k, r[i]]))); }
  const mitZeit = zeilen.map(r => ({ t: new Date(String(r.time_tag).replace(' ', 'T') + (String(r.time_tag).endsWith('Z') ? '' : 'Z')), kp: Number(r.kp ?? r.Kp) })).filter(r => Number.isFinite(r.kp) && !isNaN(r.t));
  const naechster = mitZeit.filter(r => r.t <= jetzt).pop() || mitZeit[0];
  return naechster ? { kp: naechster.kp, zeit: naechster.t, reihe: mitZeit } : null;
}
