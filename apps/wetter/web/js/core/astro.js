// Astronomie lokal berechnet (ohne Internet): Sonne, Dämmerungen, goldene/blaue Stunde, Mond.
// Formeln nach Meeus/Astronomical Almanac in der verbreiteten vereinfachten Form (Genauigkeit ~1 min).
const RAD = Math.PI / 180, TAG_MS = 86400000, J1970 = 2440588, J2000 = 2451545;
const ekl = RAD * 23.4397;

const zuJulian = d => d.valueOf() / TAG_MS - 0.5 + J1970;
const vonJulian = j => new Date((j + 0.5 - J1970) * TAG_MS);
const tageSeit2000 = d => zuJulian(d) - J2000;

const rektaszension = (l, b) => Math.atan2(Math.sin(l) * Math.cos(ekl) - Math.tan(b) * Math.sin(ekl), Math.cos(l));
const deklination = (l, b) => Math.asin(Math.sin(b) * Math.cos(ekl) + Math.cos(b) * Math.sin(ekl) * Math.sin(l));
const azimutRoh = (H, phi, dec) => Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(phi) - Math.tan(dec) * Math.cos(phi));
const hoeheRoh = (H, phi, dec) => Math.asin(Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(H));
const sternzeit = (d, lw) => RAD * (280.16 + 360.9856235 * d) - lw;
function refraktion(h) { if (h < 0) h = 0; return 0.0002967 / Math.tan(h + 0.00312536 / (h + 0.08901179)); }

const mittlereAnomalie = d => RAD * (357.5291 + 0.98560028 * d);
function eklLaenge(M) {
  const C = RAD * (1.9148 * Math.sin(M) + 0.02 * Math.sin(2 * M) + 0.0003 * Math.sin(3 * M));
  return M + C + RAD * 102.9372 + Math.PI;
}
function sonnenKoord(d) { // vereinfacht, nur für die Mondbeleuchtung
  const M = mittlereAnomalie(d), L = eklLaenge(M);
  return { dec: deklination(L, 0), ra: rektaszension(L, 0) };
}

// ---------- Sonne nach NOAA-Solarrechner (Meeus), Genauigkeit < 1 min ----------
function noaaSonne(jd) {
  const T = (jd - J2000) / 36525;
  const L0 = (280.46646 + T * (36000.76983 + 0.0003032 * T)) % 360;
  const M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
  const e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
  const C = Math.sin(M * RAD) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * M * RAD) * (0.019993 - 0.000101 * T) + Math.sin(3 * M * RAD) * 0.000289;
  const om = 125.04 - 1934.136 * T, lam = L0 + C - 0.00569 - 0.00478 * Math.sin(om * RAD);
  const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60, eps = eps0 + 0.00256 * Math.cos(om * RAD);
  const dec = Math.asin(Math.sin(eps * RAD) * Math.sin(lam * RAD));
  const y = Math.tan(eps * RAD / 2) ** 2;
  const eot = 4 / RAD * (y * Math.sin(2 * L0 * RAD) - 2 * e * Math.sin(M * RAD) + 4 * e * y * Math.sin(M * RAD) * Math.cos(2 * L0 * RAD)
    - 0.5 * y * y * Math.sin(4 * L0 * RAD) - 1.25 * e * e * Math.sin(2 * M * RAD)); // Zeitgleichung in Minuten
  return { dec, eot };
}

// Sonnenstand: Höhe (geometrisch) und Azimut in Grad (ab Nord im Uhrzeigersinn)
export function sonnenPosition(date, lat, lon) {
  const { dec, eot } = noaaSonne(zuJulian(date));
  const minUtc = ((date.getTime() / 60000) % 1440 + 1440) % 1440;
  const wahreSonnenzeit = (minUtc + eot + 4 * lon + 2880) % 1440;
  const ha = (wahreSonnenzeit / 4 - 180) * RAD;
  const phi = lat * RAD;
  const cosZ = Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(ha);
  const zen = Math.acos(Math.max(-1, Math.min(1, cosZ)));
  const az = Math.atan2(Math.sin(ha), Math.cos(ha) * Math.sin(phi) - Math.tan(dec) * Math.cos(phi)) / RAD + 180;
  return { hoehe: 90 - zen / RAD, azimut: (az + 360) % 360 };
}

const beobachterKorr = hoehe => -2.076 * Math.sqrt(Math.max(0, hoehe || 0)) / 60;

// Zeitpunkte, an denen die Sonne die Höhe h0 (Grad) erreicht – für den Kalendertag (UTC-Datum von `date`)
export function sonnenZeiten(date, lat, lon, ortHoehe = 0) {
  const tagJd = Math.floor(zuJulian(date) - 0.5) + 0.5; // 0 Uhr UTC
  const dh = beobachterKorr(ortHoehe);
  const phi = lat * RAD;
  const mittagMin = () => { let n = 720 - 4 * lon - noaaSonne(tagJd + 0.5).eot; n = 720 - 4 * lon - noaaSonne(tagJd + n / 1440).eot; return n; };
  const nMin = mittagMin();
  const ereignis = (h0, richtung) => {
    let t = nMin;
    for (let i = 0; i < 3; i++) {
      const { dec, eot } = noaaSonne(tagJd + t / 1440);
      const cosH = (Math.sin((h0 + dh) * RAD) - Math.sin(phi) * Math.sin(dec)) / (Math.cos(phi) * Math.cos(dec));
      if (cosH > 1 || cosH < -1) return null;
      const ha = Math.acos(cosH) / RAD;
      const noon = 720 - 4 * lon - eot;
      t = noon + richtung * 4 * ha;
    }
    return vonJulian(tagJd + t / 1440);
  };
  const paar = h0 => [ereignis(h0, -1), ereignis(h0, 1)];
  const [aufgang, untergang] = paar(-0.833);
  const [buergAnf, buergEnde] = paar(-6);
  const [nautAnf, nautEnde] = paar(-12);
  const [astroAnf, astroEnde] = paar(-18);
  const [gold6Mo, gold6Ab] = paar(6);
  const [m4Mo, m4Ab] = paar(-4);
  const mittag = vonJulian(tagJd + nMin / 1440);
  const mittagHoehe = sonnenPosition(mittag, lat, lon).hoehe;
  return {
    mittag, mittagHoehe,
    aufgang, untergang, buergAnf, buergEnde, nautAnf, nautEnde, astroAnf, astroEnde,
    // Goldene Stunde: Sonnenhöhe −4° … +6°, Blaue Stunde: −6° … −4°
    goldMorgen: [m4Mo, gold6Mo], goldAbend: [gold6Ab, m4Ab],
    blauMorgen: [buergAnf, m4Mo], blauAbend: [m4Ab, buergEnde],
    tageslaengeMin: aufgang && untergang ? (untergang - aufgang) / 60000 : (mittagHoehe > 0 ? 1440 : 0),
  };
}

