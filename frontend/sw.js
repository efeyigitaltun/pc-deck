const CACHE_NAME = "pc-kontrol-shell-v40";
const APP_SHELL = [
  "/",
  "/style.css?v=40",
  "/widgets.css?v=40",
  "/app.js?v=40",
  "/desktop-tools.js?v=40",
  "/widgets.js?v=40",
  "/widget-layout.js?v=40",
  "/device-batteries.js?v=40",
  "/pomodoro-notifications.js?v=40",
  "/weather-effects.js?v=40",
  "/assets/weather/sun.jpg",
  "/assets/weather/cloud.jpg",
  "/assets/weather/rain.jpg",
  "/assets/weather/snow.jpg",
  "/assets/weather/storm.jpg",
  "/assets/weather/fog.jpg",
  "/assets/weather/night.jpg",
  "/assets/scenes/forest.mp4",
  "/assets/scenes/forest.jpg",
  "/assets/scenes/fireplace.mp4",
  "/assets/scenes/fireplace.jpg",
  "/assets/scenes/campfire.mp4",
  "/assets/scenes/campfire.jpg",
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

async function sceneRange(response, range) {
  const data = await response.arrayBuffer();
  const match = /^bytes=(\d*)-(\d*)$/.exec(range || "");
  if (!match || (!match[1] && !match[2])) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${data.byteLength}` } });
  const start = match[1] ? Number(match[1]) : Math.max(0, data.byteLength - Number(match[2]));
  const end = Math.min(data.byteLength - 1, match[1] && match[2] ? Number(match[2]) : data.byteLength - 1);
  if (start > end || start >= data.byteLength) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${data.byteLength}` } });
  return new Response(data.slice(start, end + 1), { status: 206, headers: { "Content-Type": "video/mp4", "Content-Length": String(end - start + 1), "Accept-Ranges": "bytes", "Content-Range": `bytes ${start}-${end}/${data.byteLength}` } });
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) return;
  if (url.pathname.startsWith("/assets/scenes/") && url.pathname.endsWith(".mp4") && request.headers.has("range")) {
    event.respondWith(caches.match(url.pathname).then(cached => cached ? sceneRange(cached, request.headers.get("range")) : fetch(request)));
    return;
  }

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok && response.status !== 206) {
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
