// Datos del móvil: cifrado, almacén local y sincronización. Firma: Aesirx
const enc = new TextEncoder(), dec = new TextDecoder();
const aB64 = b => btoa(Array.from(new Uint8Array(b), x => String.fromCharCode(x)).join('')).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const deB64 = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
export const claveValida = c => /^AX1-[\w-]{43}$/.test(c || '');

async function abrirCifra(clave) {
  const m = await crypto.subtle.importKey('raw', deB64(clave.slice(4)), 'HKDF', false, ['deriveBits', 'deriveKey']);
  const p = uso => ({ name: 'HKDF', hash: 'SHA-256', salt: new Uint8Array(32), info: enc.encode('aesirx-nucleo/' + uso) });
  return {
    token: aB64(await crypto.subtle.deriveBits(p('acceso'), m, 256)),
    aes: await crypto.subtle.deriveKey(p('cifrado'), m, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']), // no se puede extraer
  };
}
async function cerrar(uid, obj) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const c = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData: enc.encode(uid) }, acceso.aes, enc.encode(JSON.stringify(obj))));
  const t = new Uint8Array(12 + c.length); t.set(iv); t.set(c, 12);
  return aB64(t);
}
async function destapar(uid, txt) {
  const b = deB64(txt);
  return JSON.parse(dec.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b.slice(0, 12), additionalData: enc.encode(uid) }, acceso.aes, b.slice(12))));
}

// ---------------------------------------------------------------- almacén
let db, acceso = null, rev = 0;
export const registros = new Map(); // uid → { uid, hoja, datos, base, rev, sucio, borrado }
export const estado = { fase: 'inicio', ultima: null, error: null };
const oyentes = new Set();
export const alCambiar = f => oyentes.add(f);
const avisar = () => oyentes.forEach(f => f());
const pet = r => new Promise((ok, mal) => { r.onsuccess = () => ok(r.result); r.onerror = () => mal(r.error); });
function escribir(f) {
  return new Promise((ok, mal) => {
    const t = db.transaction(['registros', 'meta'], 'readwrite');
    f(t.objectStore('registros'), t.objectStore('meta'));
    t.oncomplete = ok; t.onerror = t.onabort = () => mal(t.error);
  });
}
export async function iniciar() {
  const r = indexedDB.open('nucleo-aesirx', 1);
  r.onupgradeneeded = () => { r.result.createObjectStore('registros', { keyPath: 'uid' }); r.result.createObjectStore('meta'); };
  db = await pet(r);
  const t = db.transaction(['registros', 'meta']);
  const [todos, a, v, u] = await Promise.all([pet(t.objectStore('registros').getAll()), pet(t.objectStore('meta').get('acceso')), pet(t.objectStore('meta').get('rev')), pet(t.objectStore('meta').get('ultima'))]);
  todos.forEach(x => registros.set(x.uid, x));
  acceso = a || null; rev = v || 0; estado.ultima = u || null;
  estado.fase = acceso ? 'listo' : 'sin-clave';
}
export const emparejado = () => !!acceso;
export async function emparejar(clave) {
  const antes = acceso, nuevo = await abrirCifra(clave);
  acceso = nuevo;
  try { await llamar({ accion: 'sync', desde: Number.MAX_SAFE_INTEGER }); } catch (e) { acceso = antes; throw e; }
  rev = 0;
  await escribir((_, m) => { m.put(acceso, 'acceso'); m.put(0, 'rev'); });
  navigator.storage?.persist?.();
  estado.fase = 'listo'; estado.error = null;
  await sincronizar();
}
export async function olvidar() {
  await escribir((r, m) => { r.clear(); m.clear(); });
  registros.clear(); acceso = null; rev = 0; estado.fase = 'sin-clave'; estado.ultima = null;
}

