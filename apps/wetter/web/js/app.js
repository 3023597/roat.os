// ROBERTS WETTER – Hauptprogramm der Oberfläche
import { APP, URLS, MAXAGE, KARTEN_STAEDTE } from './core/config.js';
import { ladeAlles } from './core/laden.js';
import { holen } from './core/net.js';
import { laden as ladeSpeicher, speichern, nativ } from './core/speicher.js';
import { SIDEBAR_MAX_ORTE, eintragAusModell, eintragAusIcon } from './core/sidebar.js';
import { grad, zahl, uhrzeit, mm, mmh, km, prozent, windText, wind as windFmt, himmelsrichtung, meter, hpa, alterText } from './core/format.js';
import { druckTendenzText, capeStufe } from './core/wetter.js';
import { sonnenPosition, mondBeleuchtung, mondPosition } from './core/astro.js';
import { imDwdGebiet } from './core/geo.js';
import { hoechsteStufe } from './core/warnungen.js';
import { symbolDefs, wetterSymbol, sym, erdLogo } from './ui/symbole.js';
import { Himmel } from './ui/hintergrund.js';
import { Karte, radarLegende } from './ui/karte.js';
import { temperaturLegende, feuchteLegende, windLegende, warnLegende, niederschlag24Legende } from './ui/feldkarte.js';
import { zeige48, zeige3, zeige7, zeige16, zeigeRadar, fusszeileSetzen } from './ui/ansichten.js';
import { oeffneWetterseiten, oeffneSeite, oeffneWarnungen, schliesseOverlay, badgeWerte } from './ui/seiten.js';
import { oeffneOrte, schliesseOrte, ortId, windowsStandort } from './ui/orte.js';
import { oeffneEinstellungen, STANDARD_EINST } from './ui/einstellungen.js';

const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const S = { einst: null, orte: null, modell: null, ansicht: '48', ladend: false, radarBox: null, offen7: new Set(), letzterVersuch: 0, gemeldet: {} };
let himmel, karte;

// ---------------- Start ----------------
async function start() {
  symbolDefs();
  document.title = APP.name;
  $('#logo').innerHTML = '<img class="erd-logo" src="bilder/erde.png" alt="">'; $('#lade-logo').innerHTML = '<img class="erd-logo" src="bilder/erde.png" alt="" style="width:5rem;height:5rem">';
  $('#name1').textContent = APP.nameTeil1; $('#name2').textContent = APP.nameTeil2; $('#version').textContent = 'VERSION ' + APP.version;
  $('#lade-name').innerHTML = `<span class="t1">${APP.nameTeil1}</span> <span class="t2">${APP.nameTeil2}</span>`;
  $('#k-warn').innerHTML = sym('glocke'); $('#k-seiten').innerHTML = sym('raster'); $('#k-neu').innerHTML = sym('aktualisieren'); $('#k-einst').innerHTML = sym('zahnrad');
  $('#z-plus').innerHTML = sym('plus'); $('#z-minus').innerHTML = sym('minus'); $('#z-ort').innerHTML = sym('ortung');
  $('#k-optionen').innerHTML = `${sym('ebenen')} Kartenoptionen`;
  $('#unten-titel').innerHTML = `${sym('aktualisieren', 'sym')}<span id="unten-name">Stundenprognose</span>`;

  // Testmodus im normalen Browser: ?szenario=regen usw. (Dev-Server liefert Beispieldaten)
  const p = new URLSearchParams(location.search);
  if (p.get('szenario')) await fetch('/szenario?name=' + encodeURIComponent(p.get('szenario'))).catch(() => {});

  S.einst = await ladeSpeicher('einstellungen', STANDARD_EINST);
  S.einst.drohne = { ...STANDARD_EINST.drohne, ...S.einst.drohne };
  if (!S.einst.satKarteEingefuehrt) { // einmaliger Umstieg auf die Satellitenkarte: die DWD-Wolkenebene darüber wäre doppelt
    S.einst.kartenBasis = 'satellit'; S.einst.ebenen = { ...(S.einst.ebenen || {}), satellit: false }; S.einst.satKarteEingefuehrt = true; await speichern('einstellungen', S.einst);
  }
  S.orte = await ladeSpeicher('orte', { liste: [], aktivId: null, standort: null });
  S.gemeldet = await ladeSpeicher('gemeldet', {});
  if (!S.orte.liste.length && !S.orte.standort) { const r = { ...APP.startOrt }; r.id = ortId(r); S.orte.liste.push(r); S.orte.aktivId = r.id; await speichern('orte', S.orte); }
  S.ansicht = p.get('ansicht') || S.einst.ansicht || '48';
  if (p.get('ort')) { // nur Testmodus: ?ort=Name,lat,lon,Zeitzone
    const [name, lat, lon, tz] = p.get('ort').split(','); const o = { name, region: '', land: '', lat: +lat, lon: +lon, tz: tz || 'UTC', hoehe: 8 }; o.id = ortId(o);
    S.orte.liste.push(o); S.orte.aktivId = o.id;
  }
  akzentSetzen(S.einst.akzent);
  document.body.classList.toggle('ohne-animation', !S.einst.animationen);

  himmel = new Himmel($('#himmel'), { skala: window.innerWidth > 2600 ? 0.4 : 0.5 });
  himmel.setzeAnimation(S.einst.animationen && !p.has('standbild'));
  karte = new Karte($('#karte'));
  if (S.einst.ebenen) { const { satellit, ...rest } = S.einst.ebenen; Object.assign(karte.ebenen, rest); }
  karte.wolken = S.einst.wolken || 'tag';
  window.rwKarte = karte; // Diagnose (Entwicklerwerkzeuge)
  karte.onBasis = basisHinweis;
  karte.onEbenen = () => { legendeZeichnen(); optionenAktualisieren(); basisHinweis(); };
  karte.bereit.then(() => karte.setzeBasis(p.has('offline') ? 'offline' : (p.get('karte') || S.einst.kartenBasis || 'satellit')));
  new ResizeObserver(() => karte.groesse()).observe($('#karte-box'));
  new ResizeObserver(() => linksEinpassen()).observe($('#links'));

  verdrahten();
  reiterZeichnen();
  if (S.einst.standortModus === 'windows') await standortAktualisieren(true);
  await aktualisieren({ erst: true });
  setInterval(pruefeAktualisierung, 60e3);
  setInterval(() => karte.pruefen().catch(() => {}), 10 * 60e3);
  setInterval(statusZeichnen, 30e3);
  setInterval(() => sidebarExport().catch(() => {}), 4 * 60e3); // „mindestens alle 5 Minuten“ (Puffer für gedrosselte Zeitgeber im Infobereich)
  window.RW = { ereignis: nativesEreignis, zustand: S };
}

