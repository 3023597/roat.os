// SVG-Diagramme: 48-Stunden-Verlauf, Ensemble-Band, Liniendiagramme, Horizont-Bahnen, Kompassrose, Mondphase.
import { wetterSymbol, windPfeil } from './symbole.js';
import { grad, zahl, uhrzeit, tagKurz, teile, tagSchluessel } from '../core/format.js';

export const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// Weiche Kurve (Catmull-Rom -> Bézier)
export function glattPfad(pts) {
  if (pts.length < 2) return '';
  let d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6], c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C${c1[0].toFixed(1)},${c1[1].toFixed(1)} ${c2[0].toFixed(1)},${c2[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;
  }
  return d;
}

// ---------- 48 Stunden ----------
export function diagramm48(stunden, { hoehe, tz, windEinheit = 'kmh', jetzt = new Date() }) {
  const R = rem();
  const sp = Math.round(R * 4.5), n = stunden.length, breite = sp * n + R * 2.4;
  const H = hoehe;
  const yZeit = R * 1.25, yIcon = R * 1.55, iconG = R * 2.9;
  const kurveOben = yIcon + iconG + R * 1.6, unten = H - R * 0.45;
  const yWind = unten - R * 0.2, yWindPfeil = unten - R * 1.45;
  const regenMax = unten - R * 2.25, regenH = R * 1.9;
  const kurveUnten = regenMax - regenH - R * 0.9;
  const temps = stunden.map(s => s.temp).filter(v => v != null);
  const tmin = Math.min(...temps), tmax = Math.max(...temps), span = Math.max(4, tmax - tmin);
  const x = i => R * 1.2 + i * sp + sp / 2;
  const y = t => kurveUnten - (t - tmin) / span * (kurveUnten - kurveOben);
  const rrMax = Math.max(2, ...stunden.map(s => s.niederschlag || 0));
  let teile_ = [];
  // Nachtschattierung
  let nachtStart = null;
  stunden.forEach((s, i) => {
    if (!s.tag && nachtStart == null) nachtStart = i;
    if ((s.tag || i === n - 1) && nachtStart != null) {
      const ende = s.tag ? i : i + 1;
      teile_.push(`<rect x="${x(nachtStart) - sp / 2}" y="0" width="${(ende - nachtStart) * sp}" height="${H}" fill="rgba(0,0,0,0.22)"/>`);
      nachtStart = null;
    }
  });
  // Tageswechsel
  stunden.forEach((s, i) => {
    if (i === 0) return;
    const k = tagSchluessel(new Date(s.zeit.getTime() - 1), tz), kv = tagSchluessel(new Date(stunden[i - 1].zeit.getTime() - 1), tz);
    if (teile(s.zeit, tz).h === 0) {
      const xx = x(i) - sp / 2;
      teile_.push(`<line x1="${xx}" y1="${R * 0.2}" x2="${xx}" y2="${H}" stroke="rgba(63,211,255,0.45)" stroke-dasharray="3 4"/>`);
    }
  });
  // Jetzt-Rahmen
  teile_.push(`<rect x="${x(0) - sp / 2 + 2}" y="2" width="${sp - 4}" height="${H - 4}" rx="${R * 0.8}" fill="rgba(63,211,255,0.08)" stroke="#3FD3FF" stroke-width="1.5"/>`);
  // Fläche + Kurve
  const pts = stunden.map((s, i) => [x(i), y(s.temp ?? tmin)]);
  const pfad = glattPfad(pts);
  teile_.push(`<defs><linearGradient id="fl48" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3FD3FF" stop-opacity=".35"/><stop offset="1" stop-color="#3FD3FF" stop-opacity="0"/></linearGradient></defs>`);
  teile_.push(`<path d="${pfad} L${pts[n - 1][0]},${kurveUnten + R * 0.8} L${pts[0][0]},${kurveUnten + R * 0.8} Z" fill="url(#fl48)"/>`);
  teile_.push(`<path d="${pfad}" fill="none" stroke="#3FD3FF" stroke-width="${R * 0.16}" stroke-linecap="round" style="filter:drop-shadow(0 0 4px rgba(63,211,255,.6))"/>`);
  stunden.forEach((s, i) => {
    const xi = x(i), ti = s.temp;
    const istJetzt = i === 0;
    const mitternacht = !istJetzt && teile(s.zeit, tz).h === 0;
    teile_.push(`<text x="${xi}" y="${yZeit}" text-anchor="middle" font-size="${R * 0.78}" font-weight="${mitternacht ? 700 : 600}" fill="${istJetzt || mitternacht ? '#3FD3FF' : '#A9BDD6'}">${istJetzt ? 'Jetzt' : mitternacht ? esc(tagKurz(s.zeit, tz)) : uhrzeit(s.zeit, tz)}</text>`);
    teile_.push(`<g transform="translate(${xi - iconG / 2},${yIcon})">${wetterSymbol(s.zustand.symbol).replace('<svg ', `<svg width="${iconG}" height="${iconG}" `)}</g>`);
    if (ti != null) {
      teile_.push(`<circle cx="${xi}" cy="${y(ti)}" r="${R * 0.2}" fill="#061226" stroke="#3FD3FF" stroke-width="${R * 0.12}"/>`);
      teile_.push(`<text x="${xi}" y="${y(ti) - R * 0.55}" text-anchor="middle" font-size="${R * 1.05}" font-weight="700" fill="#F2F7FF">${grad(ti)}</text>`);
    }
    const rr = s.niederschlag || 0;
    if (rr >= 0.05) {
      const bh = Math.max(2, Math.min(1, rr / rrMax) * regenH);
      teile_.push(`<rect x="${xi - sp * 0.28}" y="${regenMax - bh}" width="${sp * 0.56}" height="${bh}" rx="${R * 0.2}" fill="rgba(108,198,255,0.75)"/>`);
      teile_.push(`<text x="${xi}" y="${regenMax - bh - R * 0.25}" text-anchor="middle" font-size="${R * 0.62}" font-weight="600" fill="#6CC6FF">${zahl(rr, 1)}</text>`);
    }
    teile_.push(`<line x1="${xi - sp * 0.3}" y1="${regenMax + 0.5}" x2="${xi + sp * 0.3}" y2="${regenMax + 0.5}" stroke="rgba(108,198,255,0.25)"/>`);
    if (s.windKmh != null) {
      const pf = windPfeil(s.windRichtung).replace('<svg ', `<svg width="${R * 0.95}" height="${R * 0.95}" `).replace('currentColor', '#A9BDD6');
      teile_.push(`<g transform="translate(${xi - R * 0.48},${yWindPfeil - R * 0.6})">${pf}</g>`);
      const wv = windEinheit === 'ms' ? zahl(s.windKmh / 3.6, 0) : windEinheit === 'bft' ? String(beaufortSchnell(s.windKmh)) : windEinheit === 'kn' ? zahl(s.windKmh / 1.852, 0) : zahl(s.windKmh, 0);
      teile_.push(`<text x="${xi}" y="${yWind}" text-anchor="middle" font-size="${R * 0.64}" fill="#A9BDD6">${wv}</text>`);
    }
  });
  return `<svg class="diag-48" width="${breite}" height="${H}" viewBox="0 0 ${breite} ${H}">${teile_.join('')}</svg>`;
}
function beaufortSchnell(kmh) { const g = [1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118]; let b = 0; while (b < 12 && kmh >= g[b]) b++; return b; }