// ----------------------------------------------------------- sincronización
async function llamar(cuerpo) {
  let r;
  try {
    r = await fetch('/api/nucleo', { method: 'POST', headers: { authorization: 'Bearer ' + acceso.token, 'content-type': 'application/json' }, body: JSON.stringify(cuerpo), signal: AbortSignal.timeout(25000) });
  } catch { throw Object.assign(new Error('Sin conexión'), { tipo: 'red' }); }
  if (r.ok) return r.json();
  const e = (await r.json().catch(() => ({}))).error;
  if (e === 'acceso') throw Object.assign(new Error('La clave ha cambiado o no es correcta'), { tipo: 'clave' });
  throw Object.assign(new Error(e === 'sin-configurar' ? 'Falta configurar el núcleo en tu PC' : `El núcleo no responde bien (${r.status})`), { tipo: 'servidor' });
}
const iguales = (a, b) => { const k = new Set([...Object.keys(a || {}), ...Object.keys(b || {})]); return [...k].every(x => (a || {})[x] === (b || {})[x]); };
function fusionar(base, mio, suyo) { // campo a campo; lo editado en este móvil manda
  const b = base || {}, out = {};
  for (const k of new Set([...Object.keys(b), ...Object.keys(mio), ...Object.keys(suyo)])) {
    const v = mio[k] === b[k] ? suyo[k] : mio[k];
    if (v !== undefined && v !== null) out[k] = v;
  }
  return out;
}
let enCurso = null, otraVez = false;
export function sincronizar() {
  if (!acceso) return Promise.resolve();
  if (enCurso) { otraVez = true; return enCurso; }
  return enCurso = (async () => {
    estado.fase = 'sincronizando'; avisar();
    try {
      do { otraVez = false; await vuelta(); } while (otraVez);
      estado.fase = 'listo'; estado.error = null; estado.ultima = Date.now();
      await escribir((_, m) => m.put(estado.ultima, 'ultima'));
    } catch (e) { estado.fase = e.tipo === 'red' ? 'sin-red' : 'error'; estado.error = e; if (!e.tipo) console.error(e); }
    enCurso = null; avisar();
  })();
}
async function vuelta() {
  for (let i = 0; i < 40; i++) {
    const lote = [...registros.values()].filter(x => x.sucio).slice(0, 100).map(x => ({ x, foto: x.datos, borrado: !!x.borrado, base: x.rev }));
    const cambios = await Promise.all(lote.map(async l => ({ uid: l.x.uid, base: l.base, ...(l.borrado ? { b: true } : { d: await cerrar(l.x.uid, { hoja: l.x.hoja, datos: l.foto }) }) })));
    const r = await llamar({ accion: 'sync', desde: rev, cambios });
    const abiertos = await Promise.all(r.registros.map(async y => ({ ...y, dato: y.b ? null : await destapar(y.uid, y.d) })));
    const poner = [], quitar = [];
    for (const y of abiertos) {
      const x = registros.get(y.uid);
      if (!y.dato) {
        if (x && x.sucio && !x.borrado) { x.base = null; x.rev = y.r; poner.push(x); } // editado aquí: se conserva
        else if (x) { registros.delete(y.uid); quitar.push(y.uid); }
        continue;
      }
      const { hoja, datos } = y.dato;
      const z = x?.sucio && !(x.borrado && !iguales(datos, x.base)) ? { ...x, datos: x.borrado ? x.datos : fusionar(x.base, x.datos, datos) } : { uid: y.uid, hoja, datos };
      Object.assign(z, { base: datos, rev: y.r });
      z.sucio = !!z.borrado || !iguales(z.datos, datos);
      registros.set(y.uid, z); poner.push(z);
    }
    for (const l of lote) {
      const n = r.aceptados[l.x.uid], x = registros.get(l.x.uid);
      if (!n || !x) continue;
      if (l.borrado) { registros.delete(x.uid); quitar.push(x.uid); continue; }
      x.base = l.foto; x.rev = n; x.sucio = !!x.borrado || !iguales(x.datos, l.foto);
      poner.push(x);
    }
    rev = r.rev;
    await escribir((s, m) => { poner.forEach(x => s.put(x)); quitar.forEach(u => s.delete(u)); m.put(rev, 'rev'); });
    if (abiertos.length) avisar();
    if (!r.mas && ![...registros.values()].some(x => x.sucio)) return;
  }
}

// ------------------------------------------------------------------ edición
const uidNuevo = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), b => b.toString(16).padStart(2, '0')).join('');
export async function guardar(uid, hoja, datos) {
  const x = registros.get(uid) || { uid: uidNuevo(), hoja, base: null, rev: 0 };
  const limpio = Object.fromEntries(Object.entries(datos).filter(([, v]) => v !== '' && v !== null && v !== undefined));
  x.datos = limpio; x.sucio = true; delete x.borrado;
  registros.set(x.uid, x);
  await escribir(s => s.put(x));
  avisar(); sincronizar();
  return x.uid;
}
export async function borrar(uid) {
  const x = registros.get(uid);
  if (!x) return;
  x.borrado = true; x.sucio = true;
  await escribir(s => s.put(x));
  avisar(); sincronizar();
}
export async function recuperar(uid, copia) {
  const x = registros.get(uid);
  if (x) { delete x.borrado; x.sucio = !iguales(x.datos, x.base); await escribir(s => s.put(x)); avisar(); sincronizar(); }
  else await guardar(null, copia.hoja, copia.datos);
}
export const de = hoja => [...registros.values()].filter(x => x.hoja === hoja && !x.borrado);
export const pendientes = () => [...registros.values()].filter(x => x.sucio).length;
