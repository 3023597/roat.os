// Menü „Wetterseiten“ mit Bild-Kacheln und die acht Detailseiten; außerdem das Warnungen-Fenster.
import { sym, wetterSymbol } from './symbole.js';
import { maleKachel } from './hintergrund.js';
import { linienDiagramm, horizontDiagramm, kompassRose, mondGrafik, rem } from './diagramme.js';
import { grad, zahl, uhrzeit, tagKurz, mm, km, prozent, windText, beaufort, BFT_NAMEN, himmelsrichtung, meter, teile } from '../core/format.js';
import { sonnenZeiten, sonnenPosition, mondBeleuchtung, mondPhasenName, mondZeiten, mondPosition, bahnen } from '../core/astro.js';
import { himmelsroete, goldeneWolken, nebelWahrscheinlichkeit, drohnenAmpel, DROHNE_STANDARD } from '../core/indizes.js';
import { capeStufe, absoluteFeuchte, feuchteEmpfinden, RAUM_ABS_FEUCHTE } from '../core/wetter.js';
import { ladeHorizontLinie } from '../core/laden.js';
import { tagesbeginn } from '../core/format.js';

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let schliessenFn = null;

export function overlay(html, { schmal = false, onZu } = {}) {
  schliesseOverlay();
  const s = document.createElement('div'); s.className = 'schleier';
  s.innerHTML = `<div class="fenster glas ${schmal ? 'schmal' : ''}" role="dialog">${html}</div>`;
  document.body.appendChild(s);
  const zu = () => { s.remove(); schliessenFn = null; onZu?.(); };
  s.addEventListener('mousedown', e => { if (e.target === s) zu(); });
  s.querySelectorAll('[data-zu]').forEach(b => b.addEventListener('click', zu));
  schliessenFn = zu;
  return s.querySelector('.fenster');
}
export function schliesseOverlay() { if (schliessenFn) { schliessenFn(); return true; } return false; }
const kopf = (titel, ort, zurueck = false) => `<div class="fenster-kopf"><div>${zurueck ? `<button class="zurueck" data-zurueck>${sym('pfeilLinks')} Wetterseiten</button>` : ''}<h2>${esc(titel)}</h2><div class="unter">${esc(ort)}</div></div><button class="icon-knopf" data-zu title="Schließen (Esc)">${sym('x')}</button></div>`;

// ---------- Hilfen ----------
function naechsteEreignisse(m) {
  const ort = m.ort, jetzt = m.erstellt, out = [];
  for (let d = 0; d < 3; d++) {
    const sz = sonnenZeiten(new Date(jetzt.getTime() + d * 86400e3), ort.lat, ort.lon, ort.hoehe);
    if (sz.aufgang && sz.aufgang > jetzt) out.push({ art: 'morgen', zeit: sz.aufgang, sz });
    if (sz.untergang && sz.untergang > jetzt) out.push({ art: 'abend', zeit: sz.untergang, sz });
  }
  return out.sort((a, b) => a.zeit - b.zeit).slice(0, 2);
}
function stundeBei(m, zeit) { return m.stunden.reduce((b, s) => Math.abs(s.zeit - zeit) < Math.abs(b.zeit - zeit) ? s : b, m.stunden[0]); }
function linieFern(linie, ereignis) {
  const l = linie?.[ereignis.art]; if (!l?.reihen) return null;
  const werte = [];
  l.reihen.forEach((r, i) => {
    if (i === 0 || !r?.hourly) return; // 50 km = noch Ortsnähe
    const idx = r.hourly.time.findIndex(t => Math.abs(new Date(t + ':00Z') - ereignis.zeit) <= 1800e3);
    if (idx >= 0) werte.push((r.hourly.cloud_cover_low[idx] ?? 0) + 0.3 * (r.hourly.cloud_cover_mid[idx] ?? 0));
  });
  return werte.length ? Math.min(100, werte.reduce((a, b) => a + b, 0) / werte.length) : null;
}
export function roeteFuer(m, ev, linie = null) {
  const s = stundeBei(m, ev.zeit);
  const e = { tief: s.wolkenTief, mittel: s.wolkenMittel, hoch: s.wolkenHoch, tiefFern: linieFern(linie, ev), niederschlag: s.niederschlag, sicht: s.sicht, feuchte: s.feuchte };
  return { roete: himmelsroete(e), gold: goldeneWolken(e), stunde: s };
}

