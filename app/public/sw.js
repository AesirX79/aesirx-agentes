// Abre la app sin conexión. Primero la red, para tener siempre la última versión. Aesirx
const CACHE = 'nucleo-1';
const BASE = ['/', '/estilo.css', '/app.js', '/nucleo.js', '/esquema.js', '/manifest.webmanifest', '/fuentes/sora.woff2', '/fuentes/figtree.woff2',
  '/emblemas/gaia.svg', '/emblemas/avad.svg', '/emblemas/aloy.svg', '/emblemas/demeter.svg', '/iconos/icono.svg', '/iconos/192.png'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASE))); });
self.addEventListener('activate', e => e.waitUntil((async () => {
  for (const k of await caches.keys()) if (k !== CACHE) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/')) return;
  const clave = e.request.mode === 'navigate' ? '/' : u.pathname;
  e.respondWith((async () => {
    const c = await caches.open(CACHE), guardado = await c.match(clave);
    const red = fetch(e.request).then(r => { if (r.ok) c.put(clave, r.clone()); return r; });
    if (!guardado) return red;
    red.catch(() => {});
    // Con mala cobertura no se espera más de 2 segundos.
    return Promise.race([red, new Promise(ok => setTimeout(() => ok(guardado), 2000))]).catch(() => guardado);
  })());
});
