// Datenmischung: aus Messung, MOSMIX, ICON, Radar, Ensemble, Warnungen entsteht ein einheitliches Wettermodell.
// Regeln (Auftrag 2.2): Jetzt = Messung (≤ 60 min alt), sonst Modell. 0–48 h = ICON/MOSMIX mit MOS-Werten für Temperatur
// und Wind, 2–7 Tage = MOSMIX_L/ICON, 8–16 Tage = Ensemble-Band. Jeder Wert trägt seine Quelle.
import { mosmixStunde } from './mosmix.js';
import { hoehenKorrektur } from './geo.js';
import { zustand, gefuehlt, feuchteAus, wolkenbasisSchaetzung, niederschlagsArt } from './wetter.js';
import { sonnenZeiten, sonnenPosition } from './astro.js';
import { tagesbeginn, teile, uhrzeit, zahl, tagSchluessel } from './format.js';
import { poiWetterText } from './messung.js';

const STD = 3600e3;
const rundeStunde = d => new Date(Math.floor(d.getTime() / STD) * STD);

export function mischen(q) {
  const jetzt = q.jetzt || new Date();
  const ort = q.ort;
  const tz = ort.tz || 'Europe/Berlin';
  const quellen = {};

  // ---------- MOSMIX vorbereiten ----------
  const mos = q.mosmix?.daten || null;
  const mosStation = q.mosmix?.station || null;
  const korr = mos && mosStation ? hoehenKorrektur(mosStation.hoehe, ort.hoehe) : 0;
  const mosIdx = new Map();
  if (mos) mos.zeiten.forEach((t, i) => mosIdx.set(t.getTime(), i));
  const iconIdx = new Map();
  (q.icon || []).forEach((h, i) => iconIdx.set(h.zeit.getTime(), i));

  // ---------- Stundenreihe ----------
  const start = new Date(rundeStunde(jetzt).getTime() - 6 * STD);
  const zeiten = new Set();
  if (mos) mos.zeiten.forEach(t => { if (t >= start) zeiten.add(t.getTime()); });
  (q.icon || []).forEach(h => { if (h.zeit >= start) zeiten.add(h.zeit.getTime()); });
  const sortiert = [...zeiten].sort((a, b) => a - b);

  const stunden = [];
  for (const ms of sortiert) {
    const t = new Date(ms);
    const dtH = (ms - jetzt.getTime()) / STD;
    const mi = mosIdx.get(ms), ii = iconIdx.get(ms);
    const m = mi != null ? mosmixStunde(mos, mi) : null;
    const ic = ii != null ? q.icon[ii] : null;
    if (!m && !ic) continue;
    const nah = dtH < 48; // 0–48 h: Niederschlag/Wolken/Zustand aus ICON
    const qu = {};
    const wahl = (feld, mv, iv, mosZuerst = true) => {
      const a = mosZuerst ? [[mv, 'MOSMIX'], [iv, 'ICON']] : [[iv, 'ICON'], [mv, 'MOSMIX']];
      for (const [v, n] of a) if (v != null && Number.isFinite(v)) { qu[feld] = n; return v; }
      return null;
    };
    const temp = wahl('temp', m?.temp != null ? m.temp + korr : null, ic?.temp);
    const taupunkt = wahl('taupunkt', m?.taupunkt != null ? m.taupunkt + korr : null, ic?.taupunkt);
    const windKmh = wahl('wind', m?.windKmh, ic?.windKmh);
    const boeenKmh = wahl('boeen', m?.boeenKmh, ic?.boeenKmh);
    const windRichtung = wahl('richtung', m?.windRichtung, ic?.windRichtung);
    const niederschlag = wahl('niederschlag', m?.niederschlag, ic?.niederschlag, !nah);
    const wolken = wahl('wolken', m?.wolken, ic?.wolken, !nah);
    const wolkenTief = wahl('wolkenTief', m?.wolkenTief, ic?.wolkenTief, !nah);
    const wolkenMittel = wahl('wolkenMittel', m?.wolkenMittel, ic?.wolkenMittel, !nah);
    const wolkenHoch = wahl('wolkenHoch', m?.wolkenHoch, ic?.wolkenHoch, !nah);
    const druck = wahl('druck', m?.druck, ic?.druck);
    const sicht = wahl('sicht', m?.sicht, null);
    const feuchte = feuchteAus(temp, taupunkt) ?? ic?.feuchte ?? null;
    const sonne = sonnenPosition(new Date(ms - 1800e3), ort.lat, ort.lon); // Stundenmitte (Werte gelten für die vergangene Stunde)
    const tag = sonne.hoehe > -0.833;
    // Zustand: nah = ICON-Wettercode, sonst MOSMIX ww
    const ww = !nah && m?.ww != null ? m.ww : (ic ? null : m?.ww ?? null);
    const wmo = ic?.wmo ?? null;
    const z = zustand({ ww: nah ? (ic ? null : m?.ww) : (m?.ww ?? null), wmo: (nah || !m) ? wmo : null, wolken, niederschlag: niederschlag ?? 0, tag, temp });
    qu.zustand = (nah && ic) || !m ? 'ICON' : 'MOSMIX';
    const basis = wolkenbasisSchaetzung(temp, taupunkt);
    stunden.push({
      zeit: t, dtH, temp, taupunkt, feuchte, gefuehlt: gefuehlt(temp, windKmh, feuchte), windKmh, boeenKmh, windRichtung,
      wind80: ic?.wind80 ?? null, wind120: ic?.wind120 ?? null, richtung80: ic?.richtung80 ?? null, richtung120: ic?.richtung120 ?? null,
      niederschlag, regenWk: m?.regenWk ?? (niederschlag != null ? (niederschlag >= 0.1 ? 70 : 5) : null), druck, sicht,
      wolken, wolkenTief, wolkenMittel, wolkenHoch, wolkenbasis: basis, basisGeschaetzt: true,
      cape: ic?.cape ?? null, schneefallgrenze: ic?.schneefallgrenze ?? null, nullgradgrenze: ic?.nullgradgrenze ?? null,
      nebelWk: m?.nebelWk ?? null, gewitterWk: m?.gewitterWk ?? null, schneeWk: m?.schneeWk ?? null, gefrierWk: m?.gefrierWk ?? null,
      sonneSek: m?.sonneSek ?? ic?.sonneSek ?? null, wmo, ww: m?.ww ?? null,
      art: niederschlagsArt(temp, m?.schneeWk, m?.gefrierWk, wmo),
      tag, sonnenhoehe: sonne.hoehe, zustand: z, quelle: qu,
    });
  }
  if (!stunden.length) throw new Error('Keine Vorhersagedaten verfügbar');

  quellen.stunden = [
    q.icon?.length ? 'DWD ICON (D2/EU/global, über Open-Meteo)' : null,
    mos ? `DWD MOSMIX_L, Station ${titel(mosStation?.name || mos.station.name)}${mosStation?.km != null ? ` (${Math.round(mosStation.km)} km)` : ''}` : null,
  ].filter(Boolean).join(' · ');
  if (Math.abs(korr) >= 0.1) quellen.hoehenkorrektur = `Temperatur angeglichen (${zahl(korr, 1)}°, Station ${mosStation.hoehe} m, Ort ${Math.round(ort.hoehe)} m)`;

  // ---------- Jetzt ----------
  const jetztH = stunden.reduce((b, s) => Math.abs(s.zeit - jetzt) < Math.abs(b.zeit - jetzt) ? s : b, stunden[0]);
  const naechsteH = stunden.find(s => s.zeit >= jetzt) || jetztH;
  const m10 = q.messung10?.aktuell && (jetzt - q.messung10.aktuell.zeit) <= 60 * 60e3 ? q.messung10 : null;
  const poi = q.poi?.aktuell && (jetzt - q.poi.aktuell.zeit) <= 100 * 60e3 ? q.poi : null;
  const poiNahe = poi && poi.station?.km != null && poi.station.km <= 30;
  const mKorr = m10 ? hoehenKorrektur(m10.station.hoehe, ort.hoehe) : 0;
  const jq = {};
  const nimm = (feld, ...kandidaten) => { for (const [v, n] of kandidaten) if (v != null && Number.isFinite(v)) { jq[feld] = n; return v; } return null; };
  const mTxt = m10 ? `DWD-Messung, Station ${titel(m10.station.name)} (${Math.round(m10.station.km)} km)` : null;
  const pTxt = poi ? `DWD-Messung (stündlich), Station ${titel(poi.station.name)} (${Math.round(poi.station.km)} km)` : null;
  const modTxt = 'Modell';
  const jTemp = nimm('temp', [m10?.aktuell.temp != null ? m10.aktuell.temp + mKorr : null, mTxt], [poiNahe ? poi.aktuell.temp : null, pTxt], [naechsteH.temp, modTxt + ' (' + (naechsteH.quelle.temp || '') + ')']);
  const jTd = nimm('taupunkt', [m10?.aktuell.taupunkt != null ? m10.aktuell.taupunkt + mKorr : null, mTxt], [poiNahe ? poi.aktuell.taupunkt : null, pTxt], [naechsteH.taupunkt, modTxt]);
  const jWind = nimm('wind', [m10?.aktuell.windKmh, mTxt], [poiNahe ? poi.aktuell.windKmh : null, pTxt], [naechsteH.windKmh, modTxt]);
  const jBoe = nimm('boeen', [m10?.aktuell.boeenKmh, mTxt], [poiNahe ? poi.aktuell.boeenKmh : null, pTxt], [naechsteH.boeenKmh, modTxt]);
  const jRicht = nimm('richtung', [m10?.aktuell.windRichtung, mTxt], [poiNahe ? poi.aktuell.windRichtung : null, pTxt], [naechsteH.windRichtung, modTxt]);
  const jFeuchte = nimm('feuchte', [m10?.aktuell.feuchte, mTxt], [poiNahe ? poi.aktuell.feuchte : null, pTxt], [naechsteH.feuchte, modTxt]);
  const radarJetzt = q.radar?.reihe?.[0]?.mmh;
  const jRegen = nimm('niederschlag', [radarJetzt, 'DWD-Radar RV'], [m10?.aktuell.niederschlag1h, mTxt], [naechsteH.niederschlag, modTxt]);
  const jDruck = nimm('druck', [poiNahe ? poi.aktuell.druck : null, pTxt], [naechsteH.druck, modTxt]);
  const vor3 = stunden.find(s => Math.abs(s.zeit - (naechsteH.zeit - 3 * STD)) < 1000);
  const tendenz = poiNahe && poi.aktuell.druckTendenz3h != null ? poi.aktuell.druckTendenz3h : (vor3?.druck != null && naechsteH.druck != null ? naechsteH.druck - vor3.druck : null);
  const jSicht = nimm('sicht', [poiNahe ? poi.aktuell.sicht : null, pTxt], [naechsteH.sicht, modTxt + ' (MOSMIX)']);
  const jWolken = nimm('wolken', [poiNahe ? poi.aktuell.wolken : null, pTxt], [naechsteH.wolken, modTxt]);
  const basisGemessen = poiNahe && poi.aktuell.wolkenbasis != null;
  const jBasis = basisGemessen ? poi.aktuell.wolkenbasis : wolkenbasisSchaetzung(jTemp, jTd);
  jq.wolkenbasis = basisGemessen ? pTxt : 'geschätzt aus Temperatur − Taupunkt';
  const tagJetzt = sonnenPosition(jetzt, ort.lat, ort.lon).hoehe > -0.833;
  let jZustand = { ...naechsteH.zustand };
  if (naechsteH.tag !== tagJetzt) jZustand = zustand({ wmo: naechsteH.wmo, ww: naechsteH.wmo == null ? naechsteH.ww : null, wolken: naechsteH.wolken, niederschlag: naechsteH.niederschlag ?? 0, tag: tagJetzt, temp: naechsteH.temp });
  const poiText = poiNahe ? poiWetterText(poi.aktuell.wetter) : null;
  if (poiText) {
    const code = poi.aktuell.wetter;
    const art = code <= 1 ? 'klar' : code === 2 ? 'heiter' : code === 3 ? 'wolkig' : code === 4 ? 'bedeckt' : code <= 6 ? 'nebel' : code <= 9 ? 'regen' : code <= 11 ? 'gefrierend' : code <= 13 ? 'schneeregen' : code <= 16 ? 'schnee' : code === 17 ? 'schauer' : code <= 19 ? 'schauer' : code <= 21 ? 'schneeregen' : code <= 23 ? 'schnee' : code <= 25 ? 'schauer' : code <= 30 ? 'gewitter' : 'bedeckt';
    const tmp = zustand({ wolken: art === 'klar' ? 5 : art === 'heiter' ? 25 : art === 'wolkig' ? 70 : 100, tag: tagJetzt });
    jZustand = { art, text: (code <= 4 && tagJetzt && code <= 2) ? tmp.text : poiText, symbol: ['klar', 'heiter', 'wolkig', 'bedeckt'].includes(art) ? tmp.symbol : (art === 'schauer' ? (tagJetzt ? 'schauer-tag' : 'schauer-nacht') : art) };
    jq.zustand = pTxt;
  } else jq.zustand = `${modTxt} (${naechsteH.quelle.zustand})`;
  if (radarJetzt != null && radarJetzt >= 0.1 && !['regen', 'starkregen', 'schauer', 'niesel', 'schnee', 'schneeregen', 'gewitter', 'gefrierend'].includes(jZustand.art)) {
    jZustand = zustand({ wmo: radarJetzt >= 4 ? 65 : radarJetzt >= 0.5 ? 63 : 51, wolken: 100, tag: tagJetzt });
    jq.zustand = 'DWD-Radar RV';
  }
  const messZeit = m10?.aktuell.zeit || (poiNahe ? poi.aktuell.zeit : null);
  const messStation = m10 ? m10.station : (poiNahe ? poi.station : null);
  const jetztObj = {
    zeit: jetzt, temp: jTemp, taupunkt: jTd, feuchte: jFeuchte, windKmh: jWind, boeenKmh: jBoe, windRichtung: jRicht,
    gefuehlt: gefuehlt(jTemp, jWind, jFeuchte), niederschlag: jRegen, druck: jDruck, druckTendenz: tendenz,
    sicht: jSicht, wolken: jWolken, wolkenbasis: jBasis, basisGeschaetzt: !basisGemessen,
    cape: naechsteH.cape, zustand: jZustand, tag: tagJetzt,
    gemessen: messZeit ? { zeit: messZeit, station: titel(messStation.name), km: messStation.km } : null,
    korrektur: m10 && Math.abs(mKorr) >= 0.1 ? mKorr : (!m10 && Math.abs(korr) >= 0.1 ? korr : 0),
    quelle: jq,
  };
  quellen.jetzt = messZeit ? (m10 ? mTxt : pTxt) : 'Modellwerte (keine aktuelle Messung)';

  // ---------- Tage ----------
  const tage = tageBilden(stunden, ort, tz, jetzt);
  // ---------- Ensemble / 16 Tage ----------
  const ens = q.ensemble || null;
  const lang = langfrist(tage, ens, tz, jetzt);
  quellen.tage = 'DWD MOSMIX_L/ICON (Tag 1–7)' + (ens ? ' · Ensemble ECMWF ENS + NCEP GEFS (ab Tag 8, nicht DWD)' : '');
  if (ens) quellen.ensemble = `Open-Meteo Ensemble: ECMWF ENS + NCEP GEFS, ${ens.laeufe} Läufe (kein DWD-Produkt)`;
  if (q.radar) quellen.radar = 'DWD Radarkomposit RV (Analyse + Vorhersage bis +2 h)';
  if (q.warnungen) quellen.warnungen = 'DWD amtliche Warnungen (GeoServer, Gemeindeebene)';

  // ---------- Kurzfassung ----------
  const gleich = nowcast(stunden, q.radar, jetzt, tz, jetztObj);

  return {
    ort, erstellt: jetzt, tz, jetzt: jetztObj, stunden, tage, lang, gleich, quellen,
    warnungen: q.warnungen || [], radar: q.radar || null, uv: q.uv || null, pollen: q.pollen || null, kp: q.kp || null,
    station: { mosmix: mosStation, messung: messStation }, korrektur: korr,
  };
}

