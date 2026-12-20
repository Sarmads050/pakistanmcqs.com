/* Pakistan MCQs service worker: lets the site open fast and work offline after the first visit. */
var CACHE = "pm-__VERSION__";
var CORE = ["./", "assets/style.css", "assets/app.js", "assets/all.json", "random-test/", "mistakes/", "manifest.webmanifest"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(CORE); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener("fetch", function (e) {
  var req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  var isPage = req.mode === "navigate" || /\.json$/.test(new URL(req.url).pathname);
  if (isPage) {
    // pages and data: try the internet first (fresh MCQs), use the saved copy when offline
    e.respondWith(fetch(req).then(function (res) {
      var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, copy); }); return res;
    }).catch(function () {
      return caches.match(req).then(function (r) { return r || caches.match("./"); });
    }));
  } else {
    // css, js, images: saved copy first, update in the background
    e.respondWith(caches.match(req).then(function (r) {
      var net = fetch(req).then(function (res) {
        var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, copy); }); return res;
      }).catch(function () { return r; });
      return r || net;
    }));
  }
});
