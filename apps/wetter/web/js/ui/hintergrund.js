// Prozeduraler Himmel: Verläufe, Horizontbogen, Abendglühen, Wasserspiegelung, Sterne, Mond, Rauschwolken, Regen, Schnee, Nebel.
// Passend zur echten Lage (Tag/Nacht/Dämmerung, Bewölkung, Niederschlagsart). Optional eigenes Foto je Wetterlage.

// ---------- Rauschen ----------
function zufall(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
function rauschFeld(groesse, seed) {
  const r = zufall(seed), n = groesse, g = new Float32Array(n * n);
  for (let i = 0; i < g.length; i++) g[i] = r();
  return (x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
    const a = g[((yi % n + n) % n) * n + ((xi % n + n) % n)], b = g[((yi % n + n) % n) * n + (((xi + 1) % n + n) % n)];
    const c = g[(((yi + 1) % n + n) % n) * n + ((xi % n + n) % n)], d = g[(((yi + 1) % n + n) % n) * n + (((xi + 1) % n + n) % n)];
    const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  };
}
const fbm = (rf, x, y, o = 5) => { let s = 0, a = 0.5, f = 1, n = 0; for (let i = 0; i < o; i++) { s += a * rf(x * f, y * f); n += a; a *= 0.5; f *= 2; } return s / n; };

// Wolken-Sprite (einmal erzeugt, dann verschoben gezeichnet)
const spriteCache = new Map();
function wolkenSprite(seed, w, h, dichte, hell) {
  const key = [seed, w, h, Math.round(dichte * 10), hell].join('|');
  if (spriteCache.has(key)) return spriteCache.get(key);
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const ctx = c.getContext('2d'), img = ctx.createImageData(w, h), rf = rauschFeld(64, seed);
  const schwelle = 0.62 - dichte * 0.32;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const nx = x / w * 6, ny = y / h * 3;
    let v = fbm(rf, nx, ny, 5);
    const rand = Math.min(1, y / (h * 0.25), (h - y) / (h * 0.35)) * Math.min(1, x / (w * 0.08), (w - x) / (w * 0.08));
    v = (v - schwelle) / (1 - schwelle) * rand;
    const a = Math.max(0, Math.min(1, v * 1.8));
    const i = (y * w + x) * 4;
    const l = hell ? 225 + 30 * (1 - y / h) : 120 + 70 * (1 - y / h);
    img.data[i] = l * 0.93; img.data[i + 1] = l * 0.96; img.data[i + 2] = l; img.data[i + 3] = a * 255;
  }
  ctx.putImageData(img, 0, 0);
  spriteCache.set(key, c);
  return c;
}

// ---------- Szenen-Parameter ----------
// lage: { sonnenhoehe, wolken (0..100), art ('klar'|'regen'|'schnee'|'nebel'|'gewitter'|...), mondPhase (0..1), mondHoehe, wind (km/h) }
export function szeneAusLage(lage) {
  const sh = lage.sonnenhoehe ?? -20;
  const tageszeit = sh > 8 ? 'tag' : sh > -8 ? 'daemmerung' : 'nacht';
  const nass = ['regen', 'starkregen', 'schauer', 'niesel', 'gewitter', 'gefrierend'].includes(lage.art);
  return {
    tageszeit, sonnenhoehe: sh, wolken: lage.wolken ?? 40,
    regen: nass ? (lage.art === 'starkregen' || lage.art === 'gewitter' ? 1 : lage.art === 'niesel' ? 0.35 : 0.65) : 0,
    schnee: lage.art === 'schnee' ? 0.8 : lage.art === 'schneeregen' ? 0.4 : 0,
    nebel: lage.art === 'nebel' ? 1 : 0, gewitter: lage.art === 'gewitter',
    mondPhase: lage.mondPhase ?? 0.5, mondHoehe: lage.mondHoehe ?? -1, wind: lage.wind ?? 10,
  };
}

function farben(s) {
  if (s.nebel) return { oben: '#24344A', mitte: '#3A4A60', horizont: '#5C6B7E', glow: 'rgba(200,210,225,0.25)', wasser: '#1C2838' };
  if (s.tageszeit === 'tag') {
    const trueb = s.regen || s.wolken > 85;
    return trueb ? { oben: '#13294A', mitte: '#24456E', horizont: '#4E6E92', glow: 'rgba(170,200,235,0.25)', wasser: '#10243F' }
      : { oben: '#0A2A5C', mitte: '#1C579C', horizont: '#5DA0D8', glow: 'rgba(255,214,140,0.35)', wasser: '#0C2D55' };
  }
  if (s.tageszeit === 'daemmerung') return { oben: '#081A3A', mitte: '#173870', horizont: '#E98A4A', glow: 'rgba(245,158,75,0.75)', wasser: '#0B1E3E' };
  return { oben: '#040C1C', mitte: '#061226', horizont: '#0C2246', glow: 'rgba(245,158,75,0.38)', wasser: '#050F22' };
}

