// Lädt alle Quellen für einen Ort (mit Cache-Rhythmus), wertet sie aus und mischt sie zum Wettermodell.
// Fehler einzelner Quellen brechen nichts ab: sie landen als verständlicher Text im Status.
import { URLS, MAXAGE } from './config.js';
import { holen } from './net.js';
import { parseStationsKatalog, naechsteStationen, kmzZuKml, parseMosmixKml, istSynop } from './mosmix.js';
import { parsePoiCsv, aktuelleMessung } from './messung.js';
import { ZEHN_URLS, parseZehnStationen, parseZehnZip, zehnAktuell } from './zehnmin.js';
import { parseIcon, parseEnsemble } from './modelle.js';
import { parseWarnungen } from './warnungen.js';
import { uvFuer, pollenFuer } from './gesundheit.js';
import { parseKp } from './indizes.js';
import { imDwdGebiet, inDeutschland, zielpunkt } from './geo.js';
import { mischen } from './mix.js';
import { setzeH5, rvZeitreihe } from './radar.js';
import { sonnenZeiten } from './astro.js';

let katalogCache = null, zehnCache = null, h5geladen = null;

async function h5Laden() {
  if (!h5geladen) {
    h5geladen = (async () => {
      const m = await import('../../vendor/h5wasm/hdf5_hl.js');
      const mod = m.default || m;
      await mod.ready;
      setzeH5(mod);
      return mod;
    })();
  }
  return h5geladen;
}

function fehlerText(e) {
  const s = String(e?.message || e);
  if (/404/.test(s)) return 'Datei auf dem Server nicht gefunden';
  if (/Brücke/.test(s)) return 'App-Brücke nicht erreichbar';
  if (/Netz|network|fetch|getaddrinfo|Zeitüberschreitung|timeout/i.test(s)) return 'Keine Internetverbindung (letzte Daten werden gezeigt)';
  return s.length > 140 ? s.slice(0, 140) + '…' : s;
}

