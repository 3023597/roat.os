// Vektorsymbole: Liniensymbole (UI, Cyan) und plastische Wettersymbole. Alles SVG – gestochen scharf in jeder Skalierung.

// Gemeinsame Verläufe/Filter einmal im Dokument
export function symbolDefs() {
  if (document.getElementById('rw-defs')) return;
  const d = document.createElement('div');
  d.innerHTML = `<svg id="rw-defs" width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
  <radialGradient id="g-sonne" cx="40%" cy="38%" r="65%"><stop offset="0" stop-color="#FFF3B0"/><stop offset=".45" stop-color="#FFD54A"/><stop offset="1" stop-color="#FF9F1C"/></radialGradient>
  <radialGradient id="g-sonne-glow" cx="50%" cy="50%" r="50%"><stop offset=".55" stop-color="#FFC83D" stop-opacity=".55"/><stop offset="1" stop-color="#FFC83D" stop-opacity="0"/></radialGradient>
  <radialGradient id="g-mond" cx="38%" cy="35%" r="70%"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".6" stop-color="#E3EAF5"/><stop offset="1" stop-color="#AEBBD0"/></radialGradient>
  <linearGradient id="g-wolke" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".55" stop-color="#E4ECF7"/><stop offset="1" stop-color="#AFC0D8"/></linearGradient>
  <linearGradient id="g-wolke-dunkel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D6E0EE"/><stop offset=".6" stop-color="#9DAFC8"/><stop offset="1" stop-color="#6F829F"/></linearGradient>
  <linearGradient id="g-tropfen" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#A9E4FF"/><stop offset="1" stop-color="#2E9BEA"/></linearGradient>
  <linearGradient id="g-blitz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF1A6"/><stop offset="1" stop-color="#FFB300"/></linearGradient>
  <filter id="f-schatten" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="0" dy="2.2" stdDeviation="2.2" flood-color="#000" flood-opacity=".32"/></filter>
  </defs></svg>`;
  document.body.appendChild(d.firstElementChild);
}