// ---------- Mond ----------
function mondKoord(d) {
  const L = RAD * (218.316 + 13.176396 * d), M = RAD * (134.963 + 13.064993 * d), F = RAD * (93.272 + 13.229350 * d);
  const l = L + RAD * 6.289 * Math.sin(M), b = RAD * 5.128 * Math.sin(F), dist = 385001 - 20905 * Math.cos(M);
  return { ra: rektaszension(l, b), dec: deklination(l, b), dist };
}

export function mondPosition(date, lat, lon) {
  const lw = RAD * -lon, phi = RAD * lat, d = tageSeit2000(date);
  const c = mondKoord(d), H = sternzeit(d, lw) - c.ra;
  let h = hoeheRoh(H, phi, c.dec);
  const pa = Math.atan2(Math.sin(H), Math.tan(phi) * Math.cos(c.dec) - Math.sin(c.dec) * Math.cos(H));
  h = h + refraktion(h);
  return { hoehe: h / RAD, azimut: ((azimutRoh(H, phi, c.dec) / RAD) + 180 + 360) % 360, entfernungKm: c.dist, parallaktisch: pa };
}

// Beleuchteter Anteil (0..1), Phase (0 = Neumond, 0.25 = erstes Viertel, 0.5 = Vollmond, 0.75 = letztes Viertel)
export function mondBeleuchtung(date) {
  const d = tageSeit2000(date || new Date()), s = sonnenKoord(d), m = mondKoord(d), sdist = 149598000;
  const phi = Math.acos(Math.sin(s.dec) * Math.sin(m.dec) + Math.cos(s.dec) * Math.cos(m.dec) * Math.cos(s.ra - m.ra));
  const inc = Math.atan2(sdist * Math.sin(phi), m.dist - sdist * Math.cos(phi));
  const winkel = Math.atan2(Math.cos(s.dec) * Math.sin(s.ra - m.ra), Math.sin(s.dec) * Math.cos(m.dec) - Math.cos(s.dec) * Math.sin(m.dec) * Math.cos(s.ra - m.ra));
  return { anteil: (1 + Math.cos(inc)) / 2, phase: 0.5 + 0.5 * inc * (winkel < 0 ? -1 : 1) / Math.PI, winkel };
}

export function mondPhasenName(phase) {
  const p = ((phase % 1) + 1) % 1;
  if (p < 0.03 || p > 0.97) return 'Neumond';
  if (p < 0.22) return 'Zunehmende Sichel';
  if (p < 0.28) return 'Erstes Viertel';
  if (p < 0.47) return 'Zunehmender Mond';
  if (p < 0.53) return 'Vollmond';
  if (p < 0.72) return 'Abnehmender Mond';
  if (p < 0.78) return 'Letztes Viertel';
  return 'Abnehmende Sichel';
}

// Mondauf-/-untergang ab `start` innerhalb von 24 h (Suche in 10-min-Schritten, lineare Interpolation)
export function mondZeiten(start, lat, lon) {
  const h0 = 0.133;
  let auf = null, unter = null;
  let t0 = start.getTime(), v0 = mondPosition(new Date(t0), lat, lon).hoehe - h0;
  for (let i = 1; i <= 144; i++) {
    const t1 = start.getTime() + i * 600000;
    const v1 = mondPosition(new Date(t1), lat, lon).hoehe - h0;
    if (v0 < 0 && v1 >= 0 && !auf) auf = new Date(t0 + (t1 - t0) * (-v0 / (v1 - v0)));
    if (v0 >= 0 && v1 < 0 && !unter) unter = new Date(t0 + (t1 - t0) * (v0 / (v0 - v1)));
    t0 = t1; v0 = v1;
  }
  const immer = !auf && !unter;
  return { aufgang: auf, untergang: unter, immerOben: immer && v0 > 0, immerUnten: immer && v0 <= 0 };
}

// Ist es an diesem Ort Tag? (Sonne über −0,833°)
export function istTag(date, lat, lon) { return sonnenPosition(date, lat, lon).hoehe > -0.833; }

// Bahnen über einen Tag (für das Horizont-Diagramm): alle 15 min
export function bahnen(tagStart, lat, lon) {
  const sonne = [], mond = [];
  for (let i = 0; i <= 96; i++) {
    const t = new Date(tagStart.getTime() + i * 900000);
    const s = sonnenPosition(t, lat, lon), m = mondPosition(t, lat, lon);
    sonne.push({ t, ...s }); mond.push({ t, hoehe: m.hoehe, azimut: m.azimut });
  }
  return { sonne, mond };
}
