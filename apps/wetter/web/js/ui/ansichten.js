// Inhalte der unteren Karte: 48 STD · 3 TAGE · 7 TAGE · 16 TAGE · RADAR
import { wetterSymbol, sym } from './symbole.js';
import { diagramm48, ensembleDiagramm, rem } from './diagramme.js';
import { grad, zahl, uhrzeit, tagKurz, wochentag, datumKurz, mm, teile, tagSchluessel, windText } from '../core/format.js';
import { radarLegende } from './karte.js';

const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const tagName = (d, tz, jetzt) => {
  const k = tagSchluessel(d, tz), h = tagSchluessel(jetzt, tz), m = tagSchluessel(new Date(jetzt.getTime() + 86400e3), tz);
  return k === h ? 'HEUTE' : k === m ? 'MORGEN' : tagKurz(d, tz).toUpperCase();
};

export function fusszeileSetzen(html) { const f = document.getElementById('unten-fuss'); if (f) f.innerHTML = html || ''; }

// Waagerechtes Ziehen mit der Maus + Mausrad
export function scrollbarMachen(el) {
  let x0 = null, s0 = 0, bewegt = false;
  el.addEventListener('pointerdown', e => { if (e.button !== 0) return; x0 = e.clientX; s0 = el.scrollLeft; bewegt = false; el.setPointerCapture(e.pointerId); });
  el.addEventListener('pointermove', e => { if (x0 == null) return; const d = e.clientX - x0; if (Math.abs(d) > 3) { bewegt = true; el.classList.add('ziehen'); } el.scrollLeft = s0 - d; });
  const ende = () => { x0 = null; el.classList.remove('ziehen'); };
  el.addEventListener('pointerup', ende); el.addEventListener('pointercancel', ende);
  el.addEventListener('wheel', e => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { el.scrollLeft += e.deltaY; e.preventDefault(); } }, { passive: false });
  el.addEventListener('click', e => { if (bewegt) { e.stopPropagation(); e.preventDefault(); } }, true);
}

// ---------- 48 STD ----------
export function zeige48(box, m, einst) {
  const jetzt = m.erstellt;
  const ab = m.stunden.findIndex(s => s.zeit > new Date(jetzt.getTime() - 3600e3) && s.zeit >= new Date(Math.floor(jetzt.getTime() / 3600e3) * 3600e3));
  const liste = m.stunden.slice(Math.max(0, ab), Math.max(0, ab) + 49);
  if (liste.length && m.jetzt.temp != null) liste[0] = { ...liste[0], temp: m.jetzt.temp, zustand: m.jetzt.zustand, windKmh: m.jetzt.windKmh ?? liste[0].windKmh, windRichtung: m.jetzt.windRichtung ?? liste[0].windRichtung, niederschlag: m.jetzt.niederschlag ?? liste[0].niederschlag };
  const trocken = liste.every(s => (s.niederschlag || 0) < 0.1);
  const legende = trocken ? '48 STUNDEN TROCKEN' : '<span style="color:#6CC6FF">■</span> REGEN MM/H · WIND ' + ({ ms: 'M/S', bft: 'BFT', kn: 'KN' }[einst.wind] || 'KM/H');
  if (einst.stunden === 'verlauf') {
    const hoehe = Math.max(rem() * 11, box.clientHeight - rem() * 0.4);
    box.innerHTML = `<div class="scroll-x">${diagramm48(liste, { hoehe, tz: m.tz, windEinheit: einst.wind, jetzt })}</div>`;
  } else {
    // Große Stundenkarten: „Jetzt“ hervorgehoben, sonst Wochentag + Uhrzeit, Symbol, Temperatur, Niederschlag mm/h
    box.innerHTML = `<div class="scroll-x std-reihe">${liste.map((s, i) => {
      const rr = s.niederschlag || 0, nass = rr >= 0.05;
      const neuerTag = i > 0 && teile(s.zeit, m.tz).h === 0;
      const zeit = i === 0 ? 'Jetzt' : `${wochentag(s.zeit, m.tz)} ${uhrzeit(s.zeit, m.tz)}`;
      const wk = s.regenWk != null && s.regenWk >= 10 ? `<span class="wk">${Math.round(s.regenWk)} %</span>` : '';
      return `<div class="std${i === 0 ? ' jetzt' : ''}${s.tag === false ? ' nacht' : ''}${neuerTag ? ' tageswechsel' : ''}" data-quelle="${esc(`${tagKurz(s.zeit, m.tz)} ${uhrzeit(s.zeit, m.tz)} Uhr · ${s.zustand?.text || ''} · Wind ${windText(s.windKmh, einst.wind)}`)}">
        <div class="z">${zeit}</div>${wetterSymbol(s.zustand?.symbol || 'wolke')}<div class="t">${grad(s.temp)}</div>
        <div class="r${nass ? '' : ' leer'}">${nass ? zahl(rr, rr < 10 ? 1 : 0) : '0'} mm/h</div>${wk}</div>`;
    }).join('')}</div>`;
  }
  fusszeileSetzen(legende);
  const sx = box.querySelector('.scroll-x');
  scrollbarMachen(sx);
  sx.dataset.quelle = m.quellen.stunden;
}