const wolkePfad = (x, y, s) => { // Wolke mit Ursprung links unten, Breite ~ 56*s
  const p = (a, b) => `${(x + a * s).toFixed(2)},${(y + b * s).toFixed(2)}`;
  return `M${p(8, 0)} C${p(0, 0)} ${p(-1, -13)} ${p(9, -15)} C${p(10, -27)} ${p(27, -32)} ${p(34, -21)} C${p(42, -27)} ${p(55, -21)} ${p(52, -10)} C${p(60, -8)} ${p(59, 0)} ${p(50, 0)} Z`;
};
const sonne = (cx, cy, r, strahlen = true) => `<circle cx="${cx}" cy="${cy}" r="${r * 1.75}" fill="url(#g-sonne-glow)"/>
  ${strahlen ? Array.from({ length: 8 }, (_, i) => { const a = i * Math.PI / 4; const x1 = cx + Math.cos(a) * r * 1.3, y1 = cy + Math.sin(a) * r * 1.3, x2 = cx + Math.cos(a) * r * 1.62, y2 = cy + Math.sin(a) * r * 1.62; return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="#FFC83D" stroke-width="${(r * 0.16).toFixed(1)}" stroke-linecap="round"/>`; }).join('') : ''}
  <circle cx="${cx}" cy="${cy}" r="${r}" fill="url(#g-sonne)"/>`;
const mond = (cx, cy, r) => `<path d="M${cx + r * 0.35},${cy - r} A${r},${r} 0 1 0 ${cx + r},${cy + r * 0.45} A${r * 0.8},${r * 0.8} 0 1 1 ${cx + r * 0.35},${cy - r} Z" fill="url(#g-mond)"/>`;
const wolke = (x, y, s, dunkel = false) => `<path d="${wolkePfad(x, y, s)}" fill="url(#${dunkel ? 'g-wolke-dunkel' : 'g-wolke'})" filter="url(#f-schatten)"/>`;
const tropfen = (x, y, s = 1) => `<path d="M${x},${y} c${-2.6 * s},${4 * s} ${-3.6 * s},${5.8 * s} ${-3.6 * s},${7.4 * s} a${3.6 * s},${3.6 * s} 0 0 0 ${7.2 * s},0 c0,${-1.6 * s} ${-1 * s},${-3.4 * s} ${-3.6 * s},${-7.4 * s}z" fill="url(#g-tropfen)"/>`;
const flocke = (x, y, s = 1) => `<g stroke="#EAF6FF" stroke-width="${1.6 * s}" stroke-linecap="round">${[0, 60, 120].map(a => { const r = a * Math.PI / 180; return `<line x1="${(x - Math.cos(r) * 4.2 * s).toFixed(1)}" y1="${(y - Math.sin(r) * 4.2 * s).toFixed(1)}" x2="${(x + Math.cos(r) * 4.2 * s).toFixed(1)}" y2="${(y + Math.sin(r) * 4.2 * s).toFixed(1)}"/>`; }).join('')}</g>`;
const nebelStreifen = (y0, n = 3) => Array.from({ length: n }, (_, i) => `<rect x="${12 + (i % 2) * 6}" y="${y0 + i * 7}" width="${64 - (i % 2) * 12}" height="3.6" rx="1.8" fill="#DCE6F3" opacity="${0.95 - i * 0.18}"/>`).join('');

// Plastisches Wettersymbol (viewBox 0 0 88 88)
export function wetterSymbol(name, klasse = '') {
  let inhalt = '';
  switch (name) {
    case 'sonne': inhalt = sonne(44, 44, 17); break;
    case 'mond': inhalt = mond(42, 44, 19) + '<circle cx="66" cy="24" r="1.4" fill="#fff"/><circle cx="72" cy="40" r="1" fill="#fff" opacity=".8"/><circle cx="20" cy="22" r="1.1" fill="#fff" opacity=".7"/>'; break;
    case 'sonne-wolke': inhalt = sonne(54, 32, 13) + wolke(14, 70, 0.95); break;
    case 'mond-wolke': inhalt = mond(56, 30, 13) + wolke(14, 70, 0.95); break;
    case 'wolken': inhalt = wolke(26, 52, 0.7, true) + wolke(12, 72, 0.95); break;
    case 'wolke': inhalt = wolke(12, 66, 1.12); break;
    case 'nebel': inhalt = wolke(16, 48, 0.95) + nebelStreifen(55, 3); break;
    case 'niesel': inhalt = wolke(12, 56, 1.1) + [24, 40, 56].map((x, i) => tropfen(x, 62 + (i % 2) * 6, 0.65)).join(''); break;
    case 'regen': inhalt = wolke(12, 54, 1.1, true) + [26, 44, 62].map((x, i) => tropfen(x, 60 + (i % 2) * 7, 0.95)).join(''); break;
    case 'starkregen': inhalt = wolke(12, 52, 1.1, true) + [20, 34, 48, 62].map((x, i) => tropfen(x, 58 + (i % 2) * 8, 1)).join('') + tropfen(41, 74, 0.8); break;
    case 'schauer-tag': inhalt = sonne(58, 26, 11) + wolke(10, 58, 1.0, true) + [24, 42].map((x, i) => tropfen(x, 64 + i * 5, 0.9)).join(''); break;
    case 'schauer-nacht': inhalt = mond(60, 24, 11) + wolke(10, 58, 1.0, true) + [24, 42].map((x, i) => tropfen(x, 64 + i * 5, 0.9)).join(''); break;
    case 'schnee': inhalt = wolke(12, 54, 1.1) + flocke(26, 66, 1) + flocke(44, 74, 1) + flocke(62, 66, 1); break;
    case 'schneeregen': inhalt = wolke(12, 54, 1.1, true) + tropfen(28, 60, 0.9) + flocke(46, 72, 1) + tropfen(62, 62, 0.9); break;
    case 'gefrierend': inhalt = wolke(12, 54, 1.1, true) + tropfen(28, 60, 0.9) + tropfen(56, 62, 0.9) + '<path d="M38 76 h14" stroke="#BFEAFF" stroke-width="2.6" stroke-linecap="round"/><path d="M41 80 h8" stroke="#BFEAFF" stroke-width="2" stroke-linecap="round" opacity=".7"/>'; break;
    case 'gewitter': inhalt = wolke(12, 52, 1.1, true) + '<path d="M46 50 L34 68 H44 L38 84 L58 60 H47 L54 50 Z" fill="url(#g-blitz)" filter="url(#f-schatten)"/>' + tropfen(22, 60, 0.75) + tropfen(66, 60, 0.75); break;
    default: inhalt = wolke(12, 66, 1.12);
  }
  return `<svg class="${klasse}" viewBox="0 0 88 88" aria-hidden="true">${inhalt}</svg>`;
}

// Liniensymbole (24×24, currentColor)
const L = {
  glocke: '<path d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
  raster: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6"/>',
  aktualisieren: '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v4.5h-4.5"/>',
  zahnrad: '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.4M12 18.8v2.4M21.2 12h-2.4M5.2 12H2.8M18.5 5.5l-1.7 1.7M7.2 16.8l-1.7 1.7M18.5 18.5l-1.7-1.7M7.2 7.2 5.5 5.5"/><circle cx="12" cy="12" r="6.6"/>',
  nadel: '<path d="M12 21s-6.5-6.2-6.5-11.2a6.5 6.5 0 0 1 13 0C18.5 14.8 12 21 12 21z"/><circle cx="12" cy="9.8" r="2.4"/>',
  pfeilRunter: '<path d="m6 9 6 6 6-6"/>', pfeilLinks: '<path d="m15 6-6 6 6 6"/>',
  regen: '<path d="M7 15.5a4.5 4.5 0 0 1 .6-9 6 6 0 0 1 11.4 2.6A3.5 3.5 0 0 1 18 15.5"/><path d="m8 18-1 2.5M12.5 18l-1 2.5M17 18l-1 2.5"/>',
  wind: '<path d="M3 9h11.5a2.8 2.8 0 1 0-2.8-2.8"/><path d="M3 13h15.5a2.8 2.8 0 1 1-2.8 2.8"/><path d="M3 17h7"/>',
  boeen: '<path d="M3 8h9a2.5 2.5 0 1 0-2.5-2.5"/><path d="M3 12h14"/><path d="M3 16h9a2.5 2.5 0 1 1-2.5 2.5"/><path d="m18 9 3 3-3 3"/>',
  feuchte: '<path d="M12 3.5s6 6.6 6 10.8a6 6 0 0 1-12 0C6 10.1 12 3.5 12 3.5z"/><path d="M9.3 14.5a2.8 2.8 0 0 0 2.7 2.6"/>',
  auge: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
  wolke: '<path d="M7 18a4.5 4.5 0 0 1 .6-9 6 6 0 0 1 11.4 2.6A3.5 3.5 0 0 1 18 18z"/>',
  thermometer: '<path d="M10 14.5V5a2 2 0 1 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 10v6"/>',
  druck: '<circle cx="12" cy="12" r="8.5"/><path d="M12 12 16 8"/><path d="M12 5v1.4M5 12h1.4M17.6 12H19"/>',
  basis: '<path d="M7 11a4 4 0 0 1 .5-8 5.4 5.4 0 0 1 10.3 2.3A3.2 3.2 0 0 1 17 11z"/><path d="M12 14v7M9 18l3 3 3-3"/>',
  blitz: '<path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z"/>',
  sonnenaufgang: '<path d="M4 18h16M7 18a5 5 0 0 1 10 0"/><path d="M12 3v5M9.5 5.5 12 3l2.5 2.5M4.5 11.5l1.4 1M19.5 11.5l-1.4 1"/>',
  sonnenuntergang: '<path d="M4 18h16M7 18a5 5 0 0 1 10 0"/><path d="M12 8V3M9.5 5.5 12 8l2.5-2.5M4.5 11.5l1.4 1M19.5 11.5l-1.4 1"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>',
  ortung: '<circle cx="12" cy="12" r="3.2"/><circle cx="12" cy="12" r="7.5"/><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22"/>',
  ebenen: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 12 9 5 9-5"/><path d="m3 16 9 5 9-5"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>', suche: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  stern: '<path d="m12 3.2 2.7 5.6 6.1.8-4.5 4.2 1.1 6-5.4-2.9-5.4 2.9 1.1-6-4.5-4.2 6.1-.8z"/>',
  griff: '<circle cx="9" cy="6" r="1.2"/><circle cx="15" cy="6" r="1.2"/><circle cx="9" cy="12" r="1.2"/><circle cx="15" cy="12" r="1.2"/><circle cx="9" cy="18" r="1.2"/><circle cx="15" cy="18" r="1.2"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/>', pause: '<rect x="6.5" y="5" width="4" height="14" rx="1" fill="currentColor"/><rect x="13.5" y="5" width="4" height="14" rx="1" fill="currentColor"/>',
  haus: '<path d="M4 11 12 4l8 7"/><path d="M6 10v10h12V10"/>', himmelsroete: '<path d="M3 17h18M5 13a7 7 0 0 1 14 0"/><path d="M3 21h18" opacity=".5"/><path d="M12 3v2.5M5.6 5.6 7.4 7.4M18.4 5.6l-1.8 1.8"/>',
  goldwolke: '<path d="M7 18a4.5 4.5 0 0 1 .6-9 6 6 0 0 1 11.4 2.6A3.5 3.5 0 0 1 18 18z"/><path d="M15 3.5v2M19.6 5.4l-1.4 1.4M21 10h-2"/>',
  mond: '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>', nebel: '<path d="M4 8h16M2.5 12h19M4 16h16M7 20h10"/>',
  drohne: '<circle cx="5.5" cy="5.5" r="2.8"/><circle cx="18.5" cy="5.5" r="2.8"/><circle cx="5.5" cy="18.5" r="2.8"/><circle cx="18.5" cy="18.5" r="2.8"/><rect x="9" y="9" width="6" height="6" rx="1.5"/><path d="M7.5 7.5 9 9M16.5 7.5 15 9M7.5 16.5 9 15M16.5 16.5 15 15"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>', warn: '<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.3"/>',
  kompass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>', sonne: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
  uv: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5"/>', blatt: '<path d="M5 19C5 10 11 4.5 20 4.5 20 13.5 14 19 5 19z"/><path d="M5 19 13 11"/>',
  ordner: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
};
export function sym(name, klasse = '') {
  return `<svg class="${klasse}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${L[name] || L.info}</svg>`;
}