// ---------- Menü ----------
const KACHELN = [
  ['wolken', 'Wolken', 'wolke'], ['himmelsroete', 'Himmelsröte', 'himmelsroete'], ['gold', 'Goldene Wolken', 'goldwolke'], ['mond', 'Mond & Horizont', 'mond'],
  ['nebel', 'Nebel & Sicht', 'nebel'], ['niederschlag', 'Niederschlag', 'regen'], ['wind', 'Wind', 'wind'], ['drohne', 'Drohnenwetter', 'drohne'],
  ['feuchte', 'Luftfeuchte', 'feuchte'],
];
export function badgeWerte(m, einst) {
  const ev = naechsteEreignisse(m)[0];
  const r = ev ? roeteFuer(m, ev) : null;
  const nb = nebelWahrscheinlichkeit({ wwM: stundeBei(m, m.erstellt).nebelWk, temp: m.jetzt.temp, taupunkt: m.jetzt.taupunkt, windKmh: m.jetzt.windKmh, feuchte: m.jetzt.feuchte, sicht: m.jetzt.sicht });
  const dr = drohnenAmpel({ ...stundeBei(m, m.erstellt), ...m.jetzt, wolkenbasis: m.jetzt.wolkenbasis, kp: m.kp?.kp }, { ...DROHNE_STANDARD, ...einst.drohne });
  return {
    wolken: prozent(m.jetzt.wolken), himmelsroete: r ? `${r.roete.wert} / 100` : '–', gold: r ? `${r.gold.wert} %` : '–',
    mond: `${Math.round(mondBeleuchtung(m.erstellt).anteil * 100)} %`, nebel: nb.wert == null ? '–' : `${nb.wert} %`,
    niederschlag: mm(m.tage[0]?.regenSumme ?? 0), wind: windText(m.jetzt.windKmh, einst.wind), drohne: dr.text,
    feuchte: prozent(m.jetzt.feuchte),
  };
}
export function oeffneWetterseiten(m, einst, { aufStartseite, aufKarte } = {}) {
  const b = badgeWerte(m, einst);
  const f = overlay(`${kopf('Wetterseiten', m.ort.name)}<div class="fenster-inhalt"><div class="seiten-raster">
    <div class="seiten-kachel breit" tabindex="0" data-seite="start"><canvas></canvas><span class="badge">Öffnen</span><span class="titel">${sym('haus')} Startseite</span></div>
    ${KACHELN.map(([id, name, ic]) => `<div class="seiten-kachel" tabindex="0" data-seite="${id}"><canvas></canvas><span class="badge">${esc(b[id])}</span><span class="titel">${sym(ic)} ${name}</span></div>`).join('')}
  </div></div>`);
  const lage = { sonnenhoehe: sonnenPosition(m.erstellt, m.ort.lat, m.ort.lon).hoehe, mondPhase: mondBeleuchtung(m.erstellt).phase };
  requestAnimationFrame(() => f.querySelectorAll('.seiten-kachel').forEach(k => {
    const c = k.querySelector('canvas');
    maleKachel(c, k.dataset.seite, lage);
    // Foto je Kachel: eigenes (backgrounds\kachel-<name>.jpg) vor eingebautem
    const id = k.dataset.seite, quellen = [...(einst.eigeneBilder ? [`/bg/kachel-${id}.jpg`] : []), `bilder/kachel-${id}.jpg`];
    const probiere = i => { if (i >= quellen.length) return; const img = new Image();
      img.onload = () => { c.style.background = `center/cover url(${img.src})`; c.getContext('2d').clearRect(0, 0, c.width, c.height); k.classList.add('mit-foto'); };
      img.onerror = () => probiere(i + 1); img.src = quellen[i]; };
    probiere(0);
  }));
  f.querySelectorAll('.seiten-kachel').forEach(k => {
    const go = () => k.dataset.seite === 'start' ? (schliesseOverlay(), aufStartseite?.()) : oeffneSeite(k.dataset.seite, m, einst, { aufKarte });
    k.addEventListener('click', go); k.addEventListener('keydown', e => { if (e.key === 'Enter') go(); });
  });
}

