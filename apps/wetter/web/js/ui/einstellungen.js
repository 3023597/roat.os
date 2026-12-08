// Einstellungen-Fenster inkl. Quellen-Info und Diagnose
import { overlay } from './seiten.js';
import { sym } from './symbole.js';
import { APP } from '../core/config.js';
import { nativ } from '../core/speicher.js';
import { uhrzeit, alterText } from '../core/format.js';
import { netzProtokoll } from '../core/net.js';
import { DROHNE_STANDARD } from '../core/indizes.js';

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

export const STANDARD_EINST = {
  wind: 'kmh', druck: 'hPa', regen: 'mm', temp: 'C', intervallMin: 10, standortModus: 'fest', akzent: '#3FD3FF', animationen: true,
  warnStufe: 2, benachrichtigungen: true, drohne: { ...DROHNE_STANDARD }, detailkarte: true, kartenBasis: 'satellit', stunden: 'karten', mosmixS: false, kpIndex: false,
  autostart: false, ansicht: '48', ebenen: { satellit: false, radar: true }, eigeneBilder: false,
};

const QUELLEN = [
  ['Jetzt', 'DWD-Stationsmessung (10-Minuten-Werte + stündliche Meldung, opendata.dwd.de), sonst Modell'],
  ['Stunden 0–48 h', 'DWD MOSMIX_L (Temperatur, Wind, Sicht, Wahrscheinlichkeiten) + DWD ICON (Niederschlag, Wolken, CAPE, Wind 80/120 m)'],
  ['Tage 2–7', 'DWD MOSMIX_L / DWD ICON'],
  ['Tage 8–16', 'Ensemble ECMWF ENS + NCEP GEFS über Open-Meteo (kein DWD-Produkt, 82 Läufe)'],
  ['Radar', 'DWD Radarkomposit RV (HDF5, 5-min, Vorhersage bis +2 h), eigene Darstellung'],
  ['Warnungen', 'DWD amtliche Warnungen, GeoServer dwd:Warnungen_Gemeinden'],
  ['Kartenebenen', 'DWD GeoServer (maps.dwd.de): Meteosat-Wolken, ICON-Temperatur/Wind, Warnungen, Niederschlagssumme'],
  ['Satellitenkarte', 'NASA EOSDIS GIBS: VIIRS NOAA-20/NOAA-21 Corrected Reflectance (Echtfarben, täglich) über Blue Marble (gemeinfrei)'],
  ['UV / Pollen', 'DWD Medizin-Meteorologie (climate_environment/health)'],
  ['Ortssuche / Höhe', 'Open-Meteo Geocoding / Elevation (kein DWD-Produkt)'],
  ['Basiskarte', '© OpenStreetMap-Mitwirkende, OpenFreeMap · offline: Natural Earth'],
  ['Kp-Index', 'NOAA SWPC (optional)'],
  ['Lizenz', 'Daten: Deutscher Wetterdienst (DWD), CC BY 4.0'],
];
const STATUS_NAMEN = { katalog: 'MOSMIX-Stationskatalog', mosmix: 'MOSMIX_L', mosmixS: 'MOSMIX_S', poi: 'Messung stündlich', messung10: 'Messung 10 min', icon: 'ICON', ensemble: 'Ensemble', warnungen: 'Warnungen', radar: 'Radar RV', uv: 'UV-Index', pollen: 'Pollenflug', kp: 'Kp-Index', zehnKatalog: '10-min-Stationsliste' };