// Windpfeil (zeigt in Strömungsrichtung: Wind aus 270° weht nach Osten)
export function windPfeil(richtung, klasse = '') {
  const r = ((richtung ?? 0) + 180) % 360;
  return `<svg class="${klasse}" viewBox="0 0 24 24" aria-hidden="true"><g transform="rotate(${r} 12 12)"><path d="M12 3 17 13H13.4V21H10.6V13H7z" fill="currentColor"/></g></svg>`;
}

// Erd-Logo
export function erdLogo() {
  return `<svg class="erd-logo" viewBox="0 0 64 64" aria-hidden="true"><defs>
  <radialGradient id="erde" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#7FE6FF"/><stop offset=".45" stop-color="#1A7FC8"/><stop offset="1" stop-color="#062A5A"/></radialGradient>
  <clipPath id="erd-kreis"><circle cx="32" cy="32" r="29"/></clipPath></defs>
  <circle cx="32" cy="32" r="29" fill="url(#erde)"/>
  <g clip-path="url(#erd-kreis)" fill="#3FE08A" opacity=".85">
   <path d="M14 18c6-4 12-2 14 2s-2 6 1 9-4 8-9 6-4-6-8-7-4-7 2-10z"/><path d="M36 12c5 0 9 3 10 7s-3 4-1 8 6 3 5 8-6 9-9 6 0-8-4-10-6-4-5-9 0-10 4-10z"/><path d="M24 44c3-1 6 1 6 4s-3 5-5 4-4-6-1-8z"/></g>
  <circle cx="32" cy="32" r="29" fill="none" stroke="rgba(160,240,255,.7)" stroke-width="1.4"/>
  <ellipse cx="24" cy="20" rx="10" ry="6" fill="#fff" opacity=".18" transform="rotate(-30 24 20)"/></svg>`;
}