// ---------- Detailseiten ----------
export function oeffneSeite(id, m, einst, opt = {}) {
  const name = { wolken: 'Wolken', himmelsroete: 'Himmelsröte', gold: 'Goldene Wolken', mond: 'Mond & Horizont', nebel: 'Nebel & Sicht', niederschlag: 'Niederschlag', wind: 'Wind', drohne: 'Drohnenwetter', feuchte: 'Luftfeuchte' }[id];
  const f = overlay(`${kopf(name, m.ort.name, true)}<div class="fenster-inhalt"><div class="seite-raster"></div><p class="quellen-fuss" style="padding:1rem 0 0"></p></div>`);
  f.querySelector('[data-zurueck]').addEventListener('click', () => oeffneWetterseiten(m, einst, opt));
  const r = f.querySelector('.seite-raster'), fuss = f.querySelector('.quellen-fuss');
  const W = () => Math.max(300, r.clientWidth);
  const s48 = m.stunden.filter(s => s.zeit >= new Date(m.erstellt.getTime() - 3600e3)).slice(0, 49);
  const nacht = nachtSpannen(m, s48);
  const brett = (cls, titel, inhalt) => `<div class="feld ${cls}"><h3>${titel}</h3>${inhalt}</div>`;
  fuss.textContent = 'Quellen: ' + Object.values(m.quellen).join(' · ');
  if (id === 'wolken') {
    r.innerHTML = brett('s4', 'BEDECKUNG JETZT', `<div class="grosszahl">${zahl(m.jetzt.wolken, 0)}<small> %</small></div><div class="wert-liste" style="margin-top:.8rem">
        <span>Tief (&lt; 2 km)</span><span>${prozent(s48[0]?.wolkenTief)}</span><span>Mittel (2–7 km)</span><span>${prozent(s48[0]?.wolkenMittel)}</span><span>Hoch (&gt; 7 km)</span><span>${prozent(s48[0]?.wolkenHoch)}</span>
        <span>Wolkenbasis</span><span>${meter(m.jetzt.wolkenbasis)} ${m.jetzt.basisGeschaetzt ? '<small class="klein">(geschätzt)</small>' : '<small class="klein">(gemessen)</small>'}</span></div>`)
      + brett('s8', 'BEDECKUNG 48 STUNDEN', `<div class="d1" style="height:15rem"></div><div class="legende-zeile"><span><i style="background:#F2F7FF"></i>Gesamt</span><span><i style="background:#7AB8FF"></i>Tief</span><span><i style="background:#3FD3FF"></i>Mittel</span><span><i style="background:#B79CFF"></i>Hoch</span></div>`)
      + brett('s6', 'WOLKENBASIS 48 STUNDEN (GESCHÄTZT AUS TEMPERATUR − TAUPUNKT)', `<div class="d2" style="height:11rem"></div>`)
      + brett('s6', 'WOLKENKARTE', `<p class="klein" style="line-height:1.6">Die große Karte zeigt als Grundkarte das NASA-Echtfarbenbild des Tages (VIIRS). Dazu lässt sich die DWD-Wolkenebene (METEOSAT, alle 3 Stunden neu) einblenden.</p><button class="knopf" data-karte>${sym('ebenen')} Wolkenebene auf der Karte zeigen</button>`);
    requestAnimationFrame(() => {
      const w = r.querySelector('.d1').clientWidth;
      r.querySelector('.d1').innerHTML = linienDiagramm([
        { name: 'Gesamt', farbe: '#F2F7FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.wolken })), flaeche: true },
        { name: 'Tief', farbe: '#7AB8FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.wolkenTief })) },
        { name: 'Mittel', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.wolkenMittel })) },
        { name: 'Hoch', farbe: '#B79CFF', werte: s48.map(s => ({ zeit: s.zeit, v: s.wolkenHoch })), gestrichelt: true }],
      { breite: w, hoehe: rem() * 15, tz: m.tz, einheit: ' %', min: 0, max: 100, nacht });
      const w2 = r.querySelector('.d2').clientWidth;
      r.querySelector('.d2').innerHTML = linienDiagramm([{ name: 'Basis', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.wolkenbasis })), flaeche: true }], { breite: w2, hoehe: rem() * 11, tz: m.tz, einheit: ' m', min: 0, nacht });
    });
    r.querySelector('[data-karte]').addEventListener('click', () => { schliesseOverlay(); opt.aufKarte?.('satellit'); });
  }
  if (id === 'himmelsroete' || id === 'gold') {
    const evs = naechsteEreignisse(m);
    const male = (linie) => {
      r.innerHTML = evs.map(ev => {
        const x = roeteFuer(m, ev, linie), idx = id === 'gold' ? x.gold : x.roete, sz = ev.sz;
        const gold = ev.art === 'morgen' ? sz.goldMorgen : sz.goldAbend, blau = ev.art === 'morgen' ? sz.blauMorgen : sz.blauAbend;
        const az = sonnenPosition(ev.zeit, m.ort.lat, m.ort.lon).azimut;
        return brett('s6', `${ev.art === 'morgen' ? 'MORGENROT' : 'ABENDROT'} · ${tagKurz(ev.zeit, m.tz).toUpperCase()}`, `
          <div style="display:flex;align-items:flex-end;gap:1.2rem"><div class="grosszahl">${idx.wert}<small>${id === 'gold' ? ' %' : ' / 100'}</small></div><div class="klein" style="padding-bottom:.4rem">Chance: <b style="color:var(--text)">${idx.stufe}</b></div></div>
          <div class="wert-liste" style="margin-top:.9rem"><span>${ev.art === 'morgen' ? 'Sonnenaufgang' : 'Sonnenuntergang'}</span><span>${uhrzeit(ev.zeit, m.tz)} Uhr · Richtung ${himmelsrichtung(az)} (${Math.round(az)}°)</span>
          <span>Goldene Stunde</span><span>${uhrzeit(gold[0], m.tz)}–${uhrzeit(gold[1], m.tz)}</span><span>Blaue Stunde</span><span>${uhrzeit(blau[0], m.tz)}–${uhrzeit(blau[1], m.tz)}</span>
          <span>Wolken tief/mittel/hoch</span><span>${prozent(x.stunde.wolkenTief)} / ${prozent(x.stunde.wolkenMittel)} / ${prozent(x.stunde.wolkenHoch)}</span>
          <span>Horizont (50–300 km)</span><span>${linie ? (linieFern(linie, ev) == null ? '–' : prozent(linieFern(linie, ev)) + ' tiefe Wolken') : 'wird geladen …'}</span></div>
          <ul class="gruende">${idx.gruende.map(g => `<li>${esc(g)}</li>`).join('')}</ul>`);
      }).join('') + brett('s12', 'SO ENTSTEHT DER INDEX', `<p class="klein" style="line-height:1.6;margin:0">${id === 'gold'
        ? 'Goldene Wolken entstehen, wenn die tief stehende Sonne aufgelockerte Wolken von unten anstrahlt. Bewertet werden Wolkenmenge (ideal 20–65 %), ein freier Horizont in Richtung Sonne (ICON-Wolken entlang der Blickrichtung in 100–300 km) und Niederschlag.'
        : 'Ein kräftiges Morgen- oder Abendrot braucht mittelhohe/hohe Wolken als „Leinwand“ (ideal 30–70 %), wenig tiefe Wolken über dem Ort und – entscheidend – einen freien Horizont in Richtung Sonne, damit das Licht die Wolken von unten erreicht. Ausgewertet werden ICON-Wolken entlang der Blickrichtung in 100–300 km Entfernung, dazu Niederschlag und Sicht.'}</p>`);
    };
    male(null);
    ladeHorizontLinie(m.ort, m.erstellt).then(l => { if (document.body.contains(r)) male(l); }).catch(() => {});
  }
  if (id === 'mond') {
    const b = mondBeleuchtung(m.erstellt), mz = mondZeiten(tagesbeginn(m.erstellt, m.tz), m.ort.lat, m.ort.lon), mp = mondPosition(m.erstellt, m.ort.lat, m.ort.lon);
    const sz = sonnenZeiten(m.erstellt, m.ort.lat, m.ort.lon, m.ort.hoehe);
    const nachtStd = m.stunden.filter(s => s.zeit > m.erstellt && !s.tag).slice(0, 14);
    const nw = nachtStd.length ? nachtStd.reduce((a, s) => a + (s.wolken ?? 50), 0) / nachtStd.length : null;
    const sicht = nw == null ? '–' : nw < 30 ? 'gut sichtbar' : nw < 70 ? 'zeitweise sichtbar' : 'meist verdeckt';
    r.innerHTML = brett('s4', 'MONDPHASE', `<div style="display:flex;justify-content:center">${mondGrafik(b.phase, rem() * 9)}</div><div style="text-align:center;margin-top:.6rem;font-size:1.2rem;font-weight:700">${mondPhasenName(b.phase)}</div><div class="klein" style="text-align:center">${Math.round(b.anteil * 100)} % beleuchtet</div>`)
      + brett('s8', 'MOND & SONNE', `<div class="wert-liste"><span>Mondaufgang</span><span>${mz.aufgang ? uhrzeit(mz.aufgang, m.tz) + ' Uhr' : (mz.immerOben ? 'ganztägig über dem Horizont' : '—')}</span>
        <span>Monduntergang</span><span>${mz.untergang ? uhrzeit(mz.untergang, m.tz) + ' Uhr' : (mz.immerUnten ? 'ganztägig unter dem Horizont' : '—')}</span>
        <span>Mond jetzt</span><span>Höhe ${zahl(mp.hoehe, 0)}° · Azimut ${zahl(mp.azimut, 0)}° (${himmelsrichtung(mp.azimut)})</span>
        <span>Sonne jetzt</span><span>Höhe ${zahl(sonnenPosition(m.erstellt, m.ort.lat, m.ort.lon).hoehe, 0)}° · Azimut ${zahl(sonnenPosition(m.erstellt, m.ort.lat, m.ort.lon).azimut, 0)}°</span>
        <span>Sonnenaufgang / -untergang</span><span>${uhrzeit(sz.aufgang, m.tz)} / ${uhrzeit(sz.untergang, m.tz)}</span>
        <span>Bürgerliche Dämmerung</span><span>${uhrzeit(sz.buergAnf, m.tz)} / ${uhrzeit(sz.buergEnde, m.tz)}</span>
        <span>Nautische Dämmerung</span><span>${uhrzeit(sz.nautAnf, m.tz)} / ${uhrzeit(sz.nautEnde, m.tz)}</span>
        <span>Astronomische Dämmerung</span><span>${sz.astroAnf ? uhrzeit(sz.astroAnf, m.tz) + ' / ' + uhrzeit(sz.astroEnde, m.tz) : 'keine echte Nacht'}</span>
        <span>Sichtbarkeit heute Nacht</span><span>${sicht}${nw != null ? ` (Ø ${Math.round(nw)} % Wolken)` : ''}</span></div>`)
      + brett('s12', 'HORIZONT – BAHN VON SONNE (GELB) UND MOND (WEISS, GESTRICHELT) HEUTE', `<div class="d1" style="height:14rem"></div>`);
    requestAnimationFrame(() => { const el = r.querySelector('.d1'); el.innerHTML = horizontDiagramm(bahnen(tagesbeginn(m.erstellt, m.tz), m.ort.lat, m.ort.lon), { breite: el.clientWidth, hoehe: rem() * 14, tz: m.tz }); });
    fuss.textContent = 'Astronomie lokal berechnet (NOAA-Sonnenformeln, Mond nach Meeus vereinfacht) · Bewölkung: ' + m.quellen.stunden;
  }
  if (id === 'nebel') {
    const reihe = s48.map(s => ({ s, p: nebelWahrscheinlichkeit({ wwM: s.nebelWk, temp: s.temp, taupunkt: s.taupunkt, windKmh: s.windKmh, feuchte: s.feuchte, sicht: s.sicht }) }));
    const jetztP = nebelWahrscheinlichkeit({ wwM: s48[0]?.nebelWk, temp: m.jetzt.temp, taupunkt: m.jetzt.taupunkt, windKmh: m.jetzt.windKmh, feuchte: m.jetzt.feuchte, sicht: m.jetzt.sicht });
    const zeiten = []; let a = null;
    reihe.forEach((x, i) => { const n = (x.p.wert ?? 0) >= 50; if (n && a == null) a = x.s.zeit; if ((!n || i === reihe.length - 1) && a) { zeiten.push([a, x.s.zeit]); a = null; } });
    r.innerHTML = brett('s4', 'NEBEL JETZT', `<div class="grosszahl">${jetztP.wert ?? '–'}<small> %</small></div><div class="wert-liste" style="margin-top:.8rem">
        <span>MOSMIX-Wahrscheinlichkeit</span><span>${jetztP.mosmix == null ? '–' : jetztP.mosmix + ' %'}</span><span>Eigene Abschätzung</span><span>${jetztP.eigen == null ? '–' : jetztP.eigen + ' %'}</span>
        <span>Taupunktdifferenz</span><span>${m.jetzt.temp != null && m.jetzt.taupunkt != null ? zahl(m.jetzt.temp - m.jetzt.taupunkt, 1) + ' K' : '–'}</span>
        <span>Feuchte</span><span>${prozent(m.jetzt.feuchte)}</span><span>Wind</span><span>${windText(m.jetzt.windKmh, einst.wind)}</span><span>Sichtweite</span><span>${km(m.jetzt.sicht)}</span></div>`)
      + brett('s8', 'NEBELWAHRSCHEINLICHKEIT 48 STUNDEN', `<div class="d1" style="height:12rem"></div>`)
      + brett('s8', 'SICHTWEITE 48 STUNDEN (MOSMIX)', `<div class="d2" style="height:11rem"></div>`)
      + brett('s4', 'NEBELZEITEN', zeiten.length ? `<ul class="gruende">${zeiten.map(([x, y]) => `<li>${tagKurz(x, m.tz)} ${uhrzeit(x, m.tz)}–${uhrzeit(y, m.tz)} Uhr</li>`).join('')}</ul>` : '<p class="klein">In den nächsten 48 Stunden ist kein Nebel wahrscheinlich (unter 50 %).</p>');
    requestAnimationFrame(() => {
      const e1 = r.querySelector('.d1'), e2 = r.querySelector('.d2');
      e1.innerHTML = linienDiagramm([{ name: 'Nebel', farbe: '#DCE6F3', werte: reihe.map(x => ({ zeit: x.s.zeit, v: x.p.wert })), flaeche: true }], { breite: e1.clientWidth, hoehe: rem() * 12, tz: m.tz, einheit: ' %', min: 0, max: 100, nacht });
      e2.innerHTML = linienDiagramm([{ name: 'Sicht', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.sicht == null ? null : s.sicht / 1000 })), flaeche: true }], { breite: e2.clientWidth, hoehe: rem() * 11, tz: m.tz, einheit: ' km', min: 0, nacht });
    });
  }
  if (id === 'feuchte') {
    const j = m.jetzt, abs = absoluteFeuchte(j.temp, j.feuchte), emp = feuchteEmpfinden(j.taupunkt, j.feuchte, j.temp);
    const t7 = m.tage.slice(0, 7).map(t => {
      const st = m.stunden.filter(s => s.zeit >= t.datum && s.zeit < new Date(t.datum.getTime() + 864e5) && s.feuchte != null);
      const w = st.map(s => s.feuchte);
      return { t, min: w.length ? Math.min(...w) : null, max: w.length ? Math.max(...w) : null, td: st.length ? Math.max(...st.map(s => s.taupunkt ?? -99)) : null };
    });
    const lueften = abs == null ? '' : abs < RAUM_ABS_FEUCHTE - 0.5
      ? `Draußen ist weniger Wasser in der Luft (${zahl(abs, 1)} g/m³) als in einer Wohnung bei 20 °C und 50 % (ca. ${zahl(RAUM_ABS_FEUCHTE, 1)} g/m³): <b>Lüften trocknet die Räume.</b>`
      : `Draußen ist ähnlich viel oder mehr Wasser in der Luft (${zahl(abs, 1)} g/m³) als in einer Wohnung bei 20 °C und 50 % (ca. ${zahl(RAUM_ABS_FEUCHTE, 1)} g/m³): Lüften bringt jetzt kaum trockenere Luft – <b>kurz stoßlüften statt kippen.</b>`;
    r.innerHTML = brett('s4', 'LUFTFEUCHTE JETZT', `<div class="grosszahl">${zahl(j.feuchte, 0)}<small> %</small></div><div class="wert-liste" style="margin-top:.8rem">
        <span>Empfinden</span><span>${esc(emp.text)}</span><span>Taupunkt</span><span>${grad(j.taupunkt)}</span>
        <span>Taupunktdifferenz</span><span>${j.temp != null && j.taupunkt != null ? zahl(j.temp - j.taupunkt, 1) + ' K' : '–'}</span>
        <span>Absolute Feuchte</span><span>${abs == null ? '–' : zahl(abs, 1) + ' g/m³'}</span><span>Temperatur</span><span>${grad(j.temp)}</span>
        <span>Quelle</span><span class="klein">${esc(j.quelle?.feuchte || 'DWD')}</span></div>`)
      + brett('s8', 'RELATIVE FEUCHTE 48 STUNDEN', `<div class="d1" style="height:12rem"></div>`)
      + brett('s8', 'TEMPERATUR UND TAUPUNKT 48 STUNDEN', `<div class="d2" style="height:11rem"></div><div class="legende-zeile"><span><i style="background:#FF9F1C"></i>Temperatur</span><span><i style="background:#3FD3FF"></i>Taupunkt</span></div><p class="klein">Je näher die Linien zusammenrücken, desto feuchter die Luft – berühren sie sich, droht Nebel oder Tau.</p>`)
      + brett('s4', 'JE TAG (MIN – MAX)', `<div class="wert-liste">${t7.map(x => `<span>${tagKurz(x.t.datum, m.tz)}</span><span>${x.min == null ? '–' : `${Math.round(x.min)} – ${Math.round(x.max)} %`}</span>`).join('')}</div>`)
      + brett('s8', 'LÜFTEN', `<p class="klein" style="line-height:1.6">${lueften}</p>`)
      + brett('s4', 'FEUCHTE-KARTE', `<p class="klein" style="line-height:1.6">Die große Karte zeigt die Luftfeuchte als Farbfeld (DWD ICON, stündlich).</p><button class="knopf" data-karte>${sym('ebenen')} Auf der Karte zeigen</button>`);
    requestAnimationFrame(() => {
      const e1 = r.querySelector('.d1'), e2 = r.querySelector('.d2');
      e1.innerHTML = linienDiagramm([{ name: 'Feuchte', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.feuchte })), flaeche: true }], { breite: e1.clientWidth, hoehe: rem() * 12, tz: m.tz, einheit: ' %', min: 0, max: 100, nacht });
      e2.innerHTML = linienDiagramm([{ name: 'Temperatur', farbe: '#FF9F1C', werte: s48.map(s => ({ zeit: s.zeit, v: s.temp })) },
        { name: 'Taupunkt', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: s.taupunkt })), flaeche: true }], { breite: e2.clientWidth, hoehe: rem() * 11, tz: m.tz, einheit: '°', nacht });
    });
    r.querySelector('[data-karte]').addEventListener('click', () => { schliesseOverlay(); opt.aufKarte?.('feuchte'); });
  }
  if (id === 'niederschlag') {
    const rv = m.radar?.reihe || [];
    const t7 = m.tage.slice(0, 7);
    const art = s48.find(s => (s.niederschlag || 0) >= 0.1)?.art || 'Regen';
    const sfg = s48.map(s => s.schneefallgrenze).filter(v => v != null);
    r.innerHTML = brett('s6', 'RADAR-KURZFRIST (DWD RV, NÄCHSTE 2 STUNDEN)', rv.length ? `<div class="d0" style="height:9rem"></div><p class="klein">${esc(m.gleich.satz1)}</p>` : `<p class="klein">${esc(m.hinweise?.radar || 'Radar-Vorhersage gerade nicht verfügbar.')}</p>`)
      + brett('s6', 'ÜBERBLICK', `<div class="wert-liste"><span>Heute</span><span>${mm(t7[0]?.regenSumme)} · ${Math.round(t7[0]?.regenWk ?? 0)} %</span><span>Morgen</span><span>${mm(t7[1]?.regenSumme)} · ${Math.round(t7[1]?.regenWk ?? 0)} %</span>
        <span>Nächste 48 h</span><span>${mm(s48.reduce((a, s) => a + (s.niederschlag || 0), 0))}</span><span>Art</span><span>${art}</span>
        <span>Schneefallgrenze</span><span>${sfg.length ? meter(Math.min(...sfg)) + ' – ' + meter(Math.max(...sfg)) : 'kein Schnee erwartet'}</span>
        <span>Nullgradgrenze</span><span>${s48[0]?.nullgradgrenze != null ? meter(s48[0].nullgradgrenze) : '–'}</span></div>`)
      + brett('s8', 'MENGE UND WAHRSCHEINLICHKEIT JE STUNDE (48 H)', `<div class="d1" style="height:12rem"></div><div class="legende-zeile"><span><i style="background:#6CC6FF"></i>mm/h</span><span><i style="background:#FFC83D"></i>Wahrscheinlichkeit (MOSMIX, %)</span></div>`)
      + brett('s4', 'JE TAG', `<div class="wert-liste">${t7.map(t => `<span>${tagKurz(t.datum, m.tz)}</span><span>${mm(t.regenSumme)} · ${Math.round(t.regenWk)} %</span>`).join('')}</div>`);
    requestAnimationFrame(() => {
      const e1 = r.querySelector('.d1'), W1 = e1.clientWidth, H1 = rem() * 12;
      e1.innerHTML = balkenDiagramm(s48, W1, H1, m.tz);
      const e0 = r.querySelector('.d0');
      if (e0) e0.innerHTML = linienDiagramm([{ name: 'Radar', farbe: '#6CC6FF', werte: rv.map(x => ({ zeit: x.zeit, v: x.mmh })), flaeche: true }], { breite: e0.clientWidth, hoehe: rem() * 9, tz: m.tz, einheit: '', min: 0, max: Math.max(1, ...rv.map(x => x.mmh || 0)), schritt: 6 });
    });
  }
  if (id === 'wind') {
    const bft = beaufort(m.jetzt.windKmh);
    r.innerHTML = brett('s4', 'WIND JETZT', `<div style="display:flex;justify-content:center">${kompassRose(m.jetzt.windRichtung, m.jetzt.windKmh, rem() * 12)}</div>
        <div class="wert-liste" style="margin-top:.6rem"><span>Richtung</span><span>${himmelsrichtung(m.jetzt.windRichtung)} (${m.jetzt.windRichtung ?? '–'}°)</span><span>Mittelwind</span><span>${windText(m.jetzt.windKmh, einst.wind)}</span>
        <span>Böen</span><span>${windText(m.jetzt.boeenKmh, einst.wind)}</span><span>Beaufort</span><span>${bft ?? '–'} · ${BFT_NAMEN[bft] ?? ''}</span>
        <span>In 80 m</span><span>${windText(s48[0]?.wind80, einst.wind)}</span><span>In 120 m</span><span>${windText(s48[0]?.wind120, einst.wind)}</span></div>`)
      + brett('s8', 'VERLAUF 48 STUNDEN', `<div class="d1" style="height:15rem"></div><div class="legende-zeile"><span><i style="background:#3FD3FF"></i>Mittelwind 10 m</span><span><i style="background:#FF9F1C"></i>Böen</span><span><i style="background:#B79CFF"></i>120 m</span></div>`);
    requestAnimationFrame(() => {
      const e1 = r.querySelector('.d1');
      const f = v => v == null ? null : einst.wind === 'ms' ? v / 3.6 : einst.wind === 'kn' ? v / 1.852 : einst.wind === 'bft' ? beaufort(v) : v;
      e1.innerHTML = linienDiagramm([
        { name: 'Wind', farbe: '#3FD3FF', werte: s48.map(s => ({ zeit: s.zeit, v: f(s.windKmh) })), flaeche: true },
        { name: 'Böen', farbe: '#FF9F1C', werte: s48.map(s => ({ zeit: s.zeit, v: f(s.boeenKmh) })) },
        { name: '120 m', farbe: '#B79CFF', werte: s48.map(s => ({ zeit: s.zeit, v: f(s.wind120) })), gestrichelt: true }],
      { breite: e1.clientWidth, hoehe: rem() * 15, tz: m.tz, einheit: '', min: 0, nacht });
    });
  }
  if (id === 'drohne') {
    const g = { ...DROHNE_STANDARD, ...einst.drohne };
    const reihe = s48.slice(0, 25).map(s => ({ s, a: drohnenAmpel({ ...s, kp: m.kp?.kp }, g) }));
    const jetztA = drohnenAmpel({ ...s48[0], ...m.jetzt, kp: m.kp?.kp }, g);
    const farbe = st => ['var(--gut)', 'var(--mittel)', 'var(--schlecht)'][st];
    r.innerHTML = brett('s6', 'JETZT', `<div class="ampel" style="color:${farbe(jetztA.stufe)}"><span class="lampe"></span>${jetztA.text}</div><ul class="gruende">${jetztA.gruende.length ? jetztA.gruende.map(x => `<li>${esc(x)}</li>`).join('') : '<li>keine Einschränkungen nach deinen Grenzwerten</li>'}</ul>`)
      + brett('s6', 'GRENZWERTE (EINSTELLUNGEN)', `<div class="wert-liste"><span>Klasse</span><span>${esc(g.gewichtsklasse)}</span><span>Max. Wind</span><span>${zahl(g.maxWindMs, 1)} m/s</span><span>Max. Böen</span><span>${zahl(g.maxBoeMs, 1)} m/s</span>
        <span>Temperatur</span><span>ab ${g.minTemp} °C</span><span>Sicht</span><span>ab ${km(g.minSichtM)}</span><span>Wolkenbasis</span><span>ab ${g.minBasisM} m</span><span>Kp-Index</span><span>${m.kp ? zahl(m.kp.kp, 1) + ' (NOAA SWPC)' : 'aus (in Einstellungen aktivierbar)'}</span></div>`)
      + brett('s12', 'NÄCHSTE 24 STUNDEN', `<div class="ampel-streifen">${reihe.map(x => `<div class="ampel-std" title="${esc(x.a.gruende.join(', ') || 'ok')}"><div>${uhrzeit(x.s.zeit, m.tz)}</div><div class="l" style="background:${farbe(x.a.stufe)};box-shadow:0 0 .6rem ${farbe(x.a.stufe)}"></div><div>${windText(x.s.windKmh, 'ms')}</div></div>`).join('')}</div>`)
      + brett('s12', 'WICHTIG', `<div class="hinweis-box">Diese Ampel bewertet nur das Wetter. Luftrecht, Geo-Zonen und Flugverbotszonen (z. B. über die DFS/dipul-Karte), Kenntnisnachweis und Versicherung musst du selbst prüfen. Wind in Flughöhe stammt aus dem ICON-Modell (80/120 m).</div>`);
  }
}

