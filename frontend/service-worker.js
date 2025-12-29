// Service Worker for OHSE PWA
const CACHE_NAME = 'ohse-app-v3';
const urlsToCache = [
  '/',
  '/index.html',
  '/login.html',
  '/login',
  '/register.html',
  '/register',
  '/training.html',
  '/training-detail.html',
  '/incident-report.html',
  '/incident-report',
  '/dashboard.html',
  '/dashboard',
  '/admin-dashboard.html',
  '/style.css',
  '/js/app.js',
  '/manifest.json',
  '/icons/icon-72x72.png',
  '/icons/icon-96x96.png',
  '/icons/icon-128x128.png',
  '/icons/icon-192x192.png',
  '/icons/icon-384x384.png',
  '/icons/icon-512x512.png',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js'
];

// Try to map a clean route (e.g. '/login') to a .html file fallback in cache
function tryResolveHtmlFallback(url) {
  try {
    const u = new URL(url);
    let path = u.pathname;
    if (path === '/' || path === '') return caches.match('/index.html');
    // If path ends with '/', try index.html under that folder
    if (path.endsWith('/')) return caches.match(path + 'index.html');
    // If no extension, append .html and try
    if (!path.includes('.')) {
      return caches.match(path + '.html');
    }
    return Promise.resolve(null);
  } catch (err) {
    return Promise.resolve(null);
  }
}

self.addEventListener('install', (event) => {
  console.log('Service Worker installing...');
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(urlsToCache))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  console.log('Service Worker activating...');
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (cacheName !== CACHE_NAME) {
            return caches.delete(cacheName);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request).then((response) => {
      if (response) {
        return response;
      }
      return fetch(event.request).then((fetchResponse) => {
        // If response is valid and same-origin, cache a copy
        if (fetchResponse && fetchResponse.status === 200 && fetchResponse.type === 'basic') {
          const responseToCache = fetchResponse.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseToCache).catch(() => {});
          });
        }
        return fetchResponse;
      }).catch(async (err) => {
        // Network failed; try HTML fallbacks for navigations / clean routes
        if (event.request.mode === 'navigate') {
          const indexCached = await caches.match('/index.html');
          if (indexCached) return indexCached;
        }
        const htmlFallback = await tryResolveHtmlFallback(event.request.url);
        if (htmlFallback) return htmlFallback;

        return new Response('Network error occurred', {
          status: 408,
          headers: { 'Content-Type': 'text/plain' }
        });
      });
    })
  );
});

// Background sync & push handlers (unchanged)
self.addEventListener('sync', (event) => {
    if (event.tag === 'sync-pending-data') {
        event.waitUntil(syncPendingData());
    }
});
self.addEventListener('push', (event) => {
    if (event.data) {
        const data = event.data.json();
        const options = {
            body: data.body,
            icon: '/icons/icon-192x192.png',
            badge: '/icons/icon-72x72.png',
            vibrate: [200, 100, 200],
            tag: 'ohse-notification',
            data: { url: data.url || '/' }
        };
        event.waitUntil(self.registration.showNotification(data.title, options));
    }
});
self.addEventListener('notificationclick', (event) => {
    event.notification.close();
    event.waitUntil(clients.openWindow(event.notification.data.url));
});

async function syncPendingData() {
    console.log('Syncing pending data...');
}