function akzentSetzen(farbe) {
  const hex = farbe.replace('#', ''), rgb = [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
  document.documentElement.style.setProperty('--akzent', farbe);
  document.documentElement.style.setProperty('--akzent-rgb', rgb.join(', '));
  document.documentElement.style.setProperty('--rand', `rgba(${rgb.join(',')},0.5)`);
  document.documentElement.style.setProperty('--rand-schwach', `rgba(${rgb.join(',')},0.22)`);
}

function aktiverOrt() {
  if (S.orte.aktivId && S.orte.standort && S.orte.standort.id === S.orte.aktivId) return S.orte.standort;
  return S.orte.liste.find(o => o.id === S.orte.aktivId) || S.orte.standort || S.orte.liste[0] || { ...APP.startOrt, id: ortId(APP.startOrt) };
}

// ---------------- Laden ----------------
async function aktualisieren({ erzwingen = false, erst = false } = {}) {
  if (S.ladend) return;
  S.ladend = true; S.letzterVersuch = Date.now();
  $('#k-neu').classList.add('dreht'); statusZeichnen();
  const ort = aktiverOrt();
  try {
    const m = await ladeAlles(ort, S.einst, { erzwingen });
    S.modell = m;
    allesZeichnen();
    staedteLaden(); trayAktualisieren(); warnungenMelden();
    sidebarExport().catch(() => {});
    if (karte.ebenen.radar && imDwdGebiet(ort.lat, ort.lon)) karte.ladeRadar(erzwingen).catch(() => {});
    const fehl = Object.entries(m.status).filter(([, v]) => !v.ok);
    if (fehl.length && !erst) meldung(`Nicht alle Quellen erreichbar: ${fehl.map(([k]) => k).join(', ')}. Es werden die letzten Daten gezeigt.`, false);
  } catch (e) {
    console.error(e);
    if (!S.modell) zeigeFehlerSchirm(e); else meldung('Aktualisierung fehlgeschlagen: ' + (e.message || e), true);
  } finally {
    S.ladend = false; $('#k-neu').classList.remove('dreht');
    const l = $('#lade'); if (l && S.modell) { l.style.opacity = 0; setTimeout(() => l.remove(), 500); }
    statusZeichnen();
  }
}
function pruefeAktualisierung() {
  if (!S.modell || S.ladend) return;
  if (Date.now() - S.modell.erstellt.getTime() >= (S.einst.intervallMin || 10) * 60e3) aktualisieren();
  else if (Date.now() - S.letzterVersuch > 5 * 60e3) { S.letzterVersuch = Date.now(); aktualisieren(); } // Radar/Warnungen (Proxy prüft maxAge)
}
function zeigeFehlerSchirm(e) {
  $('#lade-txt').innerHTML = `<span style="color:#FF8A8A">Keine Wetterdaten verfügbar.</span><br>${esc(e.message || e)}<br><br><button class="knopf" id="lade-neu">Erneut versuchen</button>`;
  $('#lade-neu').addEventListener('click', () => { $('#lade-txt').textContent = 'Lade DWD-Daten …'; aktualisieren({ erzwingen: true }); });
}

async function staedteLaden() {
  try {
    const pts = KARTEN_STAEDTE.map(([name, lat, lon]) => ({ name, lat, lon }));
    const r = await holen(URLS.iconMulti(pts), { maxAge: MAXAGE.karteStaedte, art: 'json' });
    const arr = Array.isArray(r.daten) ? r.daten : [r.daten];
    karte.setzeStaedte(arr.map((x, i) => ({ ...pts[i], temp: x.current?.temperature_2m, wmo: x.current?.weather_code, wolken: x.current?.cloud_cover, tag: x.current?.is_day === 1 })));
  } catch { /* Karte bleibt ohne Städte */ }
}

// ---------------- Export für ROAT's Sidebar ----------------
// Nach jedem erfolgreichen Abruf und spätestens alle 5 Minuten: %APPDATA%\RoatSidebar\weather\feed.json (schreibt der Windows-Teil).
// Aktiver Ort = Werte wie in der App (DWD-Messung/MOSMIX/ICON); übrige Favoriten = DWD ICON (ein gemeinsamer Abruf).
const sidebarLetzte = new Map(); // ortId -> letzter gültiger Eintrag (falls ein Abruf scheitert)
let sidebarLaeuft = false;
async function sidebarExport() {
  if (sidebarLaeuft || !S.orte) return;
  const favoriten = S.orte.liste.slice(0, SIDEBAR_MAX_ORTE);
  if (!favoriten.length) return;
  sidebarLaeuft = true;
  try {
    const aktiv = aktiverOrt();
    const andere = favoriten.filter(o => !(S.modell && o.id === aktiv.id));
    if (andere.length) {
      try {
        const r = await holen(URLS.sidebarMulti(andere), { maxAge: MAXAGE.sidebar, art: 'json' });
        const arr = Array.isArray(r.daten) ? r.daten : [r.daten];
        andere.forEach((o, i) => { const e = eintragAusIcon(o.name, arr[i]?.current, r.stand); if (e) sidebarLetzte.set(o.id, e); });
      } catch { /* letzte gültige Werte bleiben */ }
    }
    if (S.modell && favoriten.some(o => o.id === aktiv.id)) sidebarLetzte.set(aktiv.id, eintragAusModell(aktiv.name, S.modell));
    const feed = favoriten.map(o => sidebarLetzte.get(o.id)).filter(Boolean);
    if (feed.length) await nativ('sidebar-feed', feed); // Fehler beim Schreiben stören die App nicht
  } finally { sidebarLaeuft = false; }
}

// ---------------- Zeichnen ----------------
function allesZeichnen() {
  const m = S.modell; if (!m) return;
  jetztZeichnen(); kachelnZeichnen(); detailsZeichnen(); untenZeichnen(); statusZeichnen(); kartenZeichnen();
  $('#quellen-fuss').textContent = `Daten: Deutscher Wetterdienst (DWD), CC BY 4.0 · Stunden: ${m.quellen.stunden} · Jetzt: ${m.quellen.jetzt}${m.quellen.hoehenkorrektur ? ' · ' + m.quellen.hoehenkorrektur : ''} · Ensemble: ECMWF/GEFS (Open-Meteo)`;
  const wz = $('#k-warn'); const w = m.warnungen || [];
  wz.querySelector('.zaehler')?.remove();
  if (w.length) { const z = document.createElement('span'); z.className = 'zaehler'; z.textContent = w.length; z.style.background = w[0].farbe; z.style.color = w[0].stufe === 1 ? '#222' : '#fff'; wz.appendChild(z); }
  hintergrundSetzen();
  linksEinpassen();
}

// Linke Spalte ohne Scrollen: bei wenig Höhe schrittweise kompakter, damit die Wetterdetails immer ganz zu sehen sind
function linksEinpassen() {
  const l = $('#links'); if (!l) return;
  const stufen = ['kompakt-1', 'kompakt-2', 'kompakt-3', 'kompakt-4'];
  l.classList.remove(...stufen);
  for (const st of stufen) { if (l.scrollHeight <= l.clientHeight + 1) break; l.classList.add(st); }
}

function hintergrundSetzen() {
  const m = S.modell, sh = sonnenPosition(new Date(), m.ort.lat, m.ort.lon).hoehe, mb = mondBeleuchtung(new Date()), mp = mondPosition(new Date(), m.ort.lat, m.ort.lon);
  const lage = { sonnenhoehe: sh, wolken: m.jetzt.wolken ?? 50, art: m.jetzt.zustand.art, mondPhase: mb.phase, mondHoehe: mp.hoehe, wind: m.jetzt.windKmh };
  const name = fotoName(lage, sh);
  if (S.fotoName === name && S.foto) { himmel.setzeLage(lage, S.foto); return; }
  // Fotohintergrund: eigenes Bild (backgrounds-Ordner) hat Vorrang, sonst das eingebaute Foto, sonst gemalter Himmel
  ladeFoto(S.einst.eigeneBilder ? [`/bg/${name}.jpg`, `bilder/${name}.jpg`] : [`bilder/${name}.jpg`])
    .then(img => { S.foto = img; S.fotoName = name; himmel.setzeLage(lage, img); })
    .catch(() => { S.foto = null; S.fotoName = null; himmel.setzeLage(lage); });
}
function fotoName(lage, sh) {
  return lage.art === 'nebel' ? 'nebel' : ['regen', 'starkregen', 'schauer', 'niesel', 'gefrierend'].includes(lage.art) ? 'regen' : lage.art === 'schnee' || lage.art === 'schneeregen' ? 'schnee'
    : lage.art === 'gewitter' ? 'gewitter' : sh < -8 ? 'nacht' : sh < 6 ? 'daemmerung' : (lage.wolken > 70 ? 'bewoelkt' : 'klar');
}
function ladeFoto(quellen) {
  return quellen.reduce((p, src) => p.catch(() => new Promise((ok, fehl) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fehl; i.src = src; })), Promise.reject());
}

