const C='sl-v1',A=['/','/app.js','/style.css','/icon.svg','/manifest.webmanifest'];
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(A))));
self.addEventListener('fetch',e=>{if(e.request.url.includes('/api/'))return;
e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))});
