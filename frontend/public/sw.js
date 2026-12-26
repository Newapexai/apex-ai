/* Keeps the app usable when the PC cannot be reached: the interface comes from the cache and the last
   answers of the reading endpoints are shown with their real age. Nothing that changes data is ever cached. */
const SHELL = 'apex-shell-v1';
const DATA = 'apex-data-v1';
const MAX_ANSWERS = 120;
// Never stored: live streams, access control, downloads and anything about devices or keys.
const PRIVATE = /^\/api\/(events|access\/(?!me$)|backup|export|push|providers|search|openapi)/;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(SHELL)
      .then((c) => c.addAll(['/', '/manifest.webmanifest', '/icon.svg', '/icon-192.png']))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL && k !== DATA).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function page(request) {
  const cache = await caches.open(SHELL);
  try {
    const fresh = await fetch(request);
    // A download, such as the certificate, must not replace the start page.
    if (fresh.ok && fresh.headers.get('content-type')?.startsWith('text/html')) cache.put('/', fresh.clone());
    return fresh;
  } catch {
    return (await cache.match('/')) ?? Response.error();
  }
}

async function asset(request) {
  const cache = await caches.open(SHELL);
  const hit = await cache.match(request);
  if (hit) return hit;
  const fresh = await fetch(request);
  if (fresh.ok) {
    cache.put(request, fresh.clone());
    // Files of earlier versions are no longer referenced.
    const keys = await cache.keys();
    const old = keys.filter((k) => new URL(k.url).pathname.startsWith('/assets/'));
    if (old.length > 80) await Promise.all(old.slice(0, old.length - 80).map((k) => cache.delete(k)));
  }
  return fresh;
}

async function answer(request) {
  const cache = await caches.open(DATA);
  try {
    const fresh = await fetch(request);
    if (fresh.ok) {
      cache.put(request, fresh.clone());
      const keys = await cache.keys();
      if (keys.length > MAX_ANSWERS) await Promise.all(keys.slice(0, keys.length - MAX_ANSWERS).map((k) => cache.delete(k)));
    }
    // A device that lost its access must not keep reading old answers.
    if (fresh.status === 401) await caches.delete(DATA);
    return fresh;
  } catch (error) {
    const last = await cache.match(request);
    if (!last) throw error;
    const headers = new Headers(last.headers);
    headers.set('x-apex-offline', '1');
    return new Response(last.body, { status: 200, headers });
  }
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) {
    if (!PRIVATE.test(url.pathname)) event.respondWith(answer(request));
  } else if (request.mode === 'navigate') event.respondWith(page(request));
  else if (url.pathname.startsWith('/assets/') || /\.(png|svg|webmanifest)$/.test(url.pathname)) event.respondWith(asset(request));
});

self.addEventListener('push', (event) => {
  let message = {};
  try {
    message = event.data?.json() ?? {};
  } catch {
    /* an unreadable message still has to show a notification */
  }
  event.waitUntil(self.registration.showNotification(message.title ?? 'APEX AI', { body: message.body ?? '', icon: '/icon-192.png', badge: '/icon-192.png', data: { link: message.link ?? '/' } }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const link = event.notification.data?.link ?? '/';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(async (windows) => {
      const open = windows[0];
      if (!open) return self.clients.openWindow(link);
      await open.focus();
      return open.navigate(link).catch(() => undefined);
    }),
  );
});
