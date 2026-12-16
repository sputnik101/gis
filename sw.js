/* Service worker «Дойдуки»: оболочка приложения офлайн, карта — по мере просмотра.
   Версию менять вместе с APP_VERSION: старые кеши удаляются при активации. */
const V = '0.8.28';
const SHELL = 'gis-shell-' + V;
const RUNTIME = 'gis-runtime-' + V;
const INDEX = new URL('index.html', self.registration.scope).href;
const SHELL_URLS = [
  './', 'index.html', 'manifest.json',
  'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png', 'icons/apple-touch-icon.png',
  'vendor/maplibre-gl.js', 'vendor/maplibre-gl.css',
  'data/entrances.json', 'data/metro-moscow.json', 'data/metro-transfers.json',
  'data/crossings.json', 'data/lamps.json', 'data/unlit.json', 'data/izmailovo-walk.json',
  'data/metro-cars.json', 'data/moscow-green.json', 'data/moscow-route.json',
  'map/style.json',
  'map/sprites/ofm.json', 'map/sprites/ofm.png', 'map/sprites/ofm@2x.json', 'map/sprites/ofm@2x.png'
];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(SHELL);
    await c.addAll(SHELL_URLS);
    self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keep = new Set([SHELL, RUNTIME]);
    for(const k of await caches.keys()) if(!keep.has(k)) await caches.delete(k);
    await self.clients.claim();
  })());
});

async function trim(cache, max){
  const keys = await cache.keys();
  if(keys.length > max) await Promise.all(keys.slice(0, keys.length - max).map(k => cache.delete(k)));
}
async function stash(name, req, res){
  try{
    const c = await caches.open(name);
    await c.put(req, res.clone());
    await trim(c, name === RUNTIME ? 800 : 60);
  }catch(e){}
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if(req.method !== 'GET') return;
  const url = new URL(req.url);
  if(url.origin !== location.origin) return;

  // Страницы: сначала сеть, офлайн — сохранённая оболочка
  if(req.mode === 'navigate'){
    e.respondWith((async () => {
      try{ const r = await fetch(req); if(r.ok) stash(SHELL, INDEX, r); return r; }
      catch(e){ return (await caches.match(INDEX)) || (await caches.match('./')) || Response.error(); }
    })());
    return;
  }

  // Карта: кусочки, шрифты, значки — сначала кеш
  if(/\/map\/(tiles|fonts|sprites)\//.test(url.pathname)){
    e.respondWith((async () => {
      const hit = await caches.match(req);
      if(hit) return hit;
      const r = await fetch(req);
      if(r.ok) stash(RUNTIME, req, r);
      return r;
    })().catch(() => Response.error()));
    return;
  }

  // Всё остальное: кеш, затем сеть, ответ обновляет кеш
  e.respondWith((async () => {
    const hit = await caches.match(req);
    if(hit) return hit;
    const r = await fetch(req);
    if(r.ok) stash(RUNTIME, req, r);
    return r;
  })().catch(() => Response.error()));
});
