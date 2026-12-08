// Offline cache for the app shell and data. Observation data and map tiles still need a connection.
const V = "ethno-v13";
const SHELL = ["./", "index.html", "style.css", "app.js", "media.js", "manifest.json", "themes.js", "explore.js", "relief.js", "icons/icon-192.png", "icons/icon-512.png", "icons/icon.svg", "vendor/leaflet/leaflet.js", "vendor/leaflet/leaflet.css",
  "data/regions.json", "wiki/index.json",
  "wiki/home.md", "wiki/design.md", "wiki/lenape-plant-uses.md", "wiki/bow-woods.md", "wiki/cordage-and-fiber.md", "wiki/famine-foods.md",
  "wiki/franklin-sterling-hill.md", "wiki/fossil-hunting.md", "wiki/mines-and-quarries.md", "wiki/herbaria-and-collections.md",
  "wiki/gardens-and-legacy-plantings.md", "wiki/native-use-classes.md", "themes/styles/unigrid.css", "themes/styles/topo.css", "themes/styles/night.css", "themes/styles/lamplight.css"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(V).then((c) => c.addAll(SHELL))));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== V).map((k) => caches.delete(k))))));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (u.origin !== location.origin) return; // live APIs and tiles go straight to the network
  // Network first so updates arrive; fall back to the cache offline.
  e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(V).then((c) => c.put(e.request, copy)); return r; })
    .catch(() => caches.match(e.request)));
});