// Statische Ebene (Verlauf, Bogen, Glühen, Wasser) – nur bei Lageänderung neu
function maleStatisch(ctx, w, h, s, foto) {
  const f = farben(s), hz = h * 0.64;
  if (foto) {
    const sk = Math.max(w / foto.width, h / foto.height);
    ctx.drawImage(foto, (w - foto.width * sk) / 2, (h - foto.height * sk) / 2, foto.width * sk, foto.height * sk);
    const v = ctx.createLinearGradient(0, 0, 0, h); v.addColorStop(0, 'rgba(4,12,28,0.18)'); v.addColorStop(0.6, 'rgba(4,12,28,0.28)'); v.addColorStop(1, 'rgba(4,12,28,0.5)');
    ctx.fillStyle = v; ctx.fillRect(0, 0, w, h); return hz;
  }
  const g = ctx.createLinearGradient(0, 0, 0, hz);
  g.addColorStop(0, f.oben); g.addColorStop(0.6, f.mitte); g.addColorStop(1, f.horizont);
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, hz + 1);
  // Horizontbogen (Erdkrümmung) mit Leuchtsaum
  const R = w * 2.2, cx = w * 0.5, cy = hz + R - h * 0.035;
  ctx.save();
  for (const [breite, alpha] of [[h * 0.09, 0.10], [h * 0.035, 0.22], [h * 0.012, 0.55]]) {
    ctx.beginPath(); ctx.arc(cx, cy, R, Math.PI * 1.1, Math.PI * 1.9);
    ctx.strokeStyle = s.tageszeit === 'tag' ? `rgba(190,225,255,${alpha * 0.7})` : `rgba(63,211,255,${alpha})`;
    ctx.lineWidth = breite; ctx.filter = `blur(${breite * 0.5}px)`; ctx.stroke();
  }
  ctx.filter = 'none'; ctx.restore();
  // Warmes Glühen am Horizont
  const gl = ctx.createRadialGradient(w * 0.62, hz, 0, w * 0.62, hz, w * 0.55);
  gl.addColorStop(0, f.glow); gl.addColorStop(0.5, f.glow.replace(/[\d.]+\)$/, m => (parseFloat(m) * 0.35).toFixed(2) + ')')); gl.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = gl; ctx.fillRect(0, 0, w, h);
  // Wasser
  const wg = ctx.createLinearGradient(0, hz, 0, h);
  wg.addColorStop(0, f.horizont); wg.addColorStop(0.08, f.wasser); wg.addColorStop(1, '#020814');
  ctx.fillStyle = wg; ctx.fillRect(0, hz, w, h - hz);
  // Spiegelung des Glühens
  const sp = ctx.createRadialGradient(w * 0.62, hz, 0, w * 0.62, hz, w * 0.4);
  sp.addColorStop(0, f.glow.replace(/[\d.]+\)$/, m => (parseFloat(m) * 0.6).toFixed(2) + ')')); sp.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.save(); ctx.beginPath(); ctx.rect(0, hz, w, h - hz); ctx.clip(); ctx.scale(1, 0.35); ctx.translate(0, hz / 0.35 - hz);
  ctx.fillStyle = sp; ctx.fillRect(0, hz, w, (h - hz) / 0.35); ctx.restore();
  // Horizontlinie
  ctx.fillStyle = s.tageszeit === 'tag' ? 'rgba(220,240,255,0.25)' : 'rgba(255,190,120,0.35)'; ctx.fillRect(0, hz - 1, w, 1.5);
  return hz;
}

