const CACHE='kroegbaas-static-v1.2-sales16-years-no-group-trial';
const ASSETS=['/style.css','/app.js','/manifest.webmanifest','/assets/kroegbaas-logo-v14.webp','/assets/kb-neon-vinyl.webp','/assets/pub.webp','/assets/neon-pub-bg.webp','/assets/icon-192.png','/assets/icon-512.png','/assets/score-display.ttf'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('kroegbaas-static-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin||!ASSETS.includes(u.pathname)||u.search)return;e.respondWith(fetch(e.request).then(r=>{if(r.ok){const clone=r.clone();caches.open(CACHE).then(c=>c.put(e.request,clone));}return r}).catch(()=>caches.match(e.request)));});