// ---------- 3 TAGE ----------
export function zeige3(box, m) {
  const tage = m.tage.slice(0, 3);
  const abschnitt = (a, name) => !a ? `<div class="abschnitt vorbei"><span class="an">${name}</span></div>` : `
    <div class="abschnitt ${a.vorbei ? 'vorbei' : ''}" data-quelle="${esc(name)}: ${esc(a.zustand.text)}">
      <span class="an">${name}</span>${wetterSymbol(a.zustand.symbol)}
      <span class="tw">${grad(a.min)} / ${grad(a.max)}</span><span class="rr ${a.regen < 0.1 ? 'trocken' : ''}">${a.regen < 0.1 ? 'trocken' : mm(a.regen)}</span></div>`;
  box.innerHTML = `<div class="drei-tage">${tage.map(t => `
    <div class="tag-karte">
      <div class="kopf"><span class="name">${tagName(t.datum, m.tz, m.erstellt)}</span><span class="hl"><span class="h">${grad(t.max)}</span> / ${grad(t.min)}</span></div>
      <div class="info">SONNE ${uhrzeit(t.sonnenaufgang, m.tz)}–${uhrzeit(t.sonnenuntergang, m.tz)} · REGEN ${Math.round(t.regenWk)} % · ${mm(t.regenSumme).toUpperCase()}</div>
      <div class="abschnitte">${abschnitt(t.abschnitte.nacht, 'NACHT')}${abschnitt(t.abschnitte.morgen, 'MORGEN')}${abschnitt(t.abschnitte.mittag, 'MITTAG')}${abschnitt(t.abschnitte.abend, 'ABEND')}</div>
    </div>`).join('')}</div>`;
}

// ---------- 7 TAGE ----------
export function temperaturFarbe(t) {
  const stops = [[-15, [120, 140, 255]], [-5, [100, 180, 255]], [0, [63, 211, 255]], [8, [80, 230, 190]], [15, [180, 230, 90]], [22, [255, 200, 61]], [28, [255, 140, 60]], [35, [255, 70, 70]]];
  let i = 0; while (i < stops.length - 1 && t > stops[i + 1][0]) i++;
  const [a, ca] = stops[i], [b, cb] = stops[Math.min(i + 1, stops.length - 1)];
  const f = b === a ? 0 : Math.max(0, Math.min(1, (t - a) / (b - a)));
  return `rgb(${ca.map((c, k) => Math.round(c + (cb[k] - c) * f)).join(',')})`;
}
export function zeige7(box, m, offen = new Set()) {
  const tage = m.tage.slice(0, 7);
  const gmin = Math.min(...tage.map(t => t.min)), gmax = Math.max(...tage.map(t => t.max)), sp = Math.max(1, gmax - gmin);
  const pos = v => ((v - gmin) / sp * 100).toFixed(1);
  box.innerHTML = `<div class="scroll-y"><div class="sieben">${tage.map((t, i) => {
    const heute = i === 0;
    const punkt = heute && m.jetzt.temp != null ? `<span class="balken-punkt" style="left:${pos(Math.min(t.max, Math.max(t.min, m.jetzt.temp)))}%"></span>` : '';
    const streifen = offen.has(t.schluessel) ? `<div class="drei-streifen">${t.dreiStd.map(s => `<div><span class="u">${String(teile(s.zeit, m.tz).h).padStart(2, '0')}</span>${wetterSymbol(s.zustand.symbol)}<span class="t">${grad(s.temp)}</span><span class="m ${s.regen < 0.1 ? 'trocken' : ''}">${s.regen < 0.1 ? '–' : zahl(s.regen, 1) + ' mm'}</span></div>`).join('')}</div>` : '';
    return `<div class="tagzeile ${offen.has(t.schluessel) ? 'offen' : ''}" data-tag="${t.schluessel}" data-quelle="${esc(t.zustand.text)} · Quelle: DWD ${t.quelle}">
      <div><div class="tn">${heute ? 'Heute' : wochentag(t.datum, m.tz)}</div><div class="td">${datumKurz(t.datum, m.tz)}</div></div>
      ${wetterSymbol(t.zustand.symbol, 'ws')}
      <div class="rw ${t.regenSumme < 0.1 ? 'trocken' : ''}">${Math.round(t.regenWk)} %<br>${mm(t.regenSumme)}</div>
      <div class="tmin">${grad(t.min)}</div>
      <div class="balken-bahn"><span class="balken" style="left:${pos(t.min)}%;width:${(pos(t.max) - pos(t.min)).toFixed(1)}%;background:linear-gradient(90deg,${temperaturFarbe(t.min)},${temperaturFarbe(t.max)})"></span>${punkt}</div>
      <div class="tmax">${grad(t.max)}</div>${sym('pfeilRunter', 'auf')}</div>${streifen}`;
  }).join('')}</div></div>`;
  box.querySelectorAll('.tagzeile').forEach(z => z.addEventListener('click', () => {
    const k = Number(z.dataset.tag); offen.has(k) ? offen.delete(k) : offen.add(k);
    const st = box.querySelector('.scroll-y').scrollTop; zeige7(box, m, offen); box.querySelector('.scroll-y').scrollTop = st;
  }));
}