function q(attr) { return attr ? ` data-quelle="${esc(attr)}"` : ''; }

function jetztZeichnen() {
  const m = S.modell, j = m.jetzt, ort = m.ort;
  const gem = j.gemessen ? `GEMESSEN ${uhrzeit(j.gemessen.zeit, m.tz)} · ${esc(j.gemessen.station.toUpperCase())} (${Math.round(j.gemessen.km)} KM)` : 'MODELLWERTE · KEINE AKTUELLE MESSUNG';
  const korr = j.korrektur && Math.abs(j.korrektur) >= 0.1 ? ` · ANGEGLICHEN (${zahl(j.korrektur, 1)}°)` : '';
  const w = (m.warnungen || [])[0];
  const h = m.tage[0];
  $('#jetzt').innerHTML = `
    <div class="ort-zeile" id="ort-knopf" title="Ort wechseln (Strg+F)">${sym('nadel', 'nadel')}<span>${esc(ort.name)}</span>${sym('pfeilRunter', 'pfeil')}</div>
    <div class="ort-region">${esc([ort.region, ort.land].filter(Boolean).join(', '))}</div>
    <div class="jetzt-mitte"><div class="temp-gross"${q('Temperatur: ' + (j.quelle.temp || ''))}>${grad(j.temp).replace('°', '')}<span class="einh">°C</span></div>${wetterSymbol(j.zustand.symbol, 'wetter-symbol-gross')}</div>
    <div class="zustand-text"${q('Zustand: ' + (j.quelle.zustand || ''))}>${esc(j.zustand.text)}</div>
    <div class="gefuehlt">Gefühlt ${grad(j.gefuehlt)}C · H ${grad(h?.max)} T ${grad(h?.min)}</div>
    <div class="gemessen"${q(m.quellen.jetzt)}>${gem}${korr}</div>
    <div class="gleich"${q(m.gleich.radarGenutzt ? 'Kurzfrist aus DWD-Radar RV (0–2 h) und Stundenwerten' : 'Kurzfrist aus Stundenwerten (kein Radar)')}><b>GLEICH</b>${esc(m.gleich.text)}</div>
    ${w ? `<div class="warn-band" id="warn-band" style="background:${w.farbe}">${sym('warn')}<span>${esc(w.ereignis)} · ${esc(w.stufenName)}${m.warnungen.length > 1 ? ` · +${m.warnungen.length - 1} weitere` : ''}</span></div>` : ''}`;
  $('#ort-knopf').addEventListener('click', () => ortMenue());
  $('#warn-band')?.addEventListener('click', () => oeffneWarnungen(m));
}

