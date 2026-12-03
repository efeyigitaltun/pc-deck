const CACHE_NAME = "pc-kontrol-shell-v35";
const APP_SHELL = [
  "/",
  "/style.css?v=35",
  "/widgets.css?v=35",
  "/app.js?v=35",
  "/desktop-tools.js?v=35",
  "/widgets.js?v=35",
  "/assets/scenes/forest.svg",
  "/assets/scenes/fireplace.svg",
  "/assets/scenes/campfire.svg",
  "/manifest.json",
  "/icon.svg",
  "/assets/icons/discord.svg",
  "/assets/icons/steam.svg",
  "/assets/icons/epicgames.svg",
  "/assets/icons/operagx.svg",
  "/assets/icons/spotify.svg",
  "/assets/icons/youtube.svg",
  "/assets/icons/twitch.svg",
  "/assets/icons/obsstudio.svg",
  "/assets/icons/whatsapp.svg",
  "/assets/icons/vscode.svg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys
        .filter((key) => key !== CACHE_NAME)
        .map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(request);
        if (cached) return cached;
        if (request.mode === "navigate") {
          return (await caches.match("/")) || Response.error();
        }
        return Response.error();
      })
  );
});
