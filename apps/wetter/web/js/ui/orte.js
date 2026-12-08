// Orts-Menü: Suche (Open-Meteo-Geocoding, deutsch), aktueller Standort (Windows), Favoriten mit Stern, Sortieren per Ziehen, Löschen.
import { sym } from './symbole.js';
import { holen } from '../core/net.js';
import { URLS, MAXAGE } from '../core/config.js';
import { nativ } from '../core/speicher.js';

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const ortId = o => `${o.lat.toFixed(3)},${o.lon.toFixed(3)}`;
let offenesMenue = null;

export function schliesseOrte() { if (offenesMenue) { offenesMenue(); return true; } return false; }

export async function ortAusGeocode(r) {
  let hoehe = r.elevation;
  if (hoehe == null) { try { hoehe = (await holen(URLS.elevation(r.latitude, r.longitude), { maxAge: MAXAGE.elevation, art: 'json' })).daten.elevation?.[0]; } catch { hoehe = 0; } }
  return { name: r.name, region: [r.admin1, r.admin2 && r.admin2 !== r.name ? r.admin2 : null].filter(Boolean)[0] || '', land: r.country || '', landCode: r.country_code || '',
    lat: r.latitude, lon: r.longitude, tz: r.timezone || 'Europe/Berlin', hoehe: hoehe ?? 0 };
}