// ---------- Ensemble-Band (16 Tage) ----------
export function ensembleDiagramm(lang, { breite, hoehe, tz }) {
  const R = rem();
  const tage = lang.filter(t => t.ens);
  if (tage.length < 2) return `<div class="klein">Keine Ensemble-Daten verfügbar.</div>`;
  const W = breite, H = hoehe, l = R * 2.6, r = R * 0.8, o = R * 0.8, u = R * 2.6;
  const alle = tage.flatMap(t => [t.ens.max.p90, t.ens.min.p10, t.ens.max.p10, t.ens.min.p90]).filter(v => v != null);
  const vmin = Math.floor(Math.min(...alle) - 1), vmax = Math.ceil(Math.max(...alle) + 1);
  const x = i => l + i / (tage.length - 1) * (W - l - r);
  const y = v => o + (vmax - v) / (vmax - vmin) * (H - o - u);
  const band = (a, b) => { const oben = tage.map((t, i) => [x(i), y(a(t))]), unt = tage.map((t, i) => [x(i), y(b(t))]).reverse(); return glattPfad(oben) + ' L' + glattPfad(unt).slice(1) + ' Z'; };
  const s = [];
  const ab8 = tage.findIndex(t => t.nr >= 8);
  s.push(`<defs><pattern id="schraffur" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="rgba(63,211,255,0.13)" stroke-width="3"/></pattern></defs>`);
  if (ab8 > 0) {
    s.push(`<rect x="${x(ab8) - (x(1) - x(0)) / 2}" y="${o}" width="${W - r - x(ab8) + (x(1) - x(0)) / 2}" height="${H - o - u}" fill="url(#schraffur)"/>`);
    s.push(`<text x="${x(ab8) - (x(1) - x(0)) / 2 + R * 0.4}" y="${o + R * 0.9}" font-size="${R * 0.62}" font-weight="700" letter-spacing="2" fill="#3FD3FF">UNSICHER</text>`);
  }
  for (let v = Math.ceil(vmin / 2) * 2; v <= vmax; v += vmax - vmin > 16 ? 4 : 2) {
    s.push(`<line x1="${l}" x2="${W - r}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(169,189,214,0.12)"/>`);
    s.push(`<text x="${l - R * 0.4}" y="${y(v) + R * 0.25}" text-anchor="end" font-size="${R * 0.62}" fill="#7088A8">${grad(v)}</text>`);
  }
  s.push(`<path d="${band(t => t.ens.max.p90, t => t.ens.max.p10)}" fill="rgba(63,211,255,0.28)" stroke="rgba(63,211,255,0.5)" stroke-width="1"/>`);
  s.push(`<path d="${band(t => t.ens.min.p90, t => t.ens.min.p10)}" fill="rgba(200,212,228,0.22)" stroke="rgba(200,212,228,0.45)" stroke-width="1"/>`);
  const linie = (f, farbe, gestr) => {
    const p1 = tage.map((t, i) => [x(i), y(f(t))]);
    if (ab8 > 0) {
      s.push(`<path d="${glattPfad(p1.slice(0, ab8 + 1))}" fill="none" stroke="${farbe}" stroke-width="${R * 0.14}"/>`);
      s.push(`<path d="${glattPfad(p1.slice(ab8))}" fill="none" stroke="${farbe}" stroke-width="${R * 0.12}" stroke-dasharray="${gestr}"/>`);
    } else s.push(`<path d="${glattPfad(p1)}" fill="none" stroke="${farbe}" stroke-width="${R * 0.14}"/>`);
  };
  linie(t => t.ens.max.p50, '#3FD3FF', '6 5'); linie(t => t.ens.min.p50, '#DCE6F3', '6 5');
  tage.forEach((t, i) => {
    if (i % (tage.length > 12 ? 2 : 1) === 0 || i === tage.length - 1)
      s.push(`<text x="${x(i)}" y="${H - u + R * 1.1}" text-anchor="middle" font-size="${R * 0.62}" font-weight="600" fill="${t.nr >= 8 ? '#3FD3FF' : '#A9BDD6'}">${esc(tagKurz(t.datum, tz).split(' ')[0].toUpperCase())}</text><text x="${x(i)}" y="${H - u + R * 1.95}" text-anchor="middle" font-size="${R * 0.55}" fill="#7088A8">${esc(tagKurz(t.datum, tz).split(' ')[1])}</text>`);
  });
  return `<svg class="diagramm" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${s.join('')}</svg>`;
}

