// Minimaler ZIP- und TAR-Leser (ohne Fremdbibliothek).
// ZIP: Größen kommen aus dem Central Directory (DWD-KMZ nutzen Data-Descriptoren, Flag Bit 3).

export async function inflateRaw(bytes) {
  const ds = new DecompressionStream('deflate-raw');
  const stream = new Blob([bytes]).stream().pipeThrough(ds);
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export function zipEintraege(buf) {
  const b = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  let e = b.length - 22;
  const min = Math.max(0, b.length - 22 - 65535);
  while (e >= min && dv.getUint32(e, true) !== 0x06054b50) e--;
  if (e < min) throw new Error('Kein gültiges ZIP/KMZ (End-of-Central-Directory fehlt)');
  const anzahl = dv.getUint16(e + 10, true);
  let p = dv.getUint32(e + 16, true);
  const out = [];
  for (let i = 0; i < anzahl; i++) {
    if (dv.getUint32(p, true) !== 0x02014b50) throw new Error('ZIP-Verzeichnis beschädigt');
    const methode = dv.getUint16(p + 10, true);
    const csize = dv.getUint32(p + 20, true);
    const usize = dv.getUint32(p + 24, true);
    const nlen = dv.getUint16(p + 28, true), elen = dv.getUint16(p + 30, true), klen = dv.getUint16(p + 32, true);
    const lho = dv.getUint32(p + 42, true);
    const name = new TextDecoder().decode(b.subarray(p + 46, p + 46 + nlen));
    out.push({ name, methode, csize, usize, lho });
    p += 46 + nlen + elen + klen;
  }
  return out.map(x => ({
    ...x,
    async daten() {
      const lnlen = dv.getUint16(x.lho + 26, true), lelen = dv.getUint16(x.lho + 28, true);
      const start = x.lho + 30 + lnlen + lelen;
      const roh = b.subarray(start, start + x.csize);
      if (x.methode === 0) return roh.slice();
      if (x.methode === 8) return inflateRaw(roh);
      throw new Error('ZIP-Kompressionsmethode ' + x.methode + ' nicht unterstützt');
    },
  }));
}

export function tarEintraege(buf) {
  const b = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
  const td = new TextDecoder('latin1');
  const out = [];
  let off = 0;
  while (off + 512 <= b.length) {
    const name = td.decode(b.subarray(off, off + 100)).replace(/\0[\s\S]*$/, '');
    if (!name) break;
    const sizeStr = td.decode(b.subarray(off + 124, off + 136)).replace(/\0/g, '').trim();
    const size = parseInt(sizeStr, 8);
    if (!Number.isFinite(size) || size < 0) throw new Error('TAR-Kopf beschädigt');
    if (off + 512 + size > b.length) throw new Error('TAR unvollständig');
    out.push({ name, daten: b.subarray(off + 512, off + 512 + size) });
    off += 512 + Math.ceil(size / 512) * 512;
  }
  return out;
}

export function latin1(bytes) { return new TextDecoder('latin1').decode(bytes); }