function kachelnZeichnen() {
  const m = S.modell, j = m.jetzt, e = S.einst;
  const k = (id, ic, name, wert, einheit, zusatz, quelle) => `<div class="kachel glas" data-k="${id}"${q(quelle)}><div class="kopfz">${sym(ic)}${name}</div><div class="wert">${wert}<small>${einheit}</small></div><div class="zusatz">${zusatz || ''}</div></div>`;
  const wf = windFmt(j.windKmh, e.wind), bf = windFmt(j.boeenKmh, e.wind);
  $('#kacheln').innerHTML =
    k('niederschlag', 'regen', 'Regen', zahl(j.niederschlag ?? 0, 1), 'mm/h', `Heute ${mm(m.tage[0]?.regenSumme ?? 0)}`, 'Regen jetzt: ' + (j.quelle.niederschlag || ''))
    + k('wind', 'wind', 'Wind', wf.wert, wf.einheit, `aus ${himmelsrichtung(j.windRichtung)}`, 'Wind: ' + (j.quelle.wind || ''))
    + k('wind', 'boeen', 'Böen', bf.wert, bf.einheit, `max. heute ${windFmt(m.tage[0]?.boeMax, e.wind).wert}`, 'Böen: ' + (j.quelle.boeen || ''))
    + k('feuchte', 'feuchte', 'Feuchte', zahl(j.feuchte, 0), '%', `Taupunkt ${grad(j.taupunkt)}`, 'Feuchte: ' + (j.quelle.feuchte || ''));
  $('#kacheln').querySelectorAll('.kachel').forEach(x => x.addEventListener('click', () => oeffneSeite(x.dataset.k, S.modell, S.einst, seitenOpt())));
}