// orte: { liste:[], aktivId, standort }  aktionen: { waehle(ort), speichern(), standortAktualisieren() }
export function oeffneOrte(anker, orte, aktionen, { fokusSuche = true } = {}) {
  schliesseOrte();
  const box = document.createElement('div');
  box.className = 'orte-menue glas';
  const r = anker.getBoundingClientRect();
  box.style.left = Math.max(8, r.left) + 'px'; box.style.top = (r.bottom + 8) + 'px';
  box.innerHTML = `<div class="suche">${sym('suche')}<input type="text" placeholder="Stadt suchen …" spellcheck="false" autocomplete="off"><button class="mini" title="Schließen">${sym('x')}</button></div><div class="orte-liste"></div>`;
  document.body.appendChild(box);
  const input = box.querySelector('input'), liste = box.querySelector('.orte-liste');
  const zu = () => { box.remove(); document.removeEventListener('mousedown', aussen, true); offenesMenue = null; };
  const aussen = e => { if (!box.contains(e.target) && !anker.contains(e.target)) zu(); };
  setTimeout(() => document.addEventListener('mousedown', aussen, true));
  box.querySelector('.suche .mini').addEventListener('click', zu);
  offenesMenue = zu;
  let ergebnisse = [], fokus = -1, timer = null, anfrage = 0;

  const eintrag = (o, art, i) => {
    const fav = orte.liste.some(x => x.id === o.id);
    const aktiv = orte.aktivId === o.id;
    const unter = esc([o.region, o.land].filter(Boolean).join(' · ').toUpperCase());
    if (art === 'treffer') return `<div class="ort-eintrag ${i === fokus ? 'fokus' : ''}" data-i="${i}"><div class="wachs"><div class="nm">${esc(o.name)}</div><div class="rg">${unter}</div></div>
      <button class="mini stern ${fav ? 'an' : ''}" data-stern="${i}" title="${fav ? 'Aus Favoriten entfernen' : 'Zu Favoriten'}">${sym('stern')}</button></div>`;
    if (art === 'standort') return `<div class="ort-eintrag" data-standort><div class="wachs"><div class="nm">${esc(o.name)}</div><div class="rg">AKTUELLER STANDORT</div></div>${aktiv ? '<span class="aktiv-punkt"></span>' : ''}
      <button class="mini" data-standort-neu title="Standort neu bestimmen">${sym('aktualisieren')}</button><button class="mini" data-standort-weg title="Standort entfernen">${sym('x')}</button></div>`;
    return `<div class="ort-eintrag" draggable="true" data-fav="${i}"><span class="mini griff" title="Ziehen zum Sortieren">${sym('griff')}</span><div class="wachs"><div class="nm">${esc(o.name)}</div><div class="rg">${unter}</div></div>
      ${aktiv ? '<span class="aktiv-punkt"></span>' : ''}<button class="mini" data-weg="${i}" title="Löschen">${sym('x')}</button></div>`;
  };
  const male = () => {
    let h = '';
    if (input.value.trim().length >= 2) {
      h += `<div class="orte-abschnitt">SUCHERGEBNISSE</div>` + (ergebnisse.length ? ergebnisse.map((o, i) => eintrag(o, 'treffer', i)).join('') : `<div class="leer-hinweis">Keine Treffer.</div>`);
    }
    h += `<div class="orte-abschnitt">MEIN STANDORT</div>` + (orte.standort ? eintrag(orte.standort, 'standort') : `<div class="ort-eintrag" data-standort-neu><div class="wachs"><div class="nm">Standort bestimmen</div><div class="rg">ÜBER DEN WINDOWS-STANDORTDIENST</div></div>${sym('ortung', 'mini')}</div>`);
    h += `<div class="orte-abschnitt">FAVORITEN <span class="hinweis">GRIFF ZIEHEN ZUM SORTIEREN</span></div>`;
    h += orte.liste.length ? orte.liste.map((o, i) => eintrag(o, 'fav', i)).join('') : `<div class="leer-hinweis">Noch keine Favoriten. Suche oben nach einer Stadt und tippe auf den Stern.</div>`;
    liste.innerHTML = h;
    verdrahten();
  };
  const verdrahten = () => {
    liste.querySelectorAll('[data-i]').forEach(el => el.addEventListener('click', e => { if (e.target.closest('[data-stern]')) return; aktionen.waehle(ergebnisse[+el.dataset.i]); zu(); }));
    liste.querySelectorAll('[data-stern]').forEach(b => b.addEventListener('click', () => {
      const o = ergebnisse[+b.dataset.stern];
      const i = orte.liste.findIndex(x => x.id === o.id);
      i >= 0 ? orte.liste.splice(i, 1) : orte.liste.push(o);
      aktionen.speichern(); male();
    }));
    liste.querySelectorAll('[data-fav]').forEach(el => el.addEventListener('click', e => { if (e.target.closest('[data-weg]') || e.target.closest('.griff')) return; aktionen.waehle(orte.liste[+el.dataset.fav]); zu(); }));
    liste.querySelectorAll('[data-weg]').forEach(b => b.addEventListener('click', () => { orte.liste.splice(+b.dataset.weg, 1); aktionen.speichern(); male(); }));
    liste.querySelectorAll('[data-standort]').forEach(el => el.addEventListener('click', e => { if (e.target.closest('button')) return; aktionen.waehle(orte.standort); zu(); }));
    liste.querySelectorAll('[data-standort-neu]').forEach(el => el.addEventListener('click', async () => { const o = await aktionen.standortAktualisieren(); if (o) male(); }));
    liste.querySelectorAll('[data-standort-weg]').forEach(b => b.addEventListener('click', () => { orte.standort = null; aktionen.speichern(); male(); }));
    // Ziehen zum Sortieren
    let von = null;
    liste.querySelectorAll('[data-fav]').forEach(el => {
      el.addEventListener('dragstart', e => { von = +el.dataset.fav; el.classList.add('zieht'); e.dataTransfer.effectAllowed = 'move'; });
      el.addEventListener('dragend', () => el.classList.remove('zieht'));
      el.addEventListener('dragover', e => { e.preventDefault(); el.classList.add('drop-ueber'); });
      el.addEventListener('dragleave', () => el.classList.remove('drop-ueber'));
      el.addEventListener('drop', e => { e.preventDefault(); const nach = +el.dataset.fav; if (von != null && von !== nach) { const [x] = orte.liste.splice(von, 1); orte.liste.splice(nach, 0, x); aktionen.speichern(); } von = null; male(); });
    });
  };
  const suchen = async () => {
    const q = input.value.trim(); const nr = ++anfrage;
    if (q.length < 2) { ergebnisse = []; male(); return; }
    try {
      const r = await holen(URLS.geocode(q), { maxAge: MAXAGE.geocode, art: 'json' });
      if (nr !== anfrage) return;
      ergebnisse = (r.daten.results || []).map(x => ({ name: x.name, region: x.admin1 || '', land: x.country || '', landCode: x.country_code || '', lat: x.latitude, lon: x.longitude, tz: x.timezone || 'UTC', hoehe: x.elevation ?? 0 }))
        .map(o => ({ ...o, id: ortId(o) }));
      fokus = ergebnisse.length ? 0 : -1; male();
    } catch (e) { liste.innerHTML = `<div class="leer-hinweis">Suche gerade nicht möglich: ${esc(e.message)}</div>`; }
  };
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(suchen, 250); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { fokus = Math.min(ergebnisse.length - 1, fokus + 1); male(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { fokus = Math.max(0, fokus - 1); male(); e.preventDefault(); }
    if (e.key === 'Enter' && ergebnisse[fokus]) { aktionen.waehle(ergebnisse[fokus]); zu(); }
    if (e.key === 'Escape') zu();
  });
  male();
  if (fokusSuche) setTimeout(() => input.focus(), 30);
}

// Windows-Standort über die Brücke
export async function windowsStandort() {
  const r = await nativ('standort');
  if (!r || r.fehler || r.lat == null) return { fehler: r?.fehler || 'Standort nicht verfügbar (Windows-Standortdienst aus oder nicht erlaubt)' };
  return r;
}