export class Himmel {
  constructor(canvas, { skala = 0.5 } = {}) {
    this.c = canvas; this.ctx = canvas.getContext('2d'); this.skala = skala;
    this.stat = document.createElement('canvas');
    this.szene = szeneAusLage({ sonnenhoehe: -20, wolken: 30 });
    this.animiert = true; this.t0 = performance.now(); this.letzt = 0; this.foto = null;
    this.sterne = Array.from({ length: 260 }, (_, i) => { const r = zufall(i * 7919 + 3); return { x: r(), y: r() * 0.6, g: 0.4 + r() * 1.3, p: r() * 6.28 }; });
    this.tropfen = Array.from({ length: 420 }, (_, i) => { const r = zufall(i * 104729 + 11); return { x: r(), y: r(), l: 0.6 + r() * 0.8, v: 0.8 + r() * 0.6 }; });
    this.flocken = Array.from({ length: 260 }, (_, i) => { const r = zufall(i * 15485863 + 5); return { x: r(), y: r(), g: 0.6 + r() * 1.8, v: 0.3 + r() * 0.6, p: r() * 6.28 }; });
    this.blitz = 0;
    new ResizeObserver(() => this.groesse()).observe(canvas);
    this.groesse();
    const schleife = (t) => { this.rahmen(t); this.raf = requestAnimationFrame(schleife); };
    this.raf = requestAnimationFrame(schleife);
  }
  groesse() {
    const r = this.c.getBoundingClientRect();
    this.w = Math.max(320, Math.round(r.width * this.skala)); this.h = Math.max(200, Math.round(r.height * this.skala));
    this.c.width = this.w; this.c.height = this.h; this.stat.width = this.w; this.stat.height = this.h;
    this.neuStatisch(); this.zeichne(performance.now(), true);
  }
  setzeLage(lage, foto = null) { this.szene = szeneAusLage(lage); this.foto = foto; this.neuStatisch(); this.zeichne(performance.now(), true); }
  setzeAnimation(an) { this.animiert = an; this.zeichne(performance.now(), true); }
  neuStatisch() { const ctx = this.stat.getContext('2d'); ctx.clearRect(0, 0, this.w, this.h); this.hz = maleStatisch(ctx, this.w, this.h, this.szene, this.foto); }
  rahmen(t) {
    if (!this.animiert || document.hidden) return;
    if (t - this.letzt < 1000 / 24) return; // 24 Bilder/s reichen und schonen die GPU
    this.letzt = t; this.zeichne(t);
  }
  zeichne(t, erzwingen = false) {
    if (!this.w) return;
    const ctx = this.ctx, w = this.w, h = this.h, s = this.szene, hz = this.hz, sek = (t - this.t0) / 1000;
    const zt = this.animiert ? sek : 0;
    ctx.drawImage(this.stat, 0, 0);
    if (this.foto) { this.niederschlag(ctx, w, h, zt); return; }
    // Sterne
    if (s.tageszeit !== 'tag' && s.wolken < 90 && !s.nebel) {
      const sicht = (s.tageszeit === 'nacht' ? 1 : 0.35) * (1 - s.wolken / 100);
      for (const st of this.sterne) {
        const fl = 0.55 + 0.45 * Math.sin(zt * 1.3 + st.p);
        ctx.fillStyle = `rgba(235,245,255,${(sicht * fl * 0.9).toFixed(3)})`;
        ctx.fillRect(st.x * w, st.y * hz, st.g * this.skala * 2, st.g * this.skala * 2);
      }
    }
    // Mond
    if (s.tageszeit !== 'tag' && s.mondHoehe > 0 && s.wolken < 95 && !s.nebel) this.mond(ctx, w * 0.78, hz * (0.55 - Math.min(0.4, s.mondHoehe / 90)), Math.min(w, h) * 0.035, s.mondPhase);
    // Sonne
    if (s.tageszeit !== 'nacht' && s.sonnenhoehe > -3 && s.wolken < 90) {
      const sy = hz - (s.sonnenhoehe / 60) * hz * 0.9, sx = w * 0.62, r = Math.min(w, h) * 0.04;
      const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, r * 6);
      g.addColorStop(0, 'rgba(255,230,160,0.95)'); g.addColorStop(0.15, 'rgba(255,200,61,0.55)'); g.addColorStop(1, 'rgba(255,200,61,0)');
      ctx.fillStyle = g; ctx.fillRect(sx - r * 6, sy - r * 6, r * 12, r * 12);
    }
    // Wolken (3 Schichten, ziehend)
    const dichte = Math.min(1, s.wolken / 100), hell = s.tageszeit === 'tag' && !s.regen;
    if (dichte > 0.05) {
      const schichten = [[11, 0.35, 0.18, 0.55], [23, 0.55, 0.05, 0.75], [37, 0.8, 0.3, 0.6]];
      for (const [seed, tempo, yRel, hRel] of schichten) {
        const sp = wolkenSprite(seed, 512, 160, dichte, hell);
        const sw = w * 1.6, sh = hz * hRel, y = hz * yRel;
        const dx = ((zt * tempo * (4 + s.wind * 0.3)) % sw);
        ctx.globalAlpha = (s.tageszeit === 'nacht' ? 0.55 : 0.85) * Math.min(1, dichte * 1.4);
        ctx.drawImage(sp, -dx, y, sw, sh); ctx.drawImage(sp, sw - dx, y, sw, sh);
        if (s.tageszeit === 'daemmerung') { ctx.globalCompositeOperation = 'source-atop'; }
        ctx.globalCompositeOperation = 'source-over';
      }
      ctx.globalAlpha = 1;
      if (s.tageszeit === 'daemmerung') { // warm angestrahlte Wolkenunterseiten
        const g = ctx.createLinearGradient(0, hz * 0.2, 0, hz); g.addColorStop(0, 'rgba(245,158,75,0)'); g.addColorStop(1, 'rgba(245,140,70,0.22)');
        ctx.fillStyle = g; ctx.fillRect(0, 0, w, hz);
      }
    }
    // Spiegelung (glitzernde Linien)
    for (let i = 0; i < 26; i++) {
      const y = hz + (i / 26) ** 1.6 * (h - hz), breite = w * (0.06 + 0.25 * (i / 26)) * (0.7 + 0.3 * Math.sin(zt * 0.8 + i));
      ctx.fillStyle = s.tageszeit === 'tag' ? 'rgba(200,230,255,0.06)' : `rgba(255,${s.tageszeit === 'nacht' ? 190 : 160},110,${(0.12 - i * 0.003).toFixed(3)})`;
      ctx.fillRect(w * 0.62 - breite / 2 + Math.sin(zt + i * 1.7) * w * 0.01, y, breite, Math.max(1, this.skala * 2));
    }
    // Nebel
    if (s.nebel) for (let i = 0; i < 5; i++) {
      const y = hz * (0.45 + i * 0.13), dx = (zt * (6 + i * 2)) % w;
      const g = ctx.createLinearGradient(0, y - hz * 0.12, 0, y + hz * 0.12);
      g.addColorStop(0, 'rgba(200,212,228,0)'); g.addColorStop(0.5, `rgba(200,212,228,${0.16 + i * 0.03})`); g.addColorStop(1, 'rgba(200,212,228,0)');
      ctx.fillStyle = g; ctx.save(); ctx.translate(-dx, 0); ctx.fillRect(0, y - hz * 0.12, w * 2, hz * 0.24); ctx.restore();
    }
    // Gewitter-Blitz
    if (s.gewitter && this.animiert) { if (Math.random() < 0.004) this.blitz = 1; if (this.blitz > 0) { ctx.fillStyle = `rgba(220,230,255,${this.blitz * 0.35})`; ctx.fillRect(0, 0, w, h); this.blitz -= 0.12; } }
    this.niederschlag(ctx, w, h, zt);
  }
  niederschlag(ctx, w, h, zt) {
    const s = this.szene;
    if (s.regen > 0) {
      const n = Math.floor(this.tropfen.length * s.regen);
      ctx.strokeStyle = 'rgba(170,215,255,0.38)'; ctx.lineWidth = Math.max(1, this.skala * 1.6); ctx.beginPath();
      for (let i = 0; i < n; i++) {
        const d = this.tropfen[i], y = ((d.y + zt * 0.9 * d.v) % 1.1) * h - h * 0.05, x = ((d.x + zt * 0.12 * d.v) % 1) * w, l = h * 0.045 * d.l;
        ctx.moveTo(x, y); ctx.lineTo(x - l * 0.28, y + l);
      }
      ctx.stroke();
    }
    if (s.schnee > 0) {
      const n = Math.floor(this.flocken.length * s.schnee);
      ctx.fillStyle = 'rgba(240,248,255,0.85)';
      for (let i = 0; i < n; i++) {
        const f = this.flocken[i], y = ((f.y + zt * 0.05 * f.v) % 1) * h, x = ((f.x + Math.sin(zt * 0.6 + f.p) * 0.01 + zt * 0.008) % 1) * w;
        ctx.beginPath(); ctx.arc(x, y, f.g * this.skala * 1.6, 0, 6.283); ctx.fill();
      }
    }
  }
  mond(ctx, x, y, r, phase) {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r * 5); g.addColorStop(0, 'rgba(220,235,255,0.35)'); g.addColorStop(1, 'rgba(220,235,255,0)');
    ctx.fillStyle = g; ctx.fillRect(x - r * 5, y - r * 5, r * 10, r * 10);
    ctx.save(); ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.clip();
    ctx.fillStyle = '#20304a'; ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
    ctx.fillStyle = '#EEF3FA';
    const p = ((phase % 1) + 1) % 1, k = Math.cos(p * 2 * Math.PI); // 1 Neumond … -1 Vollmond
    ctx.beginPath();
    if (p <= 0.5) { ctx.arc(x, y, r, -Math.PI / 2, Math.PI / 2); ctx.ellipse(x, y, Math.abs(k) * r, r, 0, Math.PI / 2, -Math.PI / 2, k > 0); }
    else { ctx.arc(x, y, r, Math.PI / 2, -Math.PI / 2); ctx.ellipse(x, y, Math.abs(k) * r, r, 0, -Math.PI / 2, Math.PI / 2, k > 0); }
    ctx.fill(); ctx.restore();
  }
}