function detailsZeichnen() {
  const m = S.modell, j = m.jetzt, h = m.tage[0];
  const cape = capeStufe(j.cape);
  const d = (ic, bez, wert, quelle, seite) => `<div class="detail"${q(quelle)}${seite ? ` data-seite="${seite}" style="cursor:pointer"` : ''}>${sym(ic)}<div style="min-width:0"><div class="bez">${bez}</div><div class="wrt">${wert}</div></div></div>`;
  // genau 8 Werte im Raster (immer ganz sichtbar); UV und Pollen als kleine Marken in der Titelzeile
  const marken = (m.uv ? `<span class="marke-klein"${q(`DWD UV-Gefahrenindex, ${m.uv.ort}`)}>${sym('uv')}UV ${m.uv.heute}</span>` : '')
    + (m.pollen?.arten?.[0] ? `<span class="marke-klein"${q(`DWD Pollenflug: ${m.pollen.region} · ` + m.pollen.arten.slice(0, 4).map(a => a.name + ' ' + a.heute).join(', '))}>${sym('blatt')}${esc(m.pollen.arten[0].name)} ${esc(m.pollen.arten[0].heute ?? '')}</span>` : '');
  $('#details').innerHTML = `<div class="karten-titel">${sym('info', 'sym')}Wetterdetails<span class="marken">${marken}</span></div><div class="details-raster">
    ${d('auge', 'Sichtweite', km(j.sicht), 'Sicht: ' + (j.quelle.sicht || ''), 'nebel')}
    ${d('wolke', 'Bewölkung', prozent(j.wolken), 'Bewölkung: ' + (j.quelle.wolken || ''), 'wolken')}
    ${d('thermometer', 'Taupunkt', grad(j.taupunkt) + 'C', 'Taupunkt: ' + (j.quelle.taupunkt || ''))}
    ${d('druck', 'Luftdruck', `${hpa(j.druck)} <small>${druckTendenzText(j.druckTendenz)}</small>`, 'Luftdruck (auf Meereshöhe): ' + (j.quelle.druck || ''))}
    ${d('basis', 'Wolkenbasis', `${meter(j.wolkenbasis)}${j.basisGeschaetzt ? ' <small>geschätzt</small>' : ''}`, 'Wolkenbasis: ' + (j.quelle.wolkenbasis || ''), 'wolken')}
    ${d('blitz', 'Gewitter', `${cape.text} <small>${j.cape == null ? '' : zahl(j.cape, 0) + ' J/kg'}</small>`, 'CAPE aus DWD ICON')}
    ${d('sonnenaufgang', 'Sonnenaufgang', h?.sonnenaufgang ? uhrzeit(h.sonnenaufgang, m.tz) : '–', 'Lokal berechnet', 'himmelsroete')}
    ${d('sonnenuntergang', 'Sonnenuntergang', h?.sonnenuntergang ? uhrzeit(h.sonnenuntergang, m.tz) : '–', 'Lokal berechnet', 'himmelsroete')}
  </div>`;
  $('#details').querySelectorAll('[data-seite]').forEach(x => x.addEventListener('click', () => oeffneSeite(x.dataset.seite, S.modell, S.einst, seitenOpt())));
}

const ANSICHTEN = [['48', '48 STD'], ['3', '3 TAGE'], ['7', '7 TAGE'], ['16', '16 TAGE'], ['radar', 'RADAR']];
function reiterZeichnen() {
  $('#reiter').innerHTML = ANSICHTEN.map(([id, t]) => `<button data-a="${id}" class="${S.ansicht === id ? 'aktiv' : ''}">${t}</button>`).join('');
  $('#reiter').querySelectorAll('button').forEach(b => b.addEventListener('click', () => ansichtWechseln(b.dataset.a)));
}
function ansichtWechseln(id) {
  if (S.ansicht === id) return;
  S.ansicht = id; S.einst.ansicht = id; speichern('einstellungen', S.einst);
  reiterZeichnen(); untenZeichnen();
}
function untenZeichnen() {
  const m = S.modell, box = $('#unten-inhalt'), haupt = $('#haupt');
  S.radarBox?._stop?.(); S.radarBox = null;
  const gross = S.ansicht === '16', mittel = S.ansicht === '7' || S.ansicht === '3', klein = S.ansicht === 'radar';
  haupt.classList.toggle('unten-gross', gross); haupt.classList.toggle('unten-mittel', mittel); haupt.classList.toggle('unten-klein', klein);
  $('#unten-name').textContent = { '48': 'Stundenprognose', '3': 'Nächste 3 Tage', '7': '7 Tage · tippen für Verlauf', '16': 'Bis 16 Tage · Ensemble', radar: 'Niederschlagsradar' }[S.ansicht];
  if (S.ansicht !== 'radar' && karte.radarModus) { karte.setzeRadarModus(false); $('#karten-zeit').classList.add('versteckt'); }
  if (!m) return;
  fusszeileSetzen('');
  const zeichne = () => {
    if (S.ansicht === '48') zeige48(box, m, S.einst);
    else if (S.ansicht === '3') zeige3(box, m);
    else if (S.ansicht === '7') zeige7(box, m, S.offen7);
    else if (S.ansicht === '16') zeige16(box, m);
    else {
      const hinweis = imDwdGebiet(m.ort.lat, m.ort.lon) ? null : 'Kein DWD-Radar für diesen Ort';
      zeigeRadar(box, karte, m, hinweis); S.radarBox = box;
      if (hinweis) { $('#karten-hinweis').textContent = hinweis; $('#karten-hinweis').classList.remove('versteckt'); }
    }
  };
  // nach der Höhenanimation zeichnen, damit Diagramme die echte Größe kennen
  zeichne();
  clearTimeout(untenZeichnen._t); untenZeichnen._t = setTimeout(() => { if (S.ansicht !== 'radar' && S.ansicht !== '7') zeichne(); karte.groesse(); }, 480);
}

function kartenZeichnen() {
  const m = S.modell;
  karte.setzeOrt(m.ort);
  legendeZeichnen();
  const h = $('#karten-hinweis');
  if (!imDwdGebiet(m.ort.lat, m.ort.lon)) { h.textContent = 'Kein DWD-Radar für diesen Ort'; h.classList.remove('versteckt'); } else h.classList.add('versteckt');
}

