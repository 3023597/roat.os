// Große Karte (MapLibre): Offline-Basiskarte (Natural Earth) oder OpenFreeMap-Detailkarte, DWD-WMS-Ebenen über die App-Brücke,
// Städte mit aktueller Temperatur, eigener Ort als pulsierender Punkt, Radar-Zeitleiste.
import * as maplibregl from '../../vendor/maplibre/maplibre-gl.mjs';
import { WMS_LAYER, KARTEN_STAEDTE } from '../core/config.js';
import { wetterSymbol, sym } from './symbole.js';
import { grad, uhrzeit } from '../core/format.js';
import { imDwdGebiet } from '../core/geo.js';
import { zustand } from '../core/wetter.js';
import { radarFramesRendern } from './radarbild.js';
import { feldBereich, ladeFeld, temperaturBild, feuchteBild, windBild } from './feldkarte.js';

const DE_BOUNDS = [[5.6, 47.2], [15.3, 55.1]];
const RADAR_FARBEN = [['0,1', '#3FD3FF'], ['1', '#2EE68A'], ['5', '#FFE23D'], ['10', '#FF9F1C'], ['30', '#FF3D3D'], ['75+', '#E040FB']];

const LEER = { type: 'FeatureCollection', features: [] };
// GeoJSON im Hauptthread laden (nicht im Worker) – so läuft alles über die App-Brücke
const basisDaten = Promise.all(['data/europa.geojson', 'data/grenzen.geojson', 'data/welt.geojson'].map(u => fetch(u).then(r => r.json()).catch(() => LEER)));
// Worker-Skript als Blob, damit es unabhängig vom Ladeweg funktioniert
const workerBereit = fetch(new URL('../../vendor/maplibre/maplibre-gl-worker.mjs', import.meta.url)).then(r => r.text())
  .then(t => maplibregl.setWorkerUrl(URL.createObjectURL(new Blob([t], { type: 'text/javascript' })))).catch(() => {});

function lokalerStil() {
  return {
    version: 8,
    sources: { welt: { type: 'geojson', data: LEER }, land: { type: 'geojson', data: LEER }, grenzen: { type: 'geojson', data: LEER } },
    layers: [
      { id: 'meer', type: 'background', paint: { 'background-color': '#051427' } },
      { id: 'welt', type: 'fill', source: 'welt', paint: { 'fill-color': '#10243F', 'fill-opacity': 0.96 } },
      { id: 'land', type: 'fill', source: 'land', paint: { 'fill-color': ['case', ['==', ['get', 'de'], 1], '#16304F', '#10243F'], 'fill-opacity': 0.96 } },
      { id: 'land-kante', type: 'line', source: 'land', paint: { 'line-color': ['case', ['==', ['get', 'de'], 1], 'rgba(63,211,255,0.55)', 'rgba(63,211,255,0.12)'], 'line-width': ['case', ['==', ['get', 'de'], 1], 1.4, 0.6] } },
      { id: 'grenzen', type: 'line', source: 'grenzen', paint: { 'line-color': 'rgba(169,189,214,0.35)', 'line-width': 0.8, 'line-dasharray': [2, 2] } },
    ],
  };
}

