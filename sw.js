/* TaiGuangLin 電子書 service worker（PWA 離線支援）
 *
 * 策略：
 *  - 靜態資產（電子書 CSS/JS/WASM、字型、vendor、圖片）→ cache-first。
 *  - 電子書與新版問答錄頁面（/wenda2_ebook/、/ebook/、/qa2/ 下的 .html）
 *    與搜尋／內容資料（search_index*.json、/qa2/data/）→ network-first：每次導覽都以 cache:'no-cache'
 *    重驗（GitHub Pages 支援 ETag 條件請求，未變更回 304、近乎零成本），
 *    有網路時永遠拿到最新版——校對後重建、push 上站，使用者「打開」
 *    即是新版，不再需要 Cmd+Shift+R；只有離線才回頭吃快取。
 *    ⚠️ 這裡曾是 stale-while-revalidate（先回快取舊頁、背景才更新）——
 *    部署後第一次打開必然是舊版，正是「要手動強制重新載入」的根因
 *    （2026-10-21 改 network-first）。
 *  - 音檔（.opus/.mp3，/audio/ 另站）→ 網路直連，永不快取（避免佔滿儲存）。
 *  - 其他（根目錄行銷頁等）→ 直接放行，不介入（HTTP 層快取 ≤10 分鐘）。
 *
 * ⚠️ `isAsset()` 對**任何**同源 .js/.css 都回 true（包含 audio_map、audio_map2、audio_map3
 * 這三個審核 UI 的 assets），而靜態資產是 cache-first：改到這些檔案時必須同時換 VERSION，
 * 否則已經裝了 SW 的瀏覽器會繼續吃舊快取、看不到修正。
 * VERSION 換掉 → activate 刪掉舊 cache ＋ clients.claim()。
 *
 * ⚠️ `cacheFirst()` 必須用「完整網址（含 ?v=）」查快取，不可 ignoreSearch：
 * qa2 的 JS/CSS 網址帶內容雜湊 ?v=xxxx（見 tool/qa2/site/build.py），
 * 舊版用 ignoreSearch 會讓新 ?v= 仍命中舊版檔案——HTML 已更新、prepaint.js
 * 卻還是舊版，首繪就拋 TypeError（2027-01-01 事故：.from 已移除、舊 JS 仍讀
 * `.from.hash`），版面也吃到舊 CSS，要 Cmd+Shift+R 才恢復。
 */
'use strict';

var VERSION = 'v1-2027-01-02';
var STATIC_CACHE = 'tgl-ebook-static-' + VERSION;
var PAGES_CACHE = 'tgl-ebook-pages-' + VERSION;
var QA2_ENTRY = ['/qa2/index.html', '/qa2/index_trad.html'];

function isAsset(url) {
  if (url.origin !== location.origin) return false;
  var p = url.pathname;
  if (/^\/(wenda2_ebook\/assets|ebook\/assets|fonts|vendor)\//.test(p)) return true;
  if (/\.(css|js|woff2?|wasm|png|webp|ico|svg)$/.test(p)) return true;
  return false;
}

function isEbookHtml(url) {
  if (url.origin !== location.origin) return false;
  return /^\/(wenda2_ebook|ebook|qa2)\/.*\.html$/.test(url.pathname) ||
         /^\/(wenda2_ebook|ebook|qa2)\/?$/.test(url.pathname);
}

function isDynamicData(url) {
  if (url.origin !== location.origin) return false;
  return /search_index[^/]*\.json$/.test(url.pathname) ||
         /^\/qa2\/data\/.*\.(json|txt)$/.test(url.pathname);
}

function isAudio(url) {
  return /\.(opus|mp3|m4a|wav|ogg)$/.test(url.pathname) || url.pathname.indexOf('/audio/') === 0;
}

/* network-first：先向伺服器重驗（cache:'no-cache' → ETag 條件請求，
 * 未變更回 304、近乎零成本），成功回應同步寫進快取供離線使用；
 * 只有網路失敗（離線）才回頭吃快取。 */
function networkFirst(request, cacheName) {
  return caches.open(cacheName).then(function (cache) {
    return fetch(request, { cache: 'no-cache' }).then(function (resp) {
      if (resp.ok) {
        /* 同步 clone（見 cacheFirst 的說明），put 失敗不影響瀏覽 */
        cache.put(request, resp.clone()).catch(function () {});
        /* 無 hash 的失敗頁也寫進去無妨；hash 不同視同新頁不處理 */
        if (request.url.indexOf('#') === -1) {
          cache.put(new Request(request.url.split('#')[0]), resp.clone()).catch(function () {});
        }
      }
      return resp;
    }).catch(function () {
      return cache.match(request, { ignoreSearch: true }).then(function (cached) {
        return cached || Response.error();
      });
    });
  });
}

function cacheFirst(request) {
  /* 不可 ignoreSearch：帶 ?v= 的資產必須把查詢字串當成快取鍵的一部分 */
  return caches.match(request).then(function (cached) {
    if (cached) return cached;
    return fetch(request).then(function (resp) {
      /* ⚠️ clone 必須在「把 resp 交還頁面」之前同步做：放進 caches.open()
         的非同步回呼裡，等 IDB 開好 cache 時頁面多半已開始消費 body
         （Response 一旦標記 used 就不能 clone）→ TypeError: body is
         already used，資產沒快取到（離線失效）且未處理的 rejection 洗版。
         SW 換版清空快取後每個請求都是 miss，便會大量爆發。 */
      if (resp.ok) {
        var copy = resp.clone();
        caches.open(STATIC_CACHE).then(function (cache) {
          cache.put(request, copy);
        }).catch(function () { /* 快取寫入失敗（如 quota）不影響瀏覽 */ });
      }
      return resp;
    });
  });
}

self.addEventListener('install', function (event) {
  /* 新版問答錄第一次安裝即可離線開啟兩個入口；個別失敗不阻擋 SW 啟用 */
  event.waitUntil(
    caches.open(PAGES_CACHE).then(function (cache) {
      return Promise.all(QA2_ENTRY.map(function (url) {
        return fetch(url, { cache: 'no-cache' }).then(function (resp) {
          return resp.ok ? cache.put(url, resp) : undefined;
        }).catch(function () {});
      }));
    }).then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        if (k.indexOf('tgl-ebook-') === 0 && k.indexOf(VERSION) === -1) return caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function (event) {
  var request = event.request;
  if (request.method !== 'GET') return;
  var url = new URL(request.url);
  if (isAudio(url)) return;                      /* 音檔：網路直連 */
  if (isAsset(url)) { event.respondWith(cacheFirst(request)); return; }
  if (isEbookHtml(url) || isDynamicData(url)) {
    event.respondWith(networkFirst(request, isEbookHtml(url) ? PAGES_CACHE : STATIC_CACHE));
  }
  /* 其他請求不攔截 */
});