export function oeffneEinstellungen(einst, modell, { aendern, cacheLeeren }) {
  const seg = (k, werte, pfad = null) => `<div class="segment" data-seg="${k}">${werte.map(([v, t]) => `<button data-v="${v}" class="${(pfad ? einst[pfad][k] : einst[k]) == v ? 'aktiv' : ''}">${t}</button>`).join('')}</div>`;
  const schalter = k => `<span class="schalter ${einst[k] ? 'an' : ''}" data-schalter="${k}" role="switch" tabindex="0"></span>`;
  const st = modell?.status || {};
  const statusZeilen = Object.entries(st).map(([k, v]) => `<tr><td>${STATUS_NAMEN[k] || k}</td><td class="${v.ok ? (v.veraltet ? 'alt' : 'ok') : 'fehler'}">${v.ok ? `● ${v.veraltet ? 'veraltet' : 'aktuell'} · Stand ${uhrzeit(new Date(v.stand), modell.tz)} (${alterText(Date.now() - new Date(v.stand))})${v.station ? ' · ' + esc(v.station) + (v.km != null ? ` (${Math.round(v.km)} km)` : '') : ''}${v.ausgabe ? ' · Lauf ' + uhrzeit(new Date(v.ausgabe), 'UTC') + ' UTC' : ''}` : '● ' + esc(v.fehler)}</td></tr>`).join('');
  const prot = netzProtokoll(), bytes = prot.filter(p => !p.ausCache).reduce((a, p) => a + (p.bytes || 0), 0);
  const f = overlay(`<div class="fenster-kopf"><div><h2>Einstellungen</h2><div class="unter">${esc(APP.name)} ${APP.version}</div></div><button class="icon-knopf" data-zu>${sym('x')}</button></div>
  <div class="fenster-inhalt">
   <div class="einst-gruppe"><h3>EINHEITEN</h3>
    <div class="einst-zeile"><span>Temperatur</span><span class="klein">°C</span></div>
    <div class="einst-zeile"><span>Wind</span>${seg('wind', [['kmh', 'km/h'], ['ms', 'm/s'], ['bft', 'Bft'], ['kn', 'kn']])}</div>
    <div class="einst-zeile"><span>Luftdruck / Niederschlag</span><span class="klein">hPa · mm</span></div></div>
   <div class="einst-gruppe"><h3>AKTUALISIERUNG & STANDORT</h3>
    <div class="einst-zeile"><div>Aktualisierung<div class="erkl">Radar und Warnungen werden unabhängig davon alle 5 Minuten geprüft.</div></div>${seg('intervallMin', [[5, '5 min'], [10, '10 min'], [15, '15 min'], [30, '30 min']])}</div>
    <div class="einst-zeile"><div>Standortmodus<div class="erkl">„Windows“ nutzt den Windows-Standortdienst (muss erlaubt sein).</div></div>${seg('standortModus', [['fest', 'Fester Ort'], ['windows', 'Windows-Standort']])}</div>
    <div class="einst-zeile"><div>MOSMIX_S stündlich laden<div class="erkl">Genauer für die ersten Stunden, aber ca. 36 MB pro Abruf (max. alle 3 h).</div></div>${schalter('mosmixS')}</div></div>
   <div class="einst-gruppe"><h3>DARSTELLUNG</h3>
    <div class="einst-zeile"><span>Akzentfarbe</span>${seg('akzent', [['#3FD3FF', 'Cyan'], ['#FF4D3D', 'Koralle'], ['#45E08A', 'Grün'], ['#FFC83D', 'Gold']])}</div>
    <div class="einst-zeile"><div>Animationen<div class="erkl">Ziehende Wolken, Regen, Sterne. Aus = weniger GPU-Last.</div></div>${schalter('animationen')}</div>
    <div class="einst-zeile"><div>Stundenprognose (48 STD)<div class="erkl">Karten = große Stundenkarten. Verlauf = Temperaturkurve mit Regenbalken.</div></div>${seg('stunden', [['karten', 'Karten'], ['verlauf', 'Verlauf']])}</div>
    <div class="einst-zeile"><div>Basiskarte<div class="erkl">Satellit = tagesaktuelles Echtfarbenbild der NASA (ab dem frühen Abend von heute, sonst von gestern) (grünes Land, weiße Wolken). Straßenkarte = OpenFreeMap. Offline = Natural Earth.</div></div>${seg('kartenBasis', [['satellit', 'Satellit'], ['detail', 'Straßenkarte'], ['offline', 'Offline']])}</div>
    <div class="einst-zeile"><div>Eigene Hintergrundbilder<div class="erkl">Eingebaut sind passende Fotos je Wetterlage. Eigene Fotos ersetzen sie – Dateien in %LOCALAPPDATA%\\RobertsWetter\\backgrounds\\ (klar.jpg, bewoelkt.jpg, regen.jpg, nacht.jpg, daemmerung.jpg, nebel.jpg, schnee.jpg, gewitter.jpg) und je Wetterseite kachel-wolken.jpg, kachel-himmelsroete.jpg, kachel-gold.jpg, kachel-mond.jpg, kachel-nebel.jpg, kachel-niederschlag.jpg, kachel-wind.jpg, kachel-drohne.jpg, kachel-start.jpg</div></div>${schalter('eigeneBilder')}</div>
    <div class="einst-zeile"><span></span><button class="knopf" data-bilder>${sym('ordner')} Bilder-Ordner öffnen</button></div></div>
   <div class="einst-gruppe"><h3>WARNUNGEN</h3>
    <div class="einst-zeile"><div>Windows-Benachrichtigung<div class="erkl">Neue amtliche Warnungen für den gewählten Ort.</div></div>${schalter('benachrichtigungen')}</div>
    <div class="einst-zeile"><span>Ab Warnstufe</span>${seg('warnStufe', [[1, 'Gelb'], [2, 'Orange'], [3, 'Rot'], [4, 'Violett']])}</div></div>
   <div class="einst-gruppe"><h3>DROHNENWETTER</h3>
    <div class="einst-zeile"><span>Max. Wind (m/s)</span><input class="zahlfeld" type="number" step="0.1" min="2" max="25" data-drohne="maxWindMs" value="${einst.drohne.maxWindMs}"></div>
    <div class="einst-zeile"><span>Max. Böen (m/s)</span><input class="zahlfeld" type="number" step="0.1" min="2" max="30" data-drohne="maxBoeMs" value="${einst.drohne.maxBoeMs}"></div>
    <div class="einst-zeile"><span>Min. Temperatur (°C)</span><input class="zahlfeld" type="number" step="1" min="-30" max="20" data-drohne="minTemp" value="${einst.drohne.minTemp}"></div>
    <div class="einst-zeile"><span>Min. Sicht (m)</span><input class="zahlfeld" type="number" step="100" min="500" max="20000" data-drohne="minSichtM" value="${einst.drohne.minSichtM}"></div>
    <div class="einst-zeile"><span>Min. Wolkenbasis (m)</span><input class="zahlfeld" type="number" step="10" min="30" max="2000" data-drohne="minBasisM" value="${einst.drohne.minBasisM}"></div>
    <div class="einst-zeile"><div>Kp-Index (NOAA) einbeziehen<div class="erkl">Geomagnetische Aktivität – Einfluss auf GPS.</div></div>${schalter('kpIndex')}</div></div>
   <div class="einst-gruppe"><h3>WINDOWS</h3>
    <div class="einst-zeile"><div>Mit Windows starten (minimiert)<div class="erkl">Startet im Infobereich neben der Uhr.</div></div>${schalter('autostart')}</div>
    <div class="einst-zeile"><div>Zwischenspeicher leeren<div class="erkl">Löscht alle geladenen Wetterdaten (Einstellungen und Orte bleiben).</div></div><button class="knopf gefahr" data-cache>Cache leeren</button></div></div>
   <div class="einst-gruppe"><h3>DATENSTATUS</h3><table class="quellen-tabelle">${statusZeilen || '<tr><td colspan="2">Noch keine Daten geladen.</td></tr>'}</table>
    <p class="klein" style="margin-top:.5rem">Netz in dieser Sitzung: ${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB neu geladen, ${prot.filter(p => p.ausCache).length} Abrufe aus dem Zwischenspeicher.</p></div>
   <div class="einst-gruppe"><h3>QUELLEN</h3><table class="quellen-tabelle">${QUELLEN.map(([a, b]) => `<tr><td>${a}</td><td>${esc(b)}</td></tr>`).join('')}</table></div>
   <div class="einst-gruppe"><h3>TASTATUR</h3><table class="quellen-tabelle"><tr><td>F5</td><td>Aktualisieren</td></tr><tr><td>Strg + F</td><td>Ort suchen</td></tr><tr><td>1 – 5</td><td>48 STD · 3 TAGE · 7 TAGE · 16 TAGE · RADAR</td></tr><tr><td>Leertaste</td><td>Radar abspielen / anhalten</td></tr><tr><td>Esc</td><td>Fenster/Menü schließen</td></tr></table></div>
  </div>`, { schmal: true });
  f.querySelectorAll('[data-seg]').forEach(s => s.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
    const k = s.dataset.seg; let v = b.dataset.v; if (/^\d+$/.test(v)) v = Number(v);
    s.querySelectorAll('button').forEach(x => x.classList.toggle('aktiv', x === b));
    aendern({ [k]: v });
  })));
  f.querySelectorAll('[data-schalter]').forEach(s => {
    const umschalten = () => { const k = s.dataset.schalter; const v = !s.classList.contains('an'); s.classList.toggle('an', v); aendern({ [k]: v }); };
    s.addEventListener('click', umschalten); s.addEventListener('keydown', e => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); umschalten(); } });
  });
  f.querySelectorAll('[data-drohne]').forEach(i => i.addEventListener('change', () => { const v = Number(i.value.replace(',', '.')); if (Number.isFinite(v)) aendern({ drohne: { ...einst.drohne, [i.dataset.drohne]: v } }); }));
  f.querySelector('[data-cache]').addEventListener('click', async () => { await cacheLeeren(); f.querySelector('[data-cache]').textContent = 'Geleert ✓'; });
  f.querySelector('[data-bilder]').addEventListener('click', () => nativ('bilder-ordner', {}));
}