// ---------- 16 TAGE ----------
export function zeige16(box, m) {
  const ens = m.lang.filter(t => t.ens);
  const laeufe = Math.max(0, ...ens.map(t => t.ens.laeufe));
  box.innerHTML = `<div class="sechzehn"><div class="ens-diagramm">
      <p class="ens-erkl">Statt einer Zahl zeigen wir, was die ${laeufe || 82} Modellläufe gemeinsam für wahrscheinlich halten: das Band reicht vom 10. bis zum 90. Perzentil, die Linie ist der Median. Ab Tag 8 nur noch Spanne.</p>
      <div class="ens-plot" style="flex:1;min-height:0;overflow:hidden"></div>
      <div class="legende-zeile"><span><i style="background:rgba(63,211,255,.5)"></i>Höchstwert</span><span><i style="background:rgba(200,212,228,.45)"></i>Tiefstwert</span><span>— Median</span><span style="color:#3FD3FF">▨ UNSICHER (ab Tag 8)</span></div>
    </div><div class="ens-liste">${m.lang.map((t, i) => zeile16(t, i, m)).join('')}</div></div>`;
  const plot = box.querySelector('.ens-plot');
  let letzt = '';
  const male = () => { const k = plot.clientWidth + 'x' + plot.clientHeight; if (k === letzt || !plot.isConnected) return; letzt = k; plot.innerHTML = ensembleDiagramm(m.lang, { breite: plot.clientWidth, hoehe: Math.max(rem() * 8, plot.clientHeight), tz: m.tz }); };
  new ResizeObserver(male).observe(plot);
  box.querySelector('.ens-diagramm').dataset.quelle = m.quellen.ensemble || 'Ensemble nicht verfügbar';
}
function zeile16(t, i, m) {
  const name = i === 0 ? 'Heute' : wochentag(t.datum, m.tz) + ' ' + datumKurz(t.datum, m.tz);
  const e = t.ens, verl = e ? `<span class="verl v${e.verl.stufe}"><span class="pk">${e.verl.punkte}</span>${e.verl.text}</span>` : '';
  if (t.nr <= 7 && t.dwd) {
    const sp = e ? `Spanne ${Math.round(e.max.p10)}–${Math.round(e.max.p90)}°` : '';
    return `<div class="ens-zeile" data-quelle="Hauptzahl: DWD (MOSMIX/ICON) · Spanne: Ensemble ECMWF+GEFS"><div class="tg">${name}<small class="nr">Tag ${t.nr}</small></div>
      <div><span class="hw">${grad(t.dwd.min)} / ${grad(t.dwd.max)}</span><div class="sp">${sp} · ${Math.round(e?.regenWk ?? t.dwd.regenWk)} % Regen</div></div>${verl}</div>`;
  }
  if (!e) return '';
  return `<div class="ens-zeile ${e.verl.stufe === 1 ? 'unsicher' : ''}" data-quelle="Ensemble ECMWF ENS + NCEP GEFS (${e.laeufe} Läufe) – kein DWD-Produkt">
    <div class="tg">${name}<small class="nr">Tag ${t.nr}</small></div>
    <div><span class="hw">${Math.round(e.max.p10)} bis ${Math.round(e.max.p90)}°</span><div class="sp">Nachts ${grad(e.min.p10).replace('°', '')} bis ${grad(e.min.p90)} · ${e.regenWk} % Regen</div></div>${verl}</div>`;
}

