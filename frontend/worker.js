// The build supplies an explicit list of public files for this chat version.
self.addEventListener("install", (event) =>
  event.waitUntil(
    caches
      .open(version)
      .then((cache) => cache.addAll(assets.map((path) => new Request(path, { cache: "reload" })))),
  ),
)
self.addEventListener("activate", (event) =>
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (key.startsWith("dg-shell-") && key !== version) await caches.delete(key)
      await self.clients.claim()
    })(),
  ),
)
self.addEventListener("fetch", (event) => {
  const request = event.request,
    url = new URL(request.url)
  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    url.search ||
    !assets.includes(url.pathname)
  )
    return
  event.respondWith(
    caches.open(version).then(async (cache) => (await cache.match(url.pathname)) || fetch(request)),
  )
})