// ---------- Allgemeines Liniendiagramm ----------
// reihen: [{ name, farbe, werte:[{zeit, v}], flaeche?, gestrichelt? }]
export function linienDiagramm(reihen, { breite, hoehe, tz, einheit = '', min = null, max = null, nacht = null, schritt = 6 }) {
  const R = rem(), W = breite, H = hoehe, l = R * 2.8, r = R * 0.6, o = R * 0.7, u = R * 1.8;
  const alle = reihen.flatMap(s => s.werte.map(p => p.v)).filter(v => v != null);
  if (!alle.length) return '<div class="klein">Keine Daten.</div>';
  const vmin = min ?? Math.floor(Math.min(...alle)), vmax = max ?? Math.ceil(Math.max(...alle, vmin + 1));
  const t0 = reihen[0].werte[0].zeit.getTime(), t1 = reihen[0].werte[reihen[0].werte.length - 1].zeit.getTime();
  const x = t => l + (t - t0) / (t1 - t0 || 1) * (W - l - r), y = v => o + (vmax - v) / (vmax - vmin || 1) * (H - o - u);
  const s = [];
  if (nacht) for (const [a, b] of nacht) s.push(`<rect x="${x(Math.max(t0, a))}" y="${o}" width="${Math.max(0, x(Math.min(t1, b)) - x(Math.max(t0, a)))}" height="${H - o - u}" fill="rgba(0,0,0,0.2)"/>`);
  const tick = (vmax - vmin) / 4;
  for (let i = 0; i <= 4; i++) { const v = vmin + tick * i; s.push(`<line x1="${l}" x2="${W - r}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(169,189,214,0.12)"/><text x="${l - R * 0.35}" y="${y(v) + R * 0.25}" text-anchor="end" font-size="${R * 0.6}" fill="#7088A8">${zahl(v, Math.abs(tick) < 1 ? 1 : 0)}${einheit}</text>`); }
  const p0 = reihen[0].werte;
  p0.forEach((p, i) => { if (i % schritt === 0) s.push(`<text x="${x(p.zeit.getTime())}" y="${H - R * 0.5}" text-anchor="middle" font-size="${R * 0.6}" fill="#7088A8">${teile(p.zeit, tz).h === 0 ? esc(tagKurz(p.zeit, tz)) : uhrzeit(p.zeit, tz)}</text>`); });
  for (const rh of reihen) {
    const pts = rh.werte.filter(p => p.v != null).map(p => [x(p.zeit.getTime()), y(p.v)]);
    if (pts.length < 2) continue;
    const d = glattPfad(pts);
    if (rh.flaeche) s.push(`<path d="${d} L${pts[pts.length - 1][0]},${y(vmin)} L${pts[0][0]},${y(vmin)} Z" fill="${rh.farbe}" opacity="0.16"/>`);
    s.push(`<path d="${d}" fill="none" stroke="${rh.farbe}" stroke-width="${R * 0.13}" ${rh.gestrichelt ? 'stroke-dasharray="6 5"' : ''}/>`);
  }
  const jetztX = x(Date.now());
  if (jetztX > l && jetztX < W - r) s.push(`<line x1="${jetztX}" x2="${jetztX}" y1="${o}" y2="${H - u}" stroke="#3FD3FF" stroke-dasharray="2 3"/>`);
  return `<svg class="diagramm" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${s.join('')}</svg>`;
}