// Echtfarben-Satellitenbild (NASA GIBS, gemeinfrei): Tagesmosaik VIIRS NOAA-20 über Blue Marble.
// NOAA-20 überfliegt Europa am frühen Nachmittag; ob das heutige Bild schon fertig ist, prüft eine Testkachel über Deutschland
// (noch leere Tage liefert GIBS als fast leere, schwarze JPEG-Kachel). MODIS Terra lieferte nur bis 01.12.2026.
const GIBS = 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best';
const SAT_LAYER = 'VIIRS_NOAA20_CorrectedReflectance_TrueColor';
const SAT_STAPEL = ['VIIRS_NOAA21_CorrectedReflectance_TrueColor', SAT_LAYER]; // unten → oben
// Schwarze Lücken zwischen den Überflügen durchsichtig machen, damit die darunterliegende Ebene (NOAA-21 bzw. Blue Marble) durchscheint
maplibregl.addProtocol('gibs', async (params, abbruch) => {
  const url = GIBS + '/' + params.url.slice('gibs://'.length);
  const r = await fetch(url, { signal: abbruch.signal });
  if (!r.ok) throw new Error('GIBS ' + r.status);
  const bild = await createImageBitmap(await r.blob());
  const c = new OffscreenCanvas(bild.width, bild.height), ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(bild, 0, 0);
  const px = ctx.getImageData(0, 0, c.width, c.height), d = px.data;
  for (let i = 0; i < d.length; i += 4) { const sum = d[i] + d[i + 1] + d[i + 2]; if (sum < 24) d[i + 3] = 0; else if (sum < 48) d[i + 3] = (sum - 24) * 10.6; }
  ctx.putImageData(px, 0, 0);
  return { data: await (await c.convertToBlob({ type: 'image/png' })).arrayBuffer() };
});
const tagIso = t => new Date(t).toISOString().slice(0, 10);
export async function satellitenDatum(jetzt = new Date()) {
  const heute = tagIso(jetzt), gestern = tagIso(jetzt.getTime() - 86400e3);
  if (jetzt.getUTCHours() < 12) return gestern;
  try {
    const r = await fetch(`${GIBS}/${SAT_LAYER}/default/${heute}/GoogleMapsCompatible_Level9/5/10/16.jpg`, { cache: 'no-store' });
    const b = r.ok ? await r.blob() : null;
    return b && b.size > 5000 ? heute : gestern;
  } catch { return gestern; }
}
function satellitenStil(datum, wolken = 'tag') {
  return {
    version: 8,
    sources: {
      basis: { type: 'raster', tileSize: 256, maxzoom: 8, tiles: [`${GIBS}/BlueMarble_NextGeneration/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg`], attribution: 'NASA Blue Marble' },
      ...Object.fromEntries(SAT_STAPEL.map((l, i) => ['tag' + i, { type: 'raster', tileSize: 256, maxzoom: 9, tiles: [`gibs://${l}/default/${datum}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`], attribution: 'NASA EOSDIS GIBS' }])),
      welt: { type: 'geojson', data: LEER }, land: { type: 'geojson', data: LEER }, grenzen: { type: 'geojson', data: LEER },
    },
    layers: [
      { id: 'meer', type: 'background', paint: { 'background-color': '#0A1C33' } },
      { id: 'sat-basis', type: 'raster', source: 'basis', paint: { 'raster-fade-duration': 0 } },
      ...SAT_STAPEL.map((l, i) => ({ id: 'sat-tag' + i, type: 'raster', source: 'tag' + i, layout: { visibility: wolken === 'tag' ? 'visible' : 'none' }, paint: { 'raster-fade-duration': 0, 'raster-contrast': 0.12, 'raster-saturation': 0.18 } })),
      { id: 'land-kante', type: 'line', source: 'land', paint: { 'line-color': ['case', ['==', ['get', 'de'], 1], 'rgba(255,255,255,0.55)', 'rgba(255,255,255,0.22)'], 'line-width': ['case', ['==', ['get', 'de'], 1], 1.2, 0.6] } },
      { id: 'grenzen', type: 'line', source: 'grenzen', paint: { 'line-color': 'rgba(255,255,255,0.45)', 'line-width': 0.9, 'line-dasharray': [3, 2] } },
    ],
  };
}