function titel(s) {
  if (!s) return '';
  // MOSMIX-Namen sind in Versalien ohne Umlaute ("WARNEMUENDE"). Umschrift nur zwischen Konsonanten zurückwandeln
  // (vermeidet "Neuenhaus" -> "Neünhaus", "Itzehoe" -> "Itzehö", "Quedlinburg").
  const K = 'bcdfghjklmnprstvwxz';
  return String(s).toLowerCase()
    .replace(new RegExp(`([${K}])(ue|oe|ae)(?=[${K}])`, 'g'), (a, b, v) => b + ({ ue: 'ü', oe: 'ö', ae: 'ä' })[v])
    .replace(/(^|[\s\-/(])([a-zäöü])/g, (a, b, c) => b + c.toUpperCase());
}
export { titel };

function tageBilden(stunden, ort, tz, jetzt) {
  const proTag = new Map();
  for (const s of stunden) {
    const lokal = new Date(s.zeit.getTime() - 1); // Wert gilt für die vergangene Stunde
    const k = tagSchluessel(lokal, tz);
    if (!proTag.has(k)) proTag.set(k, []);
    proTag.get(k).push(s);
  }
  const heute = tagSchluessel(jetzt, tz);
  const tage = [];
  for (const [k, liste] of [...proTag.entries()].sort((a, b) => a[0] - b[0])) {
    if (k < heute) continue;
    if (liste.length < 18 && k !== heute) continue; // unvollständiger Randtag
    const beginn = tagesbeginn(new Date(liste[Math.floor(liste.length / 2)].zeit), tz);
    const temps = liste.map(s => s.temp).filter(v => v != null);
    const rr = liste.reduce((a, s) => a + (s.niederschlag || 0), 0);
    const regenWk = Math.max(0, ...liste.map(s => s.regenWk ?? 0));
    const tagsueber = liste.filter(s => s.tag);
    const sz = sonnenZeiten(new Date(beginn.getTime() + 12 * STD), ort.lat, ort.lon, ort.hoehe);
    const abschnitt = (von, bis) => {
      const a = liste.filter(s => { const h = teile(new Date(s.zeit.getTime() - 1), tz).h; return h >= von && h < bis; });
      if (!a.length) return null;
      const t = a.map(s => s.temp).filter(v => v != null);
      const r = a.reduce((x, s) => x + (s.niederschlag || 0), 0);
      const mitte = a[Math.floor(a.length / 2)];
      const regenStunden = a.filter(s => (s.niederschlag || 0) >= 0.1);
      const rep = regenStunden.length >= 2 ? regenStunden.reduce((x, y) => (y.niederschlag > x.niederschlag ? y : x)) : mitte;
      const z = regenStunden.length >= 2 ? rep.zustand : zustand({ wolken: a.reduce((x, s) => x + (s.wolken ?? 50), 0) / a.length, tag: mitte.tag, wmo: a.some(s => (s.wmo === 45 || s.ww === 45)) && a.filter(s => s.wmo === 45 || s.ww === 45).length >= a.length / 2 ? 45 : null });
      return { min: Math.min(...t), max: Math.max(...t), regen: r, zustand: z, vorbei: a[a.length - 1].zeit <= jetzt };
    };
    const reprStd = tagsueber.length ? tagsueber : liste;
    const regenTag = reprStd.filter(s => (s.niederschlag || 0) >= 0.1);
    const tz2 = regenTag.length >= 2 ? regenTag.reduce((x, y) => ((y.niederschlag || 0) > (x.niederschlag || 0) ? y : x)).zustand
      : zustand({ wolken: reprStd.reduce((x, s) => x + (s.wolken ?? 50), 0) / reprStd.length, tag: true, wmo: reprStd.filter(s => s.wmo === 45 || s.ww === 45).length > reprStd.length / 2 ? 45 : null });
    const dreiStd = [];
    for (let h = 0; h < 24; h += 3) {
      const ziel = new Date(beginn.getTime() + h * STD);
      const s = liste.find(x => Math.abs(x.zeit - ziel) < 1000) || liste.find(x => Math.abs(x.zeit - ziel) <= 1.5 * STD);
      if (s) {
        const block = liste.filter(x => x.zeit > ziel && x.zeit <= new Date(ziel.getTime() + 3 * STD));
        dreiStd.push({ zeit: ziel, temp: s.temp, zustand: s.zustand, regen: block.reduce((a, x) => a + (x.niederschlag || 0), 0) });
      }
    }
    tage.push({
      schluessel: k, datum: beginn, min: Math.min(...temps), max: Math.max(...temps), regenSumme: rr, regenWk, zustand: tz2,
      windMax: Math.max(0, ...liste.map(s => s.windKmh ?? 0)), boeMax: Math.max(0, ...liste.map(s => s.boeenKmh ?? 0)),
      sonnenaufgang: sz.aufgang, sonnenuntergang: sz.untergang, sonne: sz,
      abschnitte: { nacht: abschnitt(0, 6), morgen: abschnitt(6, 12), mittag: abschnitt(12, 18), abend: abschnitt(18, 24) },
      dreiStd, quelle: liste.some(s => s.quelle.temp === 'MOSMIX') ? 'MOSMIX' : 'ICON',
    });
  }
  return tage;
}

function langfrist(tage, ens, tz, jetzt) {
  const out = [];
  const heute = tagSchluessel(jetzt, tz);
  const ensMap = new Map();
  if (ens) for (const t of ens.tage) ensMap.set(Number(t.datum.replace(/-/g, '')), t);
  const alle = new Set([...tage.map(t => t.schluessel), ...ensMap.keys()].filter(k => k >= heute));
  const sortiert = [...alle].sort((a, b) => a - b).slice(0, 16);
  sortiert.forEach((k, i) => {
    const d = tage.find(t => t.schluessel === k);
    const e = ensMap.get(k);
    const nr = i + 1;
    out.push({ schluessel: k, nr, dwd: nr <= 7 && d ? d : null, ens: e || null, datum: d?.datum || datumAusSchluessel(k, tz) });
  });
  return out;
}
function datumAusSchluessel(k, tz) {
  const j = Math.floor(k / 10000), m = Math.floor(k / 100) % 100, t = k % 100;
  return tagesbeginn(new Date(Date.UTC(j, m - 1, t, 12)), tz);
}

// ---------- "GLEICH"-Kurzfassung ----------
const NASS = 0.1;
export function nowcast(stunden, radar, jetzt, tz, jetztObj) {
  const zuk = stunden.filter(s => s.zeit > jetzt);
  const wortFuer = (mmh, art) => {
    if (art === 'Schnee') return 'Schneefall';
    if (art === 'Schneeregen') return 'Schneeregen';
    if (art === 'Gefrierender Regen') return 'Gefrierender Regen';
    return mmh < 0.5 ? 'Niesel' : mmh >= 4 ? 'Starker Regen' : 'Regen';
  };
  const art = (zuk[0] || stunden[stunden.length - 1]).art;
  const uhr = d => { const p = teile(d, tz); return p.mi === 0 ? `${p.h} Uhr` : `${uhrzeit(d, tz)} Uhr`; };
  const rund5 = d => new Date(Math.round(d.getTime() / 300e3) * 300e3);
  let satz1;
  const r = radar?.reihe?.filter(x => x.mmh != null) || [];
  const nassJetzt = r.length ? r[0].mmh >= NASS : (jetztObj?.niederschlag ?? 0) >= NASS;
  if (r.length && nassJetzt) {
    let ende = null;
    for (let i = 1; i < r.length - 2; i++) if (r[i].mmh < NASS && r[i + 1].mmh < NASS && r[i + 2].mmh < NASS) { ende = r[i].zeit; break; }
    const maxR = Math.max(...r.slice(0, 6).map(x => x.mmh));
    if (ende) satz1 = `${wortFuer(maxR, art)} bis etwa ${uhr(rund5(ende))}`;
    else {
      const t = zuk.find(s => s.zeit > r[r.length - 1].zeit && (s.niederschlag ?? 0) < NASS);
      satz1 = t ? `${wortFuer(maxR, art)} bis etwa ${uhr(t.zeit)}` : `${wortFuer(maxR, art)} hält an`;
    }
  } else if (r.length) {
    const bi = r.findIndex(x => x.mmh >= NASS);
    if (bi >= 0) { const staerke = Math.max(...r.slice(bi, bi + 6).map(x => x.mmh)); satz1 = `${wortFuer(staerke, art)} ab ca. ${uhr(rund5(r[bi].zeit))}`; }
  }
  if (!satz1) {
    const horizont = 12;
    const erste = zuk.slice(0, horizont).find(s => (s.niederschlag ?? 0) >= NASS && (s.regenWk ?? 100) >= 30);
    if (nassJetzt && !r.length) {
      const t = zuk.find(s => (s.niederschlag ?? 0) < NASS);
      satz1 = t ? `${wortFuer(jetztObj.niederschlag, art)} bis etwa ${uhr(t.zeit)}` : `${wortFuer(jetztObj.niederschlag, art)} hält an`;
    } else if (erste) {
      const beginnZeit = new Date(erste.zeit.getTime() - STD); // Stundensumme -> Beginn innerhalb der Stunde
      satz1 = `Trocken bis etwa ${uhr(beginnZeit < jetzt ? new Date(Math.ceil(jetzt.getTime() / STD) * STD) : beginnZeit)}, dann ${wortFuer(erste.niederschlag, erste.art)}`;
    } else {
      const bis = zuk[Math.min(zuk.length, horizont) - 1]?.zeit || new Date(jetzt.getTime() + horizont * STD);
      satz1 = `Trocken bis mindestens ${uhr(bis)}`;
    }
  }
  // Satz 2: nächster Extremwert (12 h)
  const fenster = zuk.slice(0, 12).filter(s => s.temp != null);
  let satz2 = '';
  if (fenster.length && jetztObj?.temp != null) {
    const max = fenster.reduce((a, b) => b.temp > a.temp ? b : a), min = fenster.reduce((a, b) => b.temp < a.temp ? b : a);
    const steigt = max.temp - jetztObj.temp >= 1 && (max.zeit - jetzt) > 0.5 * STD;
    const sinkt = jetztObj.temp - min.temp >= 1 && (min.zeit - jetzt) > 0.5 * STD;
    const g = v => (Math.round(v) < 0 ? '−' + Math.abs(Math.round(v)) : Math.round(v)) + '°';
    if (steigt && (!sinkt || max.zeit < min.zeit)) satz2 = `Höchstwert ${g(max.temp)} gegen ${uhr(max.zeit)}`;
    else if (sinkt) satz2 = `Tiefstwert ${g(min.temp)} gegen ${uhr(min.zeit)}`;
    else satz2 = `Temperatur bleibt bei etwa ${g(jetztObj.temp)}`;
  }
  return { satz1, satz2, text: satz2 ? `${satz1} – ${satz2}` : satz1, radarGenutzt: r.length > 0 };
}