// Kleine Themenbilder für die Wetterseiten-Kacheln
export function maleKachel(canvas, thema, lage = {}) {
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const r = canvas.getBoundingClientRect();
  const w = Math.max(200, Math.round(r.width * dpr * 0.6)), h = Math.max(100, Math.round(r.height * dpr * 0.6));
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext('2d');
  const basis = { start: { sonnenhoehe: lage.sonnenhoehe ?? -2, wolken: 35 }, wolken: { sonnenhoehe: 20, wolken: 70 }, himmelsroete: { sonnenhoehe: -1, wolken: 45 },
    gold: { sonnenhoehe: 3, wolken: 40 }, mond: { sonnenhoehe: -25, wolken: 5, mondHoehe: 30, mondPhase: lage.mondPhase ?? 0.45 }, nebel: { sonnenhoehe: 5, art: 'nebel', wolken: 100 },
    niederschlag: { sonnenhoehe: 10, art: 'regen', wolken: 100 }, wind: { sonnenhoehe: 15, wolken: 55, wind: 60 }, drohne: { sonnenhoehe: 25, wolken: 20 }, feuchte: { sonnenhoehe: 8, art: 'nebel', wolken: 80 } }[thema] || {};
  const s = szeneAusLage(basis);
  const hz = maleStatisch(ctx, w, h, s, null);
  const fake = Object.create(Himmel.prototype);
  Object.assign(fake, { ctx, w, h, hz, szene: s, skala: 0.6, animiert: false, foto: null, blitz: 0, stat: { width: w, height: h },
    sterne: Array.from({ length: 90 }, (_, i) => { const rr = zufall(i * 31 + 9); return { x: rr(), y: rr() * 0.6, g: 0.5 + rr(), p: rr() * 6 }; }),
    tropfen: Array.from({ length: 160 }, (_, i) => { const rr = zufall(i * 17 + 1); return { x: rr(), y: rr(), l: 0.6 + rr() * 0.8, v: 1 }; }), flocken: [] });
  const tmp = document.createElement('canvas'); tmp.width = w; tmp.height = h; tmp.getContext('2d').drawImage(canvas, 0, 0);
  fake.stat = tmp; fake.zeichne(performance.now() + (thema.length * 977), true);
  if (thema === 'drohne') { ctx.strokeStyle = 'rgba(63,211,255,0.85)'; ctx.lineWidth = 2; const cx = w * 0.68, cy = h * 0.35, d = h * 0.11; ctx.strokeRect(cx - d * 0.6, cy - d * 0.4, d * 1.2, d * 0.8); for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) { ctx.beginPath(); ctx.moveTo(cx + a * d * 0.6, cy + b * d * 0.4); ctx.lineTo(cx + a * d * 1.3, cy + b * d * 0.9); ctx.stroke(); ctx.beginPath(); ctx.ellipse(cx + a * d * 1.3, cy + b * d * 0.9, d * 0.55, d * 0.15, 0, 0, 6.283); ctx.stroke(); } }
  if (thema === 'wind') { ctx.strokeStyle = 'rgba(220,240,255,0.45)'; ctx.lineWidth = 2; for (let i = 0; i < 7; i++) { const y = h * (0.15 + i * 0.09); ctx.beginPath(); ctx.moveTo(w * (0.05 + (i % 3) * 0.1), y); ctx.bezierCurveTo(w * 0.4, y - 12, w * 0.6, y + 12, w * (0.8 + (i % 2) * 0.1), y); ctx.stroke(); } }
}
