// Netzzugriff über die Brücke der App: GET /proxy?u=<URL>&maxAge=<s>
// Der C#-Teil (bzw. im Browser-Testmodus der Dev-Server) lädt mit Cache, ETag/If-Modified-Since und liefert bei
// Netzfehlern die letzte gespeicherte Kopie (Kopfzeile X-RW-Veraltet: 1).

export class NetzFehler extends Error {
  constructor(msg, url, status) { super(msg); this.url = url; this.status = status; }
}

const protokoll = [];
export function netzProtokoll() { return protokoll.slice(-200); }

export async function holen(url, { maxAge = 600, art = 'text', erzwingen = false } = {}) {
  const t0 = performance.now();
  const p = `/proxy?u=${encodeURIComponent(url)}&maxAge=${erzwingen ? 0 : maxAge}`;
  let r;
  try {
    r = await fetch(p, { cache: 'no-store' });
  } catch (e) {
    protokoll.push({ url, ok: false, ms: performance.now() - t0, fehler: 'Brücke nicht erreichbar' });
    throw new NetzFehler('Keine Verbindung zur App-Brücke', url, 0);
  }
  const stand = r.headers.get('X-RW-Stand');
  const veraltet = r.headers.get('X-RW-Veraltet') === '1';
  const hinweis = r.headers.get('X-RW-Fehler') ? decodeURIComponent(r.headers.get('X-RW-Fehler')) : null;
  const bytes = Number(r.headers.get('X-RW-Bytes') || 0);
  const ausCache = r.headers.get('X-RW-Cache') === '1';
  if (!r.ok) {
    const text = await r.text().catch(() => '');
    protokoll.push({ url, ok: false, status: r.status, ms: performance.now() - t0, fehler: text.slice(0, 200) });
    throw new NetzFehler(text || `HTTP ${r.status}`, url, r.status);
  }
  let daten;
  if (art === 'json') daten = await r.json();
  else if (art === 'bytes') daten = new Uint8Array(await r.arrayBuffer());
  else daten = await r.text();
  protokoll.push({ url, ok: true, ms: performance.now() - t0, bytes, ausCache, veraltet });
  return { daten, stand: stand ? new Date(stand) : new Date(), veraltet, hinweis, ausCache, bytes };
}