function statusZeichnen() {
  const el = $('#status'), m = S.modell;
  const punkt = el.querySelector('.punkt'), txt = el.querySelector('.txt');
  punkt.className = 'punkt';
  if (S.ladend && !m) { punkt.classList.add('laedt'); txt.textContent = 'LADE …'; return; }
  if (!m) { punkt.classList.add('rot'); txt.textContent = 'KEINE DATEN'; return; }
  const staende = Object.values(m.status).filter(v => v.ok && v.stand).map(v => new Date(v.stand).getTime());
  const fehler = ['icon', 'mosmix'].some(k => m.status[k] && !m.status[k].ok);
  const neueste = staende.length ? Math.max(...staende) : m.erstellt.getTime();
  const alter = Date.now() - neueste;
  if (S.ladend) punkt.classList.add('laedt');
  if (fehler || alter > 3 * 3600e3) punkt.classList.add('rot'); else if (alter > 30 * 60e3) punkt.classList.add('gelb');
  txt.textContent = `STAND ${uhrzeit(new Date(neueste), m.tz)}`;
  el.dataset.quelle = `Letzter Abruf ${alterText(alter)}${fehler ? ' · Fehler bei einer Hauptquelle' : ''} · Details unter Einstellungen → Datenstand`;
}

// ---------------- Ort ----------------
function ortMenue(fokus = true) {
  oeffneOrte($('#ort-knopf') || $('#jetzt'), S.orte, {
    waehle: async (o) => {
      if (!o.id) o.id = ortId(o);
      if (o.hoehe == null) o.hoehe = 0;
      S.orte.aktivId = o.id;
      await speichern('orte', S.orte);
      S.modell = null; $('#jetzt').innerHTML = `<div class="klein" style="padding:2rem 0">Lade ${esc(o.name)} …</div>`;
      karte.radarDaten = karte.radarDaten; aktualisieren();
    },
    speichern: () => speichern('orte', S.orte),
    standortAktualisieren: () => standortAktualisieren(false),
  }, { fokusSuche: fokus });
}
async function standortAktualisieren(still) {
  const r = await windowsStandort();
  if (r.fehler) { if (!still) meldung(r.fehler, true); return null; }
  let name = r.name;
  if (!name) { try { const g = await holen(URLS.geocode(`${r.lat.toFixed(2)},${r.lon.toFixed(2)}`), { maxAge: 86400, art: 'json' }); name = g.daten.results?.[0]?.name; } catch { } }
  const o = { name: name || 'Mein Standort', region: '', land: '', lat: r.lat, lon: r.lon, tz: Intl.DateTimeFormat().resolvedOptions().timeZone, hoehe: r.hoehe ?? 0 };
  o.id = ortId(o); S.orte.standort = o;
  if (S.einst.standortModus === 'windows') S.orte.aktivId = o.id;
  await speichern('orte', S.orte);
  return o;
}

// ---------------- Windows-Integration ----------------
function trayAktualisieren() {
  const m = S.modell; if (!m) return;
  nativ('tray', { temp: grad(m.jetzt.temp), text: `${m.ort.name}: ${grad(m.jetzt.temp)} ${m.jetzt.zustand.text}` });
}
async function warnungenMelden() {
  const m = S.modell; if (!m || !S.einst.benachrichtigungen) return;
  const neu = (m.warnungen || []).filter(w => w.stufe >= S.einst.warnStufe && !S.gemeldet[w.id]);
  for (const w of neu) {
    await nativ('benachrichtigung', { titel: `${w.stufenName}: ${w.ereignis}`, text: `${m.ort.name}: ${w.ueberschrift}. ${uhrzeit(w.beginn, m.tz)}–${w.ende ? uhrzeit(w.ende, m.tz) : '…'} Uhr` });
    S.gemeldet[w.id] = Date.now();
  }
  for (const [k, t] of Object.entries(S.gemeldet)) if (Date.now() - t > 3 * 86400e3) delete S.gemeldet[k];
  if (neu.length) speichern('gemeldet', S.gemeldet);
}
function nativesEreignis(name) {
  if (name === 'aktualisieren') aktualisieren({ erzwingen: true });
  if (name === 'gezeigt') { statusZeichnen(); if (S.modell && Date.now() - S.modell.erstellt > 5 * 60e3) aktualisieren(); }
}