function nachtSpannen(m, liste) {
  const sp = []; let a = null;
  liste.forEach((s, i) => { if (!s.tag && a == null) a = s.zeit.getTime() - 3600e3; if ((s.tag || i === liste.length - 1) && a != null) { sp.push([a, s.zeit.getTime()]); a = null; } });
  return sp;
}
function balkenDiagramm(liste, W, H, tz) {
  const R = rem(), l = R * 2.4, r = R * 2.4, o = R * 0.6, u = R * 1.7, n = liste.length, bw = (W - l - r) / n;
  const max = Math.max(1, ...liste.map(s => s.niederschlag || 0));
  const s = [];
  for (let i = 0; i <= 4; i++) { const v = max * i / 4, y = o + (1 - i / 4) * (H - o - u); s.push(`<line x1="${l}" x2="${W - r}" y1="${y}" y2="${y}" stroke="rgba(169,189,214,.12)"/><text x="${l - 4}" y="${y + 4}" text-anchor="end" font-size="${R * 0.58}" fill="#7088A8">${zahl(v, 1)}</text><text x="${W - r + 4}" y="${y + 4}" font-size="${R * 0.58}" fill="#7088A8">${i * 25}%</text>`); }
  liste.forEach((x, i) => {
    const h = (x.niederschlag || 0) / max * (H - o - u);
    s.push(`<rect x="${l + i * bw + bw * 0.15}" y="${H - u - h}" width="${bw * 0.7}" height="${h}" rx="2" fill="#6CC6FF" opacity=".85"/>`);
    if (i % 6 === 0) s.push(`<text x="${l + i * bw + bw / 2}" y="${H - R * 0.5}" text-anchor="middle" font-size="${R * 0.58}" fill="#7088A8">${uhrzeit(x.zeit, tz)}</text>`);
  });
  const pts = liste.map((x, i) => `${l + i * bw + bw / 2},${o + (1 - (x.regenWk ?? 0) / 100) * (H - o - u)}`).join(' ');
  s.push(`<polyline points="${pts}" fill="none" stroke="#FFC83D" stroke-width="${R * 0.1}"/>`);
  return `<svg class="diagramm" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${s.join('')}</svg>`;
}