// ---------- RADAR ----------
export function zeigeRadar(box, karte, m, hinweis) {
  box.innerHTML = `<div class="radar-steuerung">
    <button class="play" title="Abspielen/Anhalten (Leertaste)">${sym('play')}</button>
    <div class="radar-zeit"><span class="uhr">–:–</span><span class="art">LADE RADAR …</span><span class="bild"></span></div>
    <div class="zeitleiste-box"><div class="zeitleiste"></div><div class="radar-legende">${radarLegende().replace(/<div class="titel">.*?<\/div>/, '<b style="letter-spacing:.12em">mm/h</b>')}<span style="margin-left:auto">${hinweis ? esc(hinweis) : '© OpenStreetMap-Mitwirkende · Radar: DWD (RV)'}</span></div></div></div>`;
  const leiste = box.querySelector('.zeitleiste');
  const zeichneLeiste = () => {
    const fr = karte.radarFrames; if (!fr.length) return;
    leiste.innerHTML = fr.map((f, i) => `<span class="strich ${f.vorlauf > 0 ? 'zukunft' : ''} ${i === karte.radarIndex ? 'aktiv' : ''}" style="left:${(i / (fr.length - 1) * 100).toFixed(2)}%;${f.url ? '' : 'opacity:.25'}"></span>`).join('')
      + `<span class="beschr" style="left:0">−90 MIN</span><span class="jetzt-marke" style="left:${(fr.findIndex(f => f.vorlauf === 0) / (fr.length - 1) * 100).toFixed(2)}%">JETZT</span><span class="beschr" style="right:0">+2 STD</span>`;
  };
  const setze = e => { const r = leiste.getBoundingClientRect(); const i = Math.round((e.clientX - r.left) / r.width * (karte.radarFrames.length - 1)); karte.zeigeRadarBild(Math.max(0, Math.min(karte.radarFrames.length - 1, i))); };
  let ziehen = false;
  leiste.addEventListener('pointerdown', e => { ziehen = true; leiste.setPointerCapture(e.pointerId); setze(e); stop(); });
  leiste.addEventListener('pointermove', e => { if (ziehen) setze(e); });
  leiste.addEventListener('pointerup', () => { ziehen = false; });
  let timer = null;
  const playBtn = box.querySelector('.play');
  const stop = () => { clearInterval(timer); timer = null; playBtn.innerHTML = sym('play'); };
  const start = () => { stop(); playBtn.innerHTML = sym('pause'); timer = setInterval(() => karte.zeigeRadarBild(karte.radarIndex + 1), 650); };
  playBtn.addEventListener('click', () => timer ? stop() : start());
  box._umschalten = () => timer ? stop() : start();
  box._stop = stop;
  karte.onRadarZeit = (f, i, n) => {
    if (!f) return;
    box.querySelector('.uhr').textContent = uhrzeit(f.zeit, m.tz);
    const art = box.querySelector('.art');
    art.textContent = f.vorlauf === 0 ? 'JETZT · ANALYSE' : f.vorlauf > 0 ? `VORHERSAGE · IN ${f.vorlauf} MIN` : `VOR ${-f.vorlauf} MIN`;
    art.classList.toggle('zukunft', f.vorlauf > 0);
    box.querySelector('.bild').textContent = `BILD ${i + 1}/${n}${f.url ? '' : ' · NICHT VERFÜGBAR'}`;
    zeichneLeiste();
  };
  if (hinweis) { // Ort außerhalb des DWD-Radargebiets: ruhiger Hinweis statt Ladeversuch
    box.querySelector('.uhr').textContent = uhrzeit(m.erstellt, m.tz);
    box.querySelector('.art').textContent = 'KEIN DWD-RADAR FÜR DIESEN ORT';
    box.querySelector('.bild').textContent = 'Radar gibt es für Deutschland und Randgebiete';
    playBtn.disabled = true; playBtn.style.opacity = 0.35;
    return { stop };
  }
  karte.setzeRadarModus(true);
  karte.ladeRadar().then(() => { zeichneLeiste(); karte.zeigeRadarBild(karte.radarIndex); }).catch(e => {
    box.querySelector('.art').textContent = 'RADAR NICHT VERFÜGBAR'; box.querySelector('.bild').textContent = String(e.message || e).slice(0, 80);
  });
  return { stop };
}
