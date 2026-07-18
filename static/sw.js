// Service worker: cache vỏ ứng dụng để mở nhanh & offline giao diện.
// KHÔNG cache /api (tải video phải luôn gọi server).
const CACHE = "taivideo-v1";
const SHELL = ["./", "index.html", "manifest.json", "icon-192.png", "icon-512.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  // Bỏ qua API và request không phải GET
  if (e.request.method !== "GET" || url.pathname.includes("/api/")) return;
  e.respondWith(
    caches.match(e.request).then(hit => hit || fetch(e.request).catch(() => caches.match("index.html")))
  );
});
