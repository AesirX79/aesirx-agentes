// Núcleo de sincronización. Solo guarda datos ya cifrados: aquí nunca llega la clave.
// Firma: Aesirx
import { createHash, timingSafeEqual } from 'node:crypto';
import { getStore } from '@netlify/blobs';

const MAX_CAMBIOS = 500, MAX_DATO = 40_000, PAGINA = 3000;
const json = (o, status = 200) => Response.json(o, { status, headers: { 'cache-control': 'no-store' } });
const huella = t => createHash('sha256').update(t).digest('hex');
const igual = (a, b) => a.length === b.length && timingSafeEqual(Buffer.from(a), Buffer.from(b));
const esHash = h => typeof h === 'string' && /^[0-9a-f]{64}$/.test(h);
const valido = c => c && typeof c.uid === 'string' && /^[\w-]{8,40}$/.test(c.uid)
  && (c.b === true || (typeof c.d === 'string' && c.d.length <= MAX_DATO));

export default async req => {
  if (req.method !== 'POST') return json({ error: 'metodo' }, 405);
  const token = (req.headers.get('authorization') || '').replace(/^Bearer /, '');
  if (token.length < 40) return json({ error: 'acceso' }, 401);
  let p;
  try { p = await req.json(); } catch { return json({ error: 'json' }, 400); }
  const almacen = getStore({ name: 'aesirx-nucleo', consistency: 'strong' });

  // Escritura optimista: si otro dispositivo guardó a la vez, se repite con lo último.
  for (let intento = 0; intento < 6; intento++) {
    const leido = await almacen.getWithMetadata('nucleo', { type: 'json' });
    const n = leido?.data;

    if (p.accion === 'reclamar') {
      // El primero que llega se queda el núcleo; después solo entra quien tenga su clave.
      if (n) return igual(n.hash, huella(token)) ? json({ ok: true, rev: n.rev }) : json({ error: 'ocupado' }, 409);
      const { modified } = await almacen.setJSON('nucleo', { hash: huella(token), rev: 0, registros: {} }, { onlyIfNew: true });
      if (modified) return json({ ok: true, rev: 0 });
      continue;
    }
    if (!n) return json({ error: 'sin-configurar' }, 404);
    if (!igual(n.hash, huella(token))) return json({ error: 'acceso' }, 401);

    if (p.accion === 'rotar') {
      if (!esHash(p.hash) || !Array.isArray(p.registros) || !p.registros.every(valido)) return json({ error: 'datos' }, 400);
      if (p.rev !== n.rev) return json({ error: 'desfasado', rev: n.rev }, 409);
      const r = {};
      let rev = n.rev;
      for (const c of p.registros) r[c.uid] = c.b ? { r: ++rev, b: true } : { r: ++rev, d: c.d };
      const { modified } = await almacen.setJSON('nucleo', { hash: p.hash, rev, registros: r }, { onlyIfMatch: leido.etag });
      if (modified) return json({ ok: true, rev });
      continue;
    }

    if (p.accion !== 'sync') return json({ error: 'accion' }, 400);
    const cambios = p.cambios ?? [], desde = Number(p.desde) || 0;
    if (!Array.isArray(cambios) || cambios.length > MAX_CAMBIOS || !cambios.every(valido)) return json({ error: 'datos' }, 400);
    const aceptados = {};
    for (const c of cambios) {
      if ((n.registros[c.uid]?.r ?? 0) !== (Number(c.base) || 0)) continue; // conflicto: lo resuelve el dispositivo
      n.registros[c.uid] = c.b ? { r: ++n.rev, b: true } : { r: ++n.rev, d: c.d };
      aceptados[c.uid] = n.rev;
    }
    if (Object.keys(aceptados).length) {
      const { modified } = await almacen.setJSON('nucleo', n, { onlyIfMatch: leido.etag });
      if (!modified) continue;
    }
    const nuevos = Object.entries(n.registros).filter(([uid, x]) => x.r > desde && !(uid in aceptados)).sort((a, b) => a[1].r - b[1].r);
    const pagina = nuevos.slice(0, PAGINA), mas = nuevos.length > PAGINA;
    return json({ rev: mas ? pagina.at(-1)[1].r : n.rev, mas, aceptados, registros: pagina.map(([uid, x]) => ({ uid, ...x })) });
  }
  return json({ error: 'ocupado-reintenta' }, 503);
};

export const config = {
  path: '/api/nucleo',
  rateLimit: { windowLimit: 90, windowSize: 60, aggregateBy: ['ip', 'domain'] },
};