export async function ladeAlles(ort, einst = {}, opt = {}) {
  const jetzt = opt.jetzt || new Date();
  const status = {};
  const merke = (name, r, extra = {}) => { status[name] = { ok: true, stand: r?.stand || jetzt, veraltet: !!r?.veraltet, hinweis: r?.hinweis || null, ...extra }; };
  const fehler = (name, e) => { status[name] = { ok: false, fehler: fehlerText(e) }; };
  const erzwingen = !!opt.erzwingen;
  const de = inDeutschland(ort.lat, ort.lon), dwdGebiet = imDwdGebiet(ort.lat, ort.lon);

  // Stationskataloge
  if (!katalogCache) {
    try { const r = await holen(URLS.stationsKatalog, { maxAge: MAXAGE.katalog }); katalogCache = parseStationsKatalog(r.daten); merke('katalog', r); }
    catch (e) { fehler('katalog', e); }
  }
  if (!zehnCache && de) {
    try { const r = await holen(ZEHN_URLS.stationen, { maxAge: MAXAGE.katalog, art: 'bytes' }); zehnCache = parseZehnStationen(new TextDecoder('latin1').decode(r.daten), jetzt); } // Datei ist ISO-8859-1
    catch (e) { fehler('zehnKatalog', e); }
  }

  const aufgaben = {};
  // MOSMIX_L: nächste Station mit Daten (bis zu 3 Versuche)
  aufgaben.mosmix = (async () => {
    if (!katalogCache) throw new Error('Stationskatalog fehlt');
    const kand = naechsteStationen(katalogCache, ort.lat, ort.lon, 4).filter(s => s.km < 120);
    if (!kand.length) throw new Error('Keine MOSMIX-Station im Umkreis von 120 km');
    let letzter;
    for (const s of kand) {
      try {
        const r = await holen(URLS.mosmixL(s.id), { maxAge: MAXAGE.mosmixL, art: 'bytes', erzwingen });
        const daten = parseMosmixKml(await kmzZuKml(r.daten));
        merke('mosmix', r, { station: s.name, km: s.km, ausgabe: daten.ausgabe });
        return { daten, station: s };
      } catch (e) { letzter = e; }
    }
    throw letzter;
  })();
  // Optional MOSMIX_S (36 MB/h) – nur wenn eingeschaltet
  if (einst.mosmixS) aufgaben.mosmixS = (async () => {
    const s = naechsteStationen(katalogCache || [], ort.lat, ort.lon, 1)[0];
    const r = await holen(URLS.mosmixS, { maxAge: MAXAGE.mosmixS, art: 'bytes' });
    const daten = parseMosmixKml(await kmzZuKml(r.daten), s.id);
    merke('mosmixS', r, { station: s.name });
    return { daten, station: s };
  })();
  // Stündliche Messung (POI) der nächsten Synop-Station
  aufgaben.poi = (async () => {
    if (!katalogCache) throw new Error('Stationskatalog fehlt');
    const s = naechsteStationen(katalogCache, ort.lat, ort.lon, 1, istSynop)[0];
    if (!s || s.km > 60) throw new Error('Keine Messstation im Umkreis von 60 km');
    const r = await holen(URLS.poi(s.id), { maxAge: MAXAGE.poi, erzwingen });
    const a = aktuelleMessung(parsePoiCsv(r.daten));
    merke('poi', r, { station: s.name, km: s.km });
    return { aktuell: a, station: s };
  })();
  // 10-Minuten-Messung
  if (de) aufgaben.messung10 = (async () => {
    if (!zehnCache) throw new Error('10-min-Stationsliste fehlt');
    const s = naechsteStationen(zehnCache, ort.lat, ort.lon, 1)[0];
    if (!s || s.km > 30) throw new Error('Keine 10-Minuten-Station im Umkreis von 30 km');
    const teile = {};
    for (const [k, f] of Object.entries({ tu: ZEHN_URLS.tu, ff: ZEHN_URLS.ff, fx: ZEHN_URLS.fx, rr: ZEHN_URLS.rr })) {
      try { const r = await holen(f(s.id), { maxAge: MAXAGE.poi, art: 'bytes', erzwingen }); teile[k] = await parseZehnZip(r.daten); if (k === 'tu') merke('messung10', r, { station: s.name, km: s.km }); }
      catch (e) { if (k === 'tu') throw e; }
    }
    return { aktuell: zehnAktuell(teile), station: s };
  })();
  aufgaben.icon = (async () => { const r = await holen(URLS.icon(ort.lat, ort.lon, ort.tz), { maxAge: MAXAGE.icon, art: 'json', erzwingen }); const d = parseIcon(r.daten); merke('icon', r); return d; })();
  aufgaben.ensemble = (async () => { const r = await holen(URLS.ensemble(ort.lat, ort.lon, ort.tz), { maxAge: MAXAGE.ensemble, art: 'json' }); const d = parseEnsemble(r.daten); merke('ensemble', r, { laeufe: d.laeufe }); return d; })();
  if (de) aufgaben.warnungen = (async () => { const r = await holen(URLS.warnWfs(ort.lat, ort.lon), { maxAge: MAXAGE.warn, art: 'json', erzwingen }); const d = parseWarnungen(r.daten, jetzt); merke('warnungen', r, { anzahl: d.length }); return d; })();
  if (dwdGebiet && einst.radarNowcast !== false) aufgaben.radar = (async () => {
    await h5Laden();
    const r = await holen(URLS.radarRV, { maxAge: MAXAGE.radar, art: 'bytes', erzwingen });
    const d = await rvZeitreihe(r.daten, ort.lat, ort.lon);
    merke('radar', r, { basis: d.basis });
    return d.abgedeckt ? d : null;
  })();
  if (de) {
    aufgaben.uv = (async () => { const r = await holen(URLS.uvi, { maxAge: MAXAGE.health, art: 'json' }); merke('uv', r); return uvFuer(r.daten, ort.lat, ort.lon); })();
    aufgaben.pollen = (async () => { const r = await holen(URLS.pollen, { maxAge: MAXAGE.health, art: 'json' }); merke('pollen', r); return pollenFuer(r.daten, ort.lat, ort.lon); })();
  }
  if (einst.kpIndex) aufgaben.kp = (async () => { const r = await holen(URLS.kp, { maxAge: MAXAGE.kp, art: 'json' }); merke('kp', r); return parseKp(r.daten, jetzt); })();

  const erg = {};
  await Promise.all(Object.entries(aufgaben).map(async ([k, p]) => { try { erg[k] = await p; } catch (e) { fehler(k, e); erg[k] = null; } }));
  if (!erg.mosmix && !erg.icon) {
    const e = new Error('Weder MOSMIX noch ICON verfügbar – keine Vorhersage möglich. ' + (status.icon?.fehler || status.mosmix?.fehler || ''));
    e.status = status; throw e;
  }
  const modell = mischen({ ort, jetzt, mosmix: erg.mosmixS || erg.mosmix, icon: erg.icon, messung10: erg.messung10, poi: erg.poi, radar: erg.radar,
    warnungen: erg.warnungen, ensemble: erg.ensemble, uv: erg.uv, pollen: erg.pollen, kp: erg.kp });
  modell.status = status;
  modell.hinweise = {
    radar: dwdGebiet ? null : 'Kein DWD-Radar für diesen Ort',
    warnungen: de ? null : 'Amtliche DWD-Warnungen gibt es nur für Deutschland',
  };
  return modell;
}

// Wolken entlang der Blickrichtung zur Sonne (50–300 km) für Himmelsröte/Goldene Wolken (PC-Version)
export async function ladeHorizontLinie(ort, jetzt = new Date()) {
  const sz = sonnenZeiten(new Date(jetzt.getTime() + 12 * 3600e3), ort.lat, ort.lon);
  const { sonnenPosition } = await import('./astro.js');
  const ergebnis = {};
  for (const [name, t] of [['morgen', sz.aufgang], ['abend', sz.untergang]]) {
    if (!t) continue;
    const az = sonnenPosition(t, ort.lat, ort.lon).azimut;
    const pts = [50, 100, 150, 200, 300].map(d => zielpunkt(ort.lat, ort.lon, az, d));
    ergebnis[name] = { azimut: az, punkte: pts, zeit: t };
  }
  const alle = [...(ergebnis.morgen?.punkte || []), ...(ergebnis.abend?.punkte || [])];
  if (!alle.length) return null;
  const r = await holen(URLS.iconLinie(alle), { maxAge: MAXAGE.linie, art: 'json' });
  const arr = Array.isArray(r.daten) ? r.daten : [r.daten];
  let i = 0;
  for (const name of ['morgen', 'abend']) {
    if (!ergebnis[name]) continue;
    ergebnis[name].reihen = ergebnis[name].punkte.map(() => arr[i++]);
  }
  return ergebnis;
}