// ---------------- Bedienung ----------------
function seitenOpt() { return { aufStartseite: () => {}, aufKarte: (eb) => {
  if (eb === 'satellit') { karte.setzeWolken('live'); einstellungAendern({ wolken: 'live' }); return; }
  karte.setzeEbene(eb, true); S.einst.ebenen = { ...karte.ebenen }; speichern('einstellungen', S.einst);
} }; }
function verdrahten() {
  $('#k-neu').addEventListener('click', () => aktualisieren({ erzwingen: true }));
  $('#k-seiten').addEventListener('click', () => S.modell && oeffneWetterseiten(S.modell, S.einst, seitenOpt()));
  $('#k-warn').addEventListener('click', () => S.modell && oeffneWarnungen(S.modell));
  $('#k-einst').addEventListener('click', () => oeffneEinstellungen(S.einst, S.modell, { aendern: einstellungAendern, cacheLeeren: () => nativ('cache-leeren', {}) }));
  $('#z-plus').addEventListener('click', () => karte.zoomRein()); $('#z-minus').addEventListener('click', () => karte.zoomRaus());
  $('#z-ort').addEventListener('click', () => karte.aufOrt());
  $('#k-optionen').addEventListener('click', kartenOptionen);
  // Tooltip für Quellenangaben
  const tip = $('#tooltip');
  document.addEventListener('mouseover', e => {
    const el = e.target.closest('[data-quelle]');
    if (!el) { tip.classList.add('versteckt'); return; }
    tip.innerHTML = `<b>Quelle</b> · ${esc(el.dataset.quelle)}`; tip.classList.remove('versteckt');
  });
  document.addEventListener('mousemove', e => {
    if (tip.classList.contains('versteckt')) return;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.min(window.innerWidth - r.width - 8, e.clientX + 14) + 'px';
    tip.style.top = (e.clientY + 18 + r.height > window.innerHeight ? e.clientY - r.height - 10 : e.clientY + 18) + 'px';
  });
  document.addEventListener('keydown', e => {
    const tippt = ['INPUT', 'TEXTAREA'].includes(document.activeElement?.tagName);
    if (e.key === 'F5') { e.preventDefault(); aktualisieren({ erzwingen: true }); }
    else if (e.key === 'Escape') {
      const menue = document.querySelector('.optionen-menue');
      if (!schliesseOrte() && !schliesseOverlay()) { if (menue) menue.remove(); else nativ('fenster-schliessen', {}); } // nichts offen -> Fenster in den Infobereich
    }
    else if (e.ctrlKey && e.key.toLowerCase() === 'f') { e.preventDefault(); ortMenue(true); }
    else if (!tippt && !e.ctrlKey && !e.altKey && /^[1-5]$/.test(e.key)) ansichtWechseln(ANSICHTEN[+e.key - 1][0]);
    else if (!tippt && e.key === ' ' && S.ansicht === 'radar' && S.radarBox?._umschalten) { e.preventDefault(); S.radarBox._umschalten(); }
  });
  window.addEventListener('focus', () => nativesEreignis('gezeigt'));
}
function basisHinweis() {
  const q = $('#karte-box .karten-quelle'); if (!q) return;
  const sat = karte.basis === 'satellit';
  const wolkenQuelle = karte.wolken === 'tag' ? karte.basisText() : karte.wolken === 'live' ? 'Wolken: DWD Meteosat' : '';
  q.textContent = sat ? [wolkenQuelle, 'Grundbild: NASA Blue Marble', 'Grenzen: Natural Earth', 'Daten: DWD, CC BY 4.0'].filter(Boolean).join(' · ')
    : [karte.basis === 'detail' ? '© OpenStreetMap-Mitwirkende, OpenFreeMap' : 'Natural Earth', wolkenQuelle, 'Daten: DWD, CC BY 4.0'].filter(Boolean).join(' · ');
  $('#karte-box').classList.toggle('basis-satellit', sat);
}
// Legende: je eingeschalteter Ebene ein Abschnitt, damit sofort sichtbar ist, was die Karte gerade zeigt
function legendeZeichnen() {
  const teile = [];
  if (karte.ebenen.temperatur) teile.push(temperaturLegende());
  if (karte.ebenen.feuchte) teile.push(feuchteLegende());
  if (karte.ebenen.wind) teile.push(windLegende());
  if (karte.ebenen.radar) teile.push(radarLegende());
  if (karte.ebenen.niederschlag24) teile.push(niederschlag24Legende());
  if (karte.ebenen.warnungen) teile.push(warnLegende());
  const feld = karte.feldAn() && karte.feld?.zeit ? `<div class="legende-info">DWD ICON · ${uhrzeit(karte.feld.zeit, S.modell?.tz || 'Europe/Berlin')} Uhr</div>` : '';
  const laed = karte.feldStatus === 'laedt' ? '<div class="legende-info">Feld wird geladen …</div>' : karte.feldStatus === 'fehler' ? '<div class="legende-info fehler">Wetterfeld (DWD ICON) gerade nicht abrufbar</div>' : '';
  const wolken = { tag: karte.satDatum ? `Wolken: NASA-Tagesbild ${karte.satDatum.slice(8, 10)}.${karte.satDatum.slice(5, 7)}.` : 'Wolken: NASA-Tagesbild', live: 'Wolken: DWD Meteosat (alle 3 h)', aus: 'Wolken ausgeblendet' }[karte.wolken];
  const kacheln = karte.laedtEbenen ? '<div class="legende-info laedt"><span class="lade-punkt"></span>Kartenebenen werden geladen …</div>' : '';
  $('#legende').innerHTML = teile.map(t => `<div class="legende-teil">${t}</div>`).join('') + feld + laed + kacheln + `<div class="legende-info">${wolken}</div>`;
}
function optionenAktualisieren() {
  const m = document.querySelector('.optionen-menue'); if (!m) return;
  m.querySelectorAll('[data-e]').forEach(o => {
    const k = o.dataset.e, st = o.querySelector('.status');
    o.querySelector('.schalter').classList.toggle('an', !!karte.ebenen[k]);
    if (st && (k === 'temperatur' || k === 'feuchte' || k === 'wind')) st.textContent = karte.ebenen[k] ? ({ laedt: 'lädt …', fehler: 'nicht erreichbar' }[karte.feldStatus] || '') : '';
  });
}
function kartenOptionen() {
  const alt = document.querySelector('.optionen-menue'); if (alt) { alt.remove(); return; }
  const m = document.createElement('div'); m.className = 'optionen-menue glas';
  const opts = [
    ['radar', 'Radar', 'Niederschlag jetzt · DWD RV, 5-min'],
    ['temperatur', 'Temperatur', 'Farbfeld 2 m · DWD ICON, stündlich'],
    ['feuchte', 'Luftfeuchte', 'Relative Feuchte 2 m · DWD ICON, stündlich'],
    ['wind', 'Wind', 'Stärke + Zugrichtung · DWD ICON'],
    ['niederschlag24', 'Niederschlag 24 h', 'Summe · DWD RADOLAN SF'],
    ['warnungen', 'Warnungen', 'Amtliche DWD-Warnungen'],
  ];
  const basen = [['satellit', 'Satellit'], ['detail', 'Straßen'], ['offline', 'Offline']];
  const wolken = [['tag', 'Tagesbild'], ['live', 'Live (DWD)'], ['aus', 'Aus']];
  m.innerHTML = `<h4>KARTE</h4><div class="segment basis-seg">${basen.map(([v, t]) => `<button data-b="${v}" class="${karte.basis === v ? 'aktiv' : ''}">${t}</button>`).join('')}</div>
    <h4>WOLKEN</h4><div class="segment basis-seg">${wolken.map(([v, t]) => `<button data-w="${v}" class="${karte.wolken === v ? 'aktiv' : ''}">${t}</button>`).join('')}</div>
    <div class="opt-erkl">Tagesbild = NASA-Satellitenfoto vom Mittag (Land grün, Wolken weiß). Live = DWD-Meteosat, alle 3 Stunden neu. Aus = wolkenfreie Erde.</div>
    <h4>EBENEN</h4>${opts.map(([k, t, e]) => `<div class="opt" data-e="${k}"><div><div>${t}</div><div class="opt-erkl">${e} <span class="status"></span></div></div><span class="schalter ${karte.ebenen[k] ? 'an' : ''}"></span></div>`).join('')}
    <div class="opt" data-zeit>${sym('play')} Radar-Zeitleiste öffnen</div>`;
  $('#karte-box').appendChild(m); $('#karte-box').classList.add('menue-offen');
  new MutationObserver((_, b) => { if (!m.isConnected) { $('#karte-box').classList.remove('menue-offen'); b.disconnect(); } }).observe($('#karte-box'), { childList: true });
  m.querySelectorAll('[data-e]').forEach(o => o.addEventListener('click', () => {
    const k = o.dataset.e, an = !karte.ebenen[k]; karte.setzeEbene(k, an);
    S.einst.ebenen = { ...karte.ebenen }; speichern('einstellungen', S.einst); optionenAktualisieren(); legendeZeichnen();
  }));
  m.querySelector('[data-zeit]').addEventListener('click', () => { m.remove(); ansichtWechseln('radar'); });
  m.querySelectorAll('[data-b]').forEach(b => b.addEventListener('click', () => {
    m.querySelectorAll('[data-b]').forEach(x => x.classList.toggle('aktiv', x === b));
    einstellungAendern({ kartenBasis: b.dataset.b });
  }));
  m.querySelectorAll('[data-w]').forEach(b => b.addEventListener('click', () => {
    m.querySelectorAll('[data-w]').forEach(x => x.classList.toggle('aktiv', x === b));
    karte.setzeWolken(b.dataset.w); einstellungAendern({ wolken: b.dataset.w });
  }));
  optionenAktualisieren();
  setTimeout(() => document.addEventListener('mousedown', function weg(e) { if (!m.contains(e.target) && e.target.closest('#k-optionen') == null) { m.remove(); document.removeEventListener('mousedown', weg); } }));
}
async function einstellungAendern(teil) {
  const vorher = { ...S.einst };
  Object.assign(S.einst, teil);
  await speichern('einstellungen', S.einst);
  if ('akzent' in teil) akzentSetzen(S.einst.akzent);
  if ('animationen' in teil) { himmel.setzeAnimation(S.einst.animationen); document.body.classList.toggle('ohne-animation', !S.einst.animationen); }
  if ('kartenBasis' in teil) karte.setzeBasis(S.einst.kartenBasis);
  if ('autostart' in teil) nativ('autostart', { an: S.einst.autostart });
  if ('eigeneBilder' in teil && S.modell) { S.fotoName = null; hintergrundSetzen(); }
  if ('standortModus' in teil && teil.standortModus === 'windows') { const o = await standortAktualisieren(false); if (o) aktualisieren(); }
  if ('mosmixS' in teil || 'kpIndex' in teil) aktualisieren();
  if (('wind' in teil || 'drohne' in teil || 'stunden' in teil) && S.modell) allesZeichnen();
  void vorher;
}

let meldTimer;
function meldung(text, fehler) {
  let el = $('#meldung'); if (!el) { el = document.createElement('div'); el.id = 'meldung'; document.body.appendChild(el); }
  el.className = 'glas' + (fehler ? ' fehler' : ''); el.textContent = text;
  clearTimeout(meldTimer); meldTimer = setTimeout(() => el.remove(), 6000);
}

window.addEventListener('error', e => console.error('Fehler:', e.message));
window.addEventListener('unhandledrejection', e => console.error('Fehler:', e.reason));
start().catch(e => { console.error(e); zeigeFehlerSchirm(e); });
export { badgeWerte, mmh };