// ---------- Horizont: Bahnen von Sonne und Mond ----------
export function horizontDiagramm(bahnen, { breite, hoehe, tz }) {
  const R = rem(), W = breite, H = hoehe, l = R * 2.2, r = R * 0.6, o = R * 0.8, u = R * 1.8;
  const t0 = bahnen.sonne[0].t.getTime(), t1 = bahnen.sonne[bahnen.sonne.length - 1].t.getTime();
  const x = t => l + (t - t0) / (t1 - t0) * (W - l - r), y = v => o + (70 - v) / 100 * (H - o - u) / 1;
  const s = [];
  s.push(`<rect x="${l}" y="${y(0)}" width="${W - l - r}" height="${H - u - y(0)}" fill="rgba(0,0,0,0.25)"/>`);
  for (const v of [-30, 0, 30, 60]) s.push(`<line x1="${l}" x2="${W - r}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(169,189,214,${v === 0 ? 0.5 : 0.12})"/><text x="${l - R * 0.3}" y="${y(v) + R * 0.22}" text-anchor="end" font-size="${R * 0.58}" fill="#7088A8">${v}°</text>`);
  for (let h = 0; h <= 24; h += 3) { const t = t0 + h * 3600e3; s.push(`<text x="${x(t)}" y="${H - R * 0.5}" text-anchor="middle" font-size="${R * 0.58}" fill="#7088A8">${String(h % 24).padStart(2, '0')}</text>`); }
  const pf = arr => glattPfad(arr.map(p => [x(p.t.getTime()), y(Math.max(-30, p.hoehe))]));
  s.push(`<path d="${pf(bahnen.sonne)}" fill="none" stroke="#FFC83D" stroke-width="${R * 0.16}"/>`);
  s.push(`<path d="${pf(bahnen.mond)}" fill="none" stroke="#DCE6F3" stroke-width="${R * 0.12}" stroke-dasharray="5 4"/>`);
  const jetzt = Date.now();
  if (jetzt > t0 && jetzt < t1) {
    const i = Math.round((jetzt - t0) / (t1 - t0) * (bahnen.sonne.length - 1));
    s.push(`<circle cx="${x(jetzt)}" cy="${y(Math.max(-30, bahnen.sonne[i].hoehe))}" r="${R * 0.38}" fill="#FFC83D" style="filter:drop-shadow(0 0 6px #FFC83D)"/>`);
    s.push(`<circle cx="${x(jetzt)}" cy="${y(Math.max(-30, bahnen.mond[i].hoehe))}" r="${R * 0.3}" fill="#EEF3FA"/>`);
  }
  s.push(`<text x="${W - r}" y="${y(0) - R * 0.3}" text-anchor="end" font-size="${R * 0.58}" fill="#A9BDD6">Horizont</text>`);
  return `<svg class="diagramm" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${s.join('')}</svg>`;
}