export class Karte {
  constructor(el, { onRadarZeit } = {}) {
    this.el = el; this.ebenen = { radar: true, temperatur: false, feuchte: false, wind: false, warnungen: false, niederschlag24: false };
    this.wolken = 'tag'; // 'tag' = NASA-Tagesbild, 'live' = DWD Meteosat (3-stündlich), 'aus' = wolkenfrei
    this.feld = null; this.feldBilder = {}; this.feldStatus = null;
    this.radarFrames = []; this.radarIndex = 0; this.onRadarZeit = onRadarZeit;
    this.marker = []; this.ortMarker = null; this.detail = false; this.radarModus = false; this.basis = 'offline'; this.satDatum = null;
    this.bereit = this.starten(el);
  }
  async starten(el) {
    await workerBereit;
    this.map = new maplibregl.Map({ container: el, style: lokalerStil(), bounds: DE_BOUNDS, fitBoundsOptions: { padding: { top: 40, bottom: 70, left: 40, right: 70 } }, attributionControl: false,
      maxZoom: 11, minZoom: 3, dragRotate: false, pitchWithRotate: false, fadeDuration: 0, renderWorldCopies: false });
    this.map.touchZoomRotate.disableRotation();
    // Hat der Nutzer die Karte selbst verschoben/gezoomt? Sonst bei Größenänderung neu einpassen.
    this.benutzerBewegt = false;
    for (const ev of ['dragstart', 'zoomstart']) this.map.on(ev, e => { if (e.originalEvent) this.benutzerBewegt = true; });
    // nach Minimieren/Wiederherstellen oder Tray-Rückkehr neu einpassen (WebView meldet dabei nicht immer eine Größenänderung)
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.groesse(); });
    window.addEventListener('focus', () => this.groesse());
    this.map.on('style.load', () => { this.basisSetzen(); this.ebenenAnwenden(); });
    // Ladeanzeige für Zusatzebenen (DWD-Kacheln brauchen teils einige Sekunden)
    this.laedtEbenen = false;
    this.map.on('dataloading', e => { if (/^e-|^sat-tag/.test(e.sourceId || '') && !this.laedtEbenen) { this.laedtEbenen = true; this.onEbenen?.(); } });
    this.map.on('idle', () => { if (this.laedtEbenen) { this.laedtEbenen = false; this.onEbenen?.(); } });
    await new Promise(r => this.map.once('load', r));
    this.map.on('error', e => { if (this.basis === 'detail' && /style|Failed to fetch|NetworkError/i.test(String(e?.error?.message))) this.detailAus(); });
    if (this._ortWartet) this.setzeOrt(this._ortWartet);
    if (this._staedteWarten) this.setzeStaedte(this._staedteWarten);
  }
  async basisSetzen() {
    const [land, grenzen, welt] = await basisDaten;
    this.map.getSource('land')?.setData(land); this.map.getSource('grenzen')?.setData(grenzen); this.map.getSource('welt')?.setData(welt);
  }
  // Basiskarte: 'satellit' (NASA-Echtfarben), 'detail' (OpenFreeMap) oder 'offline' (Natural Earth)
  async setzeBasis(art) {
    this.basis = art;
    if (!this.map) return;
    if (art === 'satellit') {
      const datum = await satellitenDatum();
      if (this.basis !== 'satellit') return; // inzwischen umgeschaltet
      this.satDatum = datum; this.map.setStyle(satellitenStil(datum, this.wolken)); this.onBasis?.(); return;
    }
    if (art !== 'detail') { this.detailAus(); return; }
    try {
      const r = await fetch('https://tiles.openfreemap.org/styles/dark', { cache: 'force-cache' });
      if (!r.ok) throw new Error('Stil nicht erreichbar');
      this.map.setStyle(await r.json());
    } catch { this.detailAus(); }
    this.onBasis?.();
  }
  setzeDetailkarte(an) { return this.setzeBasis(an ? 'detail' : 'offline'); }
  detailAus() { this.basis = 'offline'; this.detail = false; this.map.setStyle(lokalerStil()); this.onBasis?.(); }
  // Tagesbild nach 14 UTC auf das neue Datum umstellen
  satellitPruefen() { return this.pruefen(); }
  basisText() {
    if (this.basis !== 'satellit' || !this.satDatum) return '';
    const [j, mo, t] = this.satDatum.split('-');
    return `Satellitenbild ${t}.${mo}.${j} · NASA VIIRS (NOAA-20/21)`;
  }

  wmsQuelle(layer, zeit) {
    return { type: 'raster', tileSize: 512, tiles: [`${location.origin}/wms/${encodeURIComponent(layer)}/${zeit ? encodeURIComponent(zeit) : 'aktuell'}/{bbox-epsg-3857}`], attribution: '© DWD' };
  }
  // Alle Zusatzebenen neu aufbauen – unter den Grenzlinien, damit die Orientierung erhalten bleibt
  ebenenAnwenden() {
    const m = this.map;
    if (!m || !m.style?._loaded) { if (m) m.once('styledata', () => this.ebenenAnwenden()); return; }
    const vor = m.getLayer('land-kante') ? 'land-kante' : undefined;
    const weg = id => { if (m.getLayer(id)) m.removeLayer(id); if (m.getSource(id)) m.removeSource(id); };
    const raster = (id, quelle, deckkraft) => { m.addSource(id, quelle); m.addLayer({ id, type: 'raster', source: id, paint: { 'raster-opacity': deckkraft, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, vor); };
    // 1) Wolken
    const satBasis = this.basis === 'satellit';
    for (const id of ['sat-tag0', 'sat-tag1']) if (m.getLayer(id)) m.setLayoutProperty(id, 'visibility', this.wolken === 'tag' ? 'visible' : 'none');
    weg('e-nasa');
    if (!satBasis && this.wolken === 'tag') {
      if (this.satDatum) raster('e-nasa', { type: 'raster', tileSize: 256, maxzoom: 9, tiles: [`gibs://${SAT_LAYER}/default/${this.satDatum}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`], attribution: 'NASA EOSDIS GIBS' }, 0.85);
      else satellitenDatum().then(d => { this.satDatum = d; this.ebenenAnwenden(); });
    }
    weg('e-satellit');
    if (this.wolken === 'live') raster('e-satellit', this.wmsQuelle(WMS_LAYER.satellit), satBasis ? 0.95 : 0.85);
    // 2) eigene Felder (Temperatur, Luftfeuchte, Wind)
    const hell = this.wolken !== 'aus'; // auf weißen Wolken braucht das Farbfeld mehr Deckkraft
    for (const [id, an, art, deck] of [['e-temperatur', this.ebenen.temperatur, 'temp', hell ? 0.78 : 0.62], ['e-feuchte', this.ebenen.feuchte, 'feuchte', hell ? 0.78 : 0.62],
      ['e-wind', this.ebenen.wind, 'wind', 0.95]]) {
      weg(id);
      if (!an) continue;
      const b = this.feldBilder[art];
      if (b) { m.addSource(id, { type: 'image', url: b.url, coordinates: b.koordinaten }); m.addLayer({ id, type: 'raster', source: id, paint: { 'raster-opacity': deck, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, vor); }
      else this.feldLaden();
    }
    // 3) DWD-Ebenen
    weg('e-niederschlag24'); if (this.ebenen.niederschlag24) raster('e-niederschlag24', this.wmsQuelle(WMS_LAYER.niederschlag24), 0.85);
    weg('e-warnungen'); if (this.ebenen.warnungen) raster('e-warnungen', this.wmsQuelle(WMS_LAYER.warnungen), 0.65);
    // 4) Radar ganz oben
    weg('e-radar');
    this.radarAnwenden();
    this.onEbenen?.();
  }
  feldAn() { return this.ebenen.temperatur || this.ebenen.feuchte || this.ebenen.wind; }
  setzeEbene(name, an) { this.ebenen[name] = an; if (!this.map) return; this.ebenenAnwenden(); if (name === 'radar' && an && !this.radarFrames.length) this.ladeRadar().catch(() => {}); }
  setzeWolken(modus) { this.wolken = modus; this.ebenenAnwenden(); }

  // Temperatur-/Windfeld laden (stündlich) und als Bilder rendern
  feldLaden(erzwingen = false) {
    if (this._feldLaedt) return this._feldLaedt;
    const bereich = feldBereich(this.ort);
    const frisch = this.feld && this.feld.f && JSON.stringify(this.feld.bereich) === JSON.stringify(bereich) && Date.now() - this.feld.geladen < 55 * 60e3;
    this.feldStatus = 'laedt'; this.onEbenen?.();
    this._feldLaedt = (async () => {
      try {
        if (!frisch || erzwingen) { const g = await ladeFeld(bereich); g.geladen = Date.now(); this.feld = g; }
        for (const u of Object.values(this.feldBilder)) if (u) URL.revokeObjectURL(u.url);
        this.feldBilder = {
          temp: this.ebenen.temperatur ? await temperaturBild(this.feld) : null,
          feuchte: this.ebenen.feuchte ? await feuchteBild(this.feld) : null,
          wind: this.ebenen.wind ? await windBild(this.feld) : null,
        };
        this.feldStatus = 'ok';
      } catch (e) { console.warn('Feld', e); this.feldStatus = 'fehler'; }
      finally { this._feldLaedt = null; }
      if (this.feldStatus === 'ok') this.ebenenAnwenden(); else this.onEbenen?.();
    })();
    return this._feldLaedt;
  }
  // alle 10 min: neues Satelliten-Tagesbild? Feld älter als eine Stunde?
  async pruefen() {
    if (this.satDatum && this.satDatum !== await satellitenDatum()) { this.satDatum = null; if (this.basis === 'satellit') this.setzeBasis('satellit'); else this.ebenenAnwenden(); }
    if (this.feldAn() && this.feld && !document.hidden && Date.now() - this.feld.geladen > 60 * 60e3) this.feldLaden(true);
  }

  // Radar: eigene Bilder aus den RV-HDF5-Daten (−90 min … +120 min, 10-min-Schritte)
  async ladeRadar(erzwingen = false) {
    if (this._radarLaedt) return this._radarLaedt;
    if (this.radarDaten && !erzwingen && Date.now() - this.radarDaten.geladen < 4 * 60e3) return this.radarDaten;
    this._radarLaedt = (async () => {
      try {
        const r = await radarFramesRendern({ breite: 820 });
        r.geladen = Date.now();
        this.radarDaten = r;
        this.radarFrames = r.frames;
        const null0 = r.frames.findIndex(f => f.vorlauf === 0);
        if (!this.radarModus || this.radarIndex < 0 || this.radarIndex >= r.frames.length) this.radarIndex = null0;
        this.radarAnwenden();
        return r;
      } finally { this._radarLaedt = null; }
    })();
    return this._radarLaedt;
  }
  radarAnwenden() {
    const m = this.map;
    if (!m || !m.style?._loaded) { if (m) m.once('styledata', () => this.radarAnwenden()); return; }
    if (!this.ebenen.radar || !this.radarFrames.length) { if (m.getLayer('e-radar')) m.removeLayer('e-radar'); if (m.getSource('e-radar')) m.removeSource('e-radar'); return; }
    const i = this.radarModus ? this.radarIndex : this.radarFrames.findIndex(f => f.vorlauf === 0);
    const f = this.radarFrames[i] || this.radarFrames.find(x => x.url);
    const url = f?.url || this.radarFrames.find(x => x.url)?.url;
    if (!url) return;
    const quelle = m.getSource('e-radar');
    if (quelle) quelle.updateImage({ url, coordinates: this.radarDaten.koordinaten });
    else {
      m.addSource('e-radar', { type: 'image', url, coordinates: this.radarDaten.koordinaten });
      m.addLayer({ id: 'e-radar', type: 'raster', source: 'e-radar', paint: { 'raster-opacity': 0.9, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, m.getLayer('land-kante') ? 'land-kante' : undefined);
    }
    if (this.radarModus) this.onRadarZeit?.(this.radarFrames[i], i, this.radarFrames.length);
  }
  setzeRadarModus(an) {
    this.radarModus = an;
    if (an) { this.ebenen.radar = true; this.radarIndex = this.radarFrames.findIndex(f => f.vorlauf === 0); }
    this.radarAnwenden();
  }
  zeigeRadarBild(i) {
    if (!this.radarFrames.length) return;
    this.radarIndex = (i + this.radarFrames.length) % this.radarFrames.length;
    this.radarAnwenden();
  }

  setzeOrt(ort) {
    const altBereich = JSON.stringify(feldBereich(this.ort));
    this.ort = ort;
    if (this.map && this.feldAn() && altBereich !== JSON.stringify(feldBereich(ort))) this.feldLaden(true);
    if (!this.map) { this._ortWartet = ort; return; }
    if (!this.ortMarker) {
      const el = document.createElement('div'); el.className = 'mein-ort'; el.title = ort.name;
      this.ortMarker = new maplibregl.Marker({ element: el }).setLngLat([ort.lon, ort.lat]).addTo(this.map);
    } else this.ortMarker.setLngLat([ort.lon, ort.lat]);
    this.zentrieren();
  }
  zentrieren(sofort = false) {
    if (!this.ort || !this.map) return;
    this.benutzerBewegt = false;
    if (imDwdGebiet(this.ort.lat, this.ort.lon)) this.map.fitBounds(DE_BOUNDS, { padding: { top: 40, bottom: 70, left: 40, right: 70 }, duration: sofort ? 0 : 600 });
    else this.map.flyTo({ center: [this.ort.lon, this.ort.lat], zoom: 6.5, duration: sofort ? 0 : 800 });
  }
  aufOrt() { this.benutzerBewegt = true; if (this.ort && this.map) this.map.flyTo({ center: [this.ort.lon, this.ort.lat], zoom: Math.max(this.map.getZoom(), 7.5), duration: 700 }); }

  setzeStaedte(werte) { // [{name, lat, lon, temp, wmo, tag}]
    if (!this.map) { this._staedteWarten = werte; return; }
    for (const m of this.marker) m.remove();
    this.marker = [];
    for (const s of werte) {
      if (s.temp == null) continue;
      if (this.ort && Math.abs(s.lat - this.ort.lat) < 0.12 && Math.abs(s.lon - this.ort.lon) < 0.2) continue; // eigener Ort hat eigenen Punkt
      const z = zustand({ wmo: s.wmo, wolken: s.wolken, tag: s.tag });
      // Klartext wie auf einer Wetterkarte: kleiner Punkt, Name, darunter Temperatur (+ kleines Symbol)
      const el = document.createElement('div'); el.className = 'stadt';
      el.innerHTML = `<i class="pkt"></i><div class="txt"><span class="n">${s.name}</span><span class="t">${grad(s.temp)}${wetterSymbol(z.symbol, 'mini')}</span></div>`;
      el.dataset.quelle = `${s.name}: ${z.text}, ${grad(s.temp)} · DWD ICON (aktuelle Modellstunde)`;
      this.marker.push(new maplibregl.Marker({ element: el, anchor: 'center' }).setLngLat([s.lon, s.lat]).addTo(this.map));
    }
    this.ueberlappungPruefen();
    if (!this._ueberlappungAn) { this._ueberlappungAn = true; this.map.on('moveend', () => this.ueberlappungPruefen()); this.map.on('resize', () => this.ueberlappungPruefen()); }
  }
  // Überlappende Städtenamen ausblenden (Reihenfolge = Priorität)
  ueberlappungPruefen() {
    const belegt = [];
    if (this.ortMarker) { const r = this.ortMarker.getElement().getBoundingClientRect(); belegt.push([r.left - 6, r.top - 6, r.right + 6, r.bottom + 6]); }
    for (const m of this.marker) {
      const el = m.getElement(); el.style.visibility = 'visible';
      const r0 = el.getBoundingClientRect(), r1 = (el.querySelector('.txt') || el).getBoundingClientRect();
      const r = { left: Math.min(r0.left, r1.left), top: Math.min(r0.top, r1.top), right: Math.max(r0.right, r1.right), bottom: Math.max(r0.bottom, r1.bottom) };
      const box = [r.left - 3, r.top - 2, r.right + 3, r.bottom + 2];
      if (belegt.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) el.style.visibility = 'hidden';
      else belegt.push(box);
    }
  }
  zoomRein() { this.benutzerBewegt = true; this.map?.zoomIn({ duration: 300 }); }
  zoomRaus() { this.benutzerBewegt = true; this.map?.zoomOut({ duration: 300 }); }
  groesse() {
    if (!this.map) return;
    this.map.resize();
    clearTimeout(this._einpassen);
    this._einpassen = setTimeout(() => { if (!this.benutzerBewegt) this.zentrieren(true); }, 250);
  }
}

export function radarLegende() {
  return `<div class="titel">NIEDERSCHLAG mm/h</div><div class="farbskala">${RADAR_FARBEN.map(f => `<span style="background:${f[1]}"></span>`).join('')}</div>
  <div class="skala-zahlen">${RADAR_FARBEN.map(f => `<span>${f[0]}</span>`).join('')}</div>`;
}
export { RADAR_FARBEN, KARTEN_STAEDTE, sym, uhrzeit };
