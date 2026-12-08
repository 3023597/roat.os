// Einstellungen und Orte dauerhaft speichern: GET/PUT /store/<name>.json
// (App: %LOCALAPPDATA%\RobertsWetter\daten\, Testmodus: Dev-Server bzw. Arbeitsspeicher).
const fluechtig = new Map();

export async function laden(name, standard) {
  try {
    const r = await fetch(`/store/${encodeURIComponent(name)}.json`, { cache: 'no-store' });
    if (r.ok) { const t = await r.text(); if (t.trim()) return { ...standard, ...JSON.parse(t) }; }
  } catch { /* Brücke fehlt -> Arbeitsspeicher */ }
  if (fluechtig.has(name)) return { ...standard, ...fluechtig.get(name) };
  return structuredClone(standard);
}

export async function speichern(name, daten) {
  fluechtig.set(name, structuredClone(daten));
  try {
    await fetch(`/store/${encodeURIComponent(name)}.json`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(daten, null, 2) });
  } catch { /* nur im Arbeitsspeicher */ }
}

// Native Funktionen des Windows-Teils (Tray, Benachrichtigung, Autostart, Standort). Im Browser: stilles No-op.
export async function nativ(befehl, daten = null) {
  try {
    const r = await fetch(`/native/${befehl}`, { method: daten ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: daten ? JSON.stringify(daten) : undefined, cache: 'no-store' });
    if (!r.ok) return null;
    const t = await r.text();
    return t ? JSON.parse(t) : {};
  } catch { return null; }
}
