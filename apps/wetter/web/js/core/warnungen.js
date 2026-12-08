// Amtliche DWD-Warnungen aus dem WFS-Layer dwd:Warnungen_Gemeinden (Punktabfrage, Achsenfolge lat lon).
export const STUFEN = [
  { stufe: 0, name: 'Vorabinformation', farbe: '#9E9E9E' },
  { stufe: 1, name: 'Wetterwarnung', farbe: '#FFEB3B' },
  { stufe: 2, name: 'Markante Wetterwarnung', farbe: '#FB8C00' },
  { stufe: 3, name: 'Unwetterwarnung', farbe: '#E53935' },
  { stufe: 4, name: 'Extremes Unwetter', farbe: '#880E4F' },
];
const SEV = { Minor: 1, Moderate: 2, Severe: 3, Extreme: 4 };

export function parseWarnungen(json, jetzt = new Date()) {
  const feats = Array.isArray(json?.features) ? json.features : [];
  const gesehen = new Set();
  const out = [];
  for (const f of feats) {
    const p = f.properties || {};
    if (!p.EVENT || p.MSGTYPE === 'Cancel' || p.STATUS === 'Test') continue;
    const id = p.IDENTIFIER || (p.EVENT + p.ONSET);
    if (gesehen.has(id)) continue; gesehen.add(id);
    const ende = p.EXPIRES ? new Date(p.EXPIRES) : null;
    if (ende && ende < jetzt) continue;
    const vorab = p.URGENCY === 'Future';
    const stufe = vorab ? 0 : (SEV[p.SEVERITY] ?? 1);
    const rgb = String(p.EC_AREA_COLOR || '').split(/\s+/).map(Number);
    const farbe = rgb.length === 3 && rgb.every(Number.isFinite) ? `rgb(${rgb.join(',')})` : STUFEN[stufe].farbe;
    out.push({
      id, ereignis: titelFall(p.EVENT), stufe, stufenName: STUFEN[stufe].name, farbe, gruppe: p.EC_GROUP || '',
      beginn: p.ONSET ? new Date(p.ONSET) : null, ende, ueberschrift: p.HEADLINE || '', text: p.DESCRIPTION || '', hinweis: p.INSTRUCTION || '',
      parameter: p.PARAMETERNAME ? `${p.PARAMETERNAME}: ${p.PARAMETERVALUE || ''}` : '', gebiet: p.AREADESC || p.NAME || '', vorab,
    });
  }
  out.sort((a, b) => b.stufe - a.stufe || (a.beginn - b.beginn));
  return out;
}

function titelFall(s) { // "STURMBÖEN" -> "Sturmböen", "LEICHTER SCHNEEFALL" -> "Leichter Schneefall"
  return String(s).toLowerCase().replace(/(^|\s)\S/g, x => x.toUpperCase());
}

export function hoechsteStufe(liste) { return liste.reduce((m, w) => Math.max(m, w.stufe), -1); }
