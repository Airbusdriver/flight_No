const CACHE = "ke-lookup-v6";   // 데이터·화면을 바꿔 배포할 때 v2, v3 ... 로 올리기
const FILES = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k.startsWith("ke-lookup-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // 주소창 이동·새로고침: 항상 캐시된 index.html을 먼저 내줌 (오프라인에서도 흰 화면/연결 오류 없음)
  if (req.mode === "navigate") {
    e.respondWith(
      caches.match("./index.html", { ignoreSearch: true }).then((hit) => hit || fetch(req))
    );
    return;
  }
  // 자동 갱신 데이터: 네트워크 우선(최신), 오프라인이면 마지막으로 받은 사본
  if (url.pathname.endsWith("/data/live.json")) {
    e.respondWith(
      fetch(req).then((res) => {
        if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
        return res;
      }).catch(() => caches.match(req, { ignoreSearch: true }))
    );
    return;
  }
  // 그 외 파일: 캐시 우선, 없으면 네트워크 후 저장
  e.respondWith(
    caches.match(req, { ignoreSearch: true }).then((hit) => {
      if (hit) return hit;
      return fetch(req).then((res) => {
        if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
        return res;
      });
    })
  );
});