// ---------- Warnungen ----------
export function oeffneWarnungen(m) {
  const w = m.warnungen || [];
  const inhalt = m.hinweise?.warnungen ? `<p class="klein">${esc(m.hinweise.warnungen)}.</p>`
    : !w.length ? `<p class="klein" style="font-size:1rem">Für ${esc(m.ort.name)} liegen derzeit keine amtlichen Warnungen des DWD vor.</p>`
      : w.map(x => `<div class="warnung" style="border-color:${x.farbe}"><div class="stufe" style="color:${x.farbe}">${esc(x.stufenName.toUpperCase())}</div><h3>${esc(x.ereignis)}</h3>
        <div class="zeit">${x.beginn ? tagKurz(x.beginn, m.tz) + ' ' + uhrzeit(x.beginn, m.tz) : ''} – ${x.ende ? tagKurz(x.ende, m.tz) + ' ' + uhrzeit(x.ende, m.tz) : 'bis auf Weiteres'} · ${esc(x.gebiet)}</div>
        <p><b>${esc(x.ueberschrift)}</b></p><p>${esc(x.text)}</p>${x.hinweis ? `<p class="klein">${esc(x.hinweis)}</p>` : ''}${x.parameter ? `<p class="klein">${esc(x.parameter)}</p>` : ''}</div>`).join('');
  overlay(`${kopf('Warnungen', m.ort.name)}<div class="fenster-inhalt">${inhalt}<p class="quellen-fuss" style="padding:.6rem 0 0">Quelle: Deutscher Wetterdienst, amtliche Warnungen (GeoServer dwd:Warnungen_Gemeinden), CC BY 4.0. Stand ${m.status?.warnungen?.stand ? uhrzeit(m.status.warnungen.stand, m.tz) : '–'}.</p></div>`, { schmal: true });
}
export { capeStufe, wetterSymbol };