export function kompassRose(richtung, kmh, groesse) {
  const R = groesse / 2, c = R;
  const s = [`<circle cx="${c}" cy="${c}" r="${R - 2}" fill="rgba(0,0,0,0.2)" stroke="rgba(63,211,255,0.4)"/>`];
  for (let a = 0; a < 360; a += 15) { const rr = a % 90 === 0 ? 0.8 : a % 45 === 0 ? 0.86 : 0.9, rad = (a - 90) * Math.PI / 180; s.push(`<line x1="${c + Math.cos(rad) * R * rr}" y1="${c + Math.sin(rad) * R * rr}" x2="${c + Math.cos(rad) * R * 0.95}" y2="${c + Math.sin(rad) * R * 0.95}" stroke="rgba(169,189,214,${a % 90 ? 0.4 : 0.9})" stroke-width="${a % 90 ? 1 : 2}"/>`); }
  [['N', 0], ['O', 90], ['S', 180], ['W', 270]].forEach(([n, a]) => { const rad = (a - 90) * Math.PI / 180; s.push(`<text x="${c + Math.cos(rad) * R * 0.66}" y="${c + Math.sin(rad) * R * 0.66 + R * 0.07}" text-anchor="middle" font-size="${R * 0.16}" font-weight="700" fill="${n === 'N' ? '#3FD3FF' : '#A9BDD6'}">${n}</text>`); });
  if (richtung != null) s.push(`<g transform="rotate(${richtung + 180} ${c} ${c})"><path d="M${c},${c - R * 0.55} L${c + R * 0.1},${c + R * 0.1} L${c},${c + R * 0.02} L${c - R * 0.1},${c + R * 0.1} Z" fill="#3FD3FF" style="filter:drop-shadow(0 0 6px rgba(63,211,255,.7))"/></g>`);
  s.push(`<text x="${c}" y="${c + R * 0.42}" text-anchor="middle" font-size="${R * 0.2}" font-weight="800" fill="#F2F7FF">${kmh == null ? '–' : zahl(kmh, 0)}</text><text x="${c}" y="${c + R * 0.58}" text-anchor="middle" font-size="${R * 0.1}" fill="#A9BDD6">km/h</text>`);
  return `<svg viewBox="0 0 ${groesse} ${groesse}" width="${groesse}" height="${groesse}">${s.join('')}</svg>`;
}

export function mondGrafik(phase, groesse) {
  const r = groesse / 2 - 4, c = groesse / 2, p = ((phase % 1) + 1) % 1, k = Math.cos(p * 2 * Math.PI);
  const rx = Math.abs(k) * r;
  const hell = p <= 0.5
    ? `M${c},${c - r} A${r},${r} 0 0 1 ${c},${c + r} A${rx},${r} 0 0 ${k > 0 ? 0 : 1} ${c},${c - r} Z`
    : `M${c},${c - r} A${r},${r} 0 0 0 ${c},${c + r} A${rx},${r} 0 0 ${k > 0 ? 1 : 0} ${c},${c - r} Z`;
  return `<svg viewBox="0 0 ${groesse} ${groesse}" width="${groesse}" height="${groesse}"><defs><radialGradient id="mg" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#C9D4E6"/></radialGradient></defs>
  <circle cx="${c}" cy="${c}" r="${r + 3}" fill="rgba(220,235,255,0.08)"/><circle cx="${c}" cy="${c}" r="${r}" fill="#1B2A44"/><path d="${hell}" fill="url(#mg)" style="filter:drop-shadow(0 0 10px rgba(220,235,255,.5))"/></svg>`;
}
