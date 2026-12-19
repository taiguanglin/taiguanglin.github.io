# Frontend JavaScript Specification

## Purpose

The frontend JS provides all reader interactivity: dark mode, search, reading
toolbar, floating TOC, bookmarks, Q&A actions, and TOC level controls. All
modules execute within a single `DOMContentLoaded` closure and share the same
lexical scope. Cross-module communication is mediated through the `W2E` global
namespace object (defined in `00-base.js`) — assign exported functions to `W2E`
properties rather than relying on implicit global leakage.

## Requirements

### Requirement: Module File Structure
Source JavaScript SHALL be split into ordered module files under
`assets/js/modules/`. Files SHALL be named with a two-digit numeric prefix
(`00-`, `01-`, …) so that lexicographic sort equals execution order.

| File | Responsibility |
|---|---|
| `00-base.js` | `W2E` global namespace, dark mode init, page-type helpers (`isIndexPage`, `isTraditionalChinesePage`, `getText`) |
| `01a-search-init.js` | Search state variables, `activateSearch`, loading/error UI, `loadSearchIndexWithProgress`, Jieba WASM init, `segmentWithJieba` |
| `01b-search-index.js` | `createSearchConfig`, `buildSearchIndexInBatches`, `buildSearchIndexInBatchesWithCache` |
| `01c-search-highlight.js` | `escapeHtml`, `getBestContextForHighlight`, `highlightSearchTerm` |
| `01d-search-perform.js` | `performSearch` (MiniSearch + scope `filter`) + URL-hash mirroring (`#q=…&scope=…` via `history.replaceState`), `displayPagedResults`, `loadMoreResults` |
| `01e-search-ui.js` | `getSearchElements`, `initSearch`, search event bindings (input, scope buttons, clear, collapse, load-more), hash-based search-state restore + auto-activate on back, result items open in new tab |
| `02-reader-ux.js` | Q&A ID generation, reading toolbar, floating TOC creation, action buttons, Q&A action overlays（段落／問答右上角三按鈕順序：分享 → 加入書籤 → 複製，複製固定在最右邊；首頁不出書籤鈕，其餘兩鈕照常。2026-10 長文效能：`.qa-actions` overlay 改 IntersectionObserver 惰性建立——`rootMargin: '600px 0px'` 進入前緣才建、建後 `unobserve`、`dataset.qaActions` 冪等護欄；無 IO 支援時退回全量。按鈕本就只在 hover/focus 顯示、點擊由 04-events 事件代理處理，行為等價而啟動不再 O(全頁段落數)；`position: relative` 定位基準改由 `01a-layout.css` 供給，不得逐塊寫行內 style） |
| `03a-bookmark-data.js` | Bookmark storage/migration, CRUD, chapter detection, visual indicators, `toggleBookmark` |
| `03b-bookmark-render.js` | `showBookmarkAddedFeedback`, `initializeHomepageTOC`（首頁目錄清單的頁內 `#` 跳轉同樣以 `settleInPageAnchor` 收斂）, `renderBookmarkChaptersBatch`, toast messages |
| `03c-bookmark-ui.js` | `renderIndexTOC`, `showBookmarkLoadingIndicator`, `renderBookmarks`, `updateBookmarkCount` |
| `03d-reading-settings.js` | 閱讀設置的**事件接線**（`applyReadingSettings`、`updateFontSize`/`updateLineHeight`/`updateContentWidth`、轉呼叫 `window.W2EReading`）＋跨模組共用的狀態變數（`fontStep`/`fontSize`/`lineHeight`/`contentWidth`，供 02 按鈕狀態與 04 重設讀寫）＋`updateReadingProgress`, `updateCurrentSection`, `showToast`, `copyText`, `handleInitialAnchor`、`settleAnchorTo` 收斂迴圈（先等發動的平滑捲動結束、再短週期重測修正）。`updateCurrentSection` 的側欄自動同步**只捲動 `.floating-toc-content`**（絕不可用 `scrollIntoView`——它連帶捲動視窗，與收斂迴圈互搶造成跳轉閃跳）。**字級引擎本身已搬到 `assets/js/reading-prepaint.js`**（見下），此處不得再留第二份 |
| `04-events.js` | Click delegation, scroll/resize handlers, component initialisation on load. 浮動目錄項點擊以 `scrollIntoView(block:'start')` ＋ `settleInPageAnchor` 收斂；書籤項點擊以 `anchorNeedsHeadroom ? 'start' : 'center'` ＋ `settleAnchorTo`（與 03d 帶錨點載入同規則）——兩者都是「跳到從未渲染的遠處內容」，不收斂會落偏、需點兩三次才定位 |
| `05-search-btn-visibility.js` | Smart show/hide of top/bottom search activation buttons on scroll; binds in-page `#…` anchor clicks to smooth scroll **plus the `settleInPageAnchor` settle loop** — `want` = 目標頂 − `getComputedStyle(el).scrollMarginTop`（含 09c 逐群寫入的經文讓位高度），與 `scrollIntoView(block:'start')` 語義一致；本迴圈同時供 04（浮動目錄項）、03b（首頁目錄清單）直接呼叫，並以 `W2E.settleInPageAnchor` 供隔離 IIFE 模組（16 `.toc-count`、09 lightbox 跳回圖片處）呼叫 |
| `06-toc-collapse.js` | TOC expand/collapse, level display buttons, `renderIndexTOC`, manual expand-state snapshot/restore (`sessionStorage` per book, `data-id` stable keys) |
| `07-floating-controls.js` | Floating TOC level-control panel, scroll/resize synchronisation |
| `08-qa-audio.js` | QA per-segment audio playback: wires `.qa-play` buttons, builds the bottom floating mini-player (seekable progress bar, ±5s skip, play/pause toggle, Bilibili-style volume control — hovering the speaker button shows a popup with a vertical slider persisted in `localStorage`, moving away hides it, clicking the speaker toggles mute/unmute), seeks to each segment's start and auto-stops at its end; shows loading/buffer progress on the play button and mini-player until playback can start. Clicking the player box itself (anywhere except the progress bar, buttons, and volume group — `.qa-player` has `cursor: pointer` so it reads as clickable; drags/selection over the file name/time label do not trigger it, guarded by both press-move distance and `hasTextSelectionInBar()`) scrolls back to the element of the currently playing segment only when that segment is out of view — for a `.qa-pair` both its `.question` and `.answer` must be outside the viewport (either visible ⇒ no jump, since long Q&A legitimately require scrolling); single `.para-block`/`.qa-meta-bar` targets skip when themselves in view — targeting — `.para-block` (講經段落), `article.qa-pair` (答疑段落), the section heading before an opening `.qa-meta-bar`, the closing `.qa-meta-bar` itself, or nearest `.answer`/`.question` — via `scrollIntoView` plus `W2E.settleInPageAnchor` settling |
| `09-image-lightbox.js` | Same-page image lightbox for `img[src*="assets/images/"]`: open original, zoom/pan, prev/next within the HTML page; keyboard Esc/arrows/+/-; isolated IIFE;「跳回圖片所在處」遠跳後經 `W2E.settleInPageAnchor` 收斂 |
| `09b-para-track.js` | 講經「段落跟播」（講經書頁，段落帶 `data-start`/`data-end` 或 `data-para-zero` 時啟動；經 `08-qa-audio.js` 暴露的 `W2E.qaAudio` 掛接）：講次 = 含 `.qa-play` 的 h2，段落歸屬以 **`document.createTreeWalker(document.body)` 的文件順序**劃界（任何 h2 都是講次邊界；h3 小節不打斷歸屬），**不得**退回「h2 的直接兄弟節點」掃描：09c 的 `.sutra-pin-group > .sutra-pin-host` 包層使經文之後的講解段落成為 h2 的孫節點，直接兄弟掃描會整批漏掉（四十二章 L1 只認 24/63 段、L2 起全部漏掉）——沒有任何可跟播段落的講次不建 toggle；講次 h2 旁插入「段落跟播」toggle（`paraTrackEnabled`，預設 ON）— ON 時播放中依 `audio.currentTime` 高亮當前段落（`.para-active`，上一段不做任何視覺改變）並平滑捲動（目標 = min(當前段頂 − 22% 視窗高, 當前段頂 − 上一段高 − 24px)；若目標段落屬於經文置頂 sticky 群，另以「當前段頂 − `W2E.sutraPin.reserveFor(el)` − 24px」為捲動上限，使高亮段落永遠落在停留經文下方不被蓋住，僅段落切換時觸發，timeupdate 節流 250ms）；跟播 ON 時點擊定時段落即播放所屬講次並 seek 至段首，之後一路順播到底（無段末自停；拖選／反白選取文字、點擊段落內按鈕連結時不觸發）；點擊帶 `data-para-zero` 的零長度段（books2ebook 對已校對的 `zero:true` 或 `start==end` 段輸出）時，SHALL 依文件順序略過連續零長度段，從**同講下一個定時段**起點自動播放並立即高亮該段，講尾無下一段時不得播放或跨講；手形游標只掛在**真的可點播**的段落上——建立講次索引時逐段加 `.para-clickable`，CSS 以 `body.para-track-on .para-block.para-clickable` 上 pointer，**不得**改用 `.para-block[data-start]`（有時間 ≠ 會響應，沒有跟播的段落點了沒反應，掛手指頭是假承諾）；isolated IIFE |
| `09c-sutra-pin.js` | 講經「經文置頂」（原經文原尺寸停留，頁面含 `.sutra-text` 時啟動）：向下捲動時讓「即將捲出視窗頂」的那段原經文以原生 `position: sticky; top: 0` 停在視窗最上方——停留中的經文就是原版經文本身（原尺寸、原樣式、無白邊），講解段落從其下方滑過（Confluence 固定表頭概念）。2026-10 起 books2ebook 於建置期即輸出 `.sutra-pin-host`/`.sutra-pin-group` 包層，本模組偵測到既有包層即沿用、跳過 runtime DOM 手術；未包層頁面才 runtime 包法：為每段經文包 host（只包層、不搬動順序），再以「經文 → 下一邊界」包 group 限制 sticky 範圍：邊界 = 下一段經文、任何 h1–h6（章節名/品名小節名）、任何 figure/img 圖片（取文件順序最先者；無邊界則到章節尾）——因此停留中的經文天生不會蓋住下一段經文、章節名或圖片，會遮住之前先讓位歸位（隨畫面捲走），進入新章節亦自然失效。過長（> 55% 視窗高）的經文整段不停留（`.sutra-pin-tall`）；量測為長文效能改為**接近視窗才量**（2026-10）：未量群交 IntersectionObserver（`rootMargin: '100px 0px'`，量一次即退訂，此時經文已被 content-visibility 真實 render、量到實際高度而非 240px 佔位值），已量群記入 `measuredGroups`，經文高度隨閱讀設定（字級／行距／版面寬）、視窗縮放或字型載入改變時只重算已量群（`ResizeObserver` + `<html>/<body>` inline style `MutationObserver` + `document.fonts.ready`）；量測採「先讀完本批高度、再一次寫 class/inline style」分批，避免 read→write 交錯的 layout thrashing；無 IO 支援退回全量。**一個 host 可能含多段經文**（原書常把一段經文縮排切成數段；books2ebook 建置期把連續經文收進同一 host，否則 sticky 的活動範圍只剩經文自身高度＝等於沒有置頂效果）→ host 清單須去重（每段經文對應的 host 以平行陣列 `hostOf` 取得），過長判定與 `--w2e-pin-reserve` 須量 **host 整體高度**（`host.offsetHeight`），不可只量第一段經文。講次 h2 旁「經文置頂」toggle（`sutraPinEnabled`，預設 ON；關閉 → `body.sutra-pin-off` 全部照常捲動）；錨點跳轉（`hashchange`／帶 hash 載入／攔截 `scrollIntoView`）時 `body.sutra-pin-suppress` 短暫停停留避免蓋住跳轉目標；把「停留經文高 + 16px 間隙」寫進群的 `--w2e-pin-reserve`（inline style，與量測同批寫入；置頂關閉或 `.sutra-pin-tall` 時歸零，切換 toggle 時重算；未量群維持 CSS 預設 0px，行為與無置頂頁一致），CSS 據此轉成群內目標的 `scroll-margin-top`，使所有把目標對齊視窗頂的跳轉（外部連結的原生片段錨點導覽、章節錨點、浮動目錄、書籤、`.toc-count` 直跳）都停在停留經文下方；暴露 `W2E.sutraPin.reserveFor(el)`（即時量測回傳「經文高 + 間隙」）供 09b 跟播捲動取捲動上限（高亮段落永遠在停留經文下方）與 03d 錨點讓位使用；**`<body class="no-sutra-pin">` 為選擇退出**（books2ebook 對成書 PDF 轉檔的書——金剛經 心經／圓覺經，`sutra_pin=False`——輸出此 class）：本模組見到即整頁返回，runtime 後備包法也不做（否則建置期省下的包層會在瀏覽器裡被補回來），亦無 toggle／讓位高度，`W2E.sutraPin` 保持未定義；**章首「全文經文」（`.sutra-full`）絕不置頂**（2026-12 修正）：books2ebook 對「文字以章標題開頭」的經文塊（《四十二章經》每章開頭的整章經文）加此標記且建置期不包 host/group，本模組的經文清單以 `:not(.sutra-full)` 選取（runtime 後備包法同樣不包它），否則它會與緊接的第一句重引經文一起停在視窗頂；isolated IIFE |
| `10-search-return.js` | ~~「回到搜尋結果」浮動按鈕~~（2026-09 移除：依賴快照跨分頁複製，出現時機不穩）。現僅保留 index 頁持續快照 `{q, scope, displayed, scrollY}`（`w2eSearchSnapshot`，sessionStorage），供上一頁返回時由 01e 還原查詢、已顯示筆數與捲動位置；另負責**簡繁切換原位恢復**——消化 `/lang-switch.js` 寫入的 `w2e:langjump`（優先同 id 錨點，其次比例，讀完即清） |
| `11-reading-resume.js` | **已移除（2026-10）**：閱讀位置記憶（`w2e:readpos`）與「上次讀到 XX%」提示條功能裁撤；簡繁切換原位恢復由 10 消化 `w2e:langjump` 承接 |
| `13-player-persist.js` | **已移除（2026-12）**：跨頁音檔續播膠囊（含「回到段落」）與 `sessionStorage` 播放快照功能裁撤；編號保留空缺、不重排。一般頁內播放與段落跟播仍由 08／09b 提供 |
| `14-search-plus.js` | 搜尋補強：`/` 或 Ctrl/Cmd+K 啟用並聚焦搜尋框；結果區 ↓/↑ 移動 `.kb-focus`、Enter 開啟、Esc 取消，結果列表重繪（換搜尋/換頁）時以 `MutationObserver`（childList/subtree）重置鍵盤焦點（不得使用已棄用的 `DOMSubtreeModified`）；章節頁帶 `?q=`（01e 開新頁時附加）且有錨點時，於錨點所在區塊以 `<mark class="w2e-hl">` 標出查詢詞 |
| `15-mobile-toc.js` | 行動版目錄操作：≤768px 開啟浮動目錄時鋪 `.w2e-toc-backdrop`（點擊即關）；左緣 ≤28px 起右滑開啟、目錄內左滑關閉。**不**再建立常駐的 `.w2e-backtop` 回到頂端鈕——「回到頂端」只由右下角功能選單（`02-reader-ux.js` 的 `data-action="top"`）提供 |
| `16-jump-share.js` | `.toc-count` 可點：直跳該主題第一則 `.question`（無則退回錨點）；章節頁 h2/h3[id] hover/focus 出現 🔗 錨點鈕複製「頁面#錨點」；跳轉後經 `W2E.settleInPageAnchor` 收斂（隔離 IIFE） |
| `17-theme-pwa.js` | 深色第二面板「墨夜」：`localStorage w2e:darkPalette=neutral` 時 `body.dark-neutral`（防閃爍由模板 prepaint 掛 `<html>` 與 `<body>`——body 級由模板第一個子元素內聯腳本套用，見 html-generation spec）；供 04-events.js 的 `theme-dark-neutral` 動作呼叫；`/wenda2_ebook/`、`/ebook/` 下註冊根 `/sw.js`（PWA 離線） |
| `18-chapter-prefetch.js` | 章節頁預取（2026-10 長文載入效能，只於 `/wenda2_ebook/`、`/ebook/` 作用）：(a) 事件代理——`pointerenter`/`touchstart`/`focusin`（capture）命中同目錄、同語言、副檔名 `.html` 的站內連結即 `fetch`（先 `caches.match`，已有則略過；失敗解鎖允許重試）；(b) 首頁閒置整批——`window load` + `requestIdleCallback`（無 rIC 退 `setTimeout 1200ms`）後，逐一**序列**以 `fetch(…, {priority:'low'})` 預取全部同語言章節頁（fetch 會經 `sw.js` 的 `networkFirst()` 寫入 PAGES_CACHE；2026-10-21 起頁面採 network-first、線上開啟仍會重驗，預取主要保障離線可用），守門：`navigator.connection.saveData` 或 `effectiveType` 為 2g/slow-2g/3g 時不整批（hover 預取不受限）；跨語言 `*_trad.html` 刻意不預取（避免資料量翻倍）；isolated IIFE |
| `19-render-prewarm.js` | 背景預熱（預先渲染，讓向下捲動幾乎不用等待）：`.question`/`.answer`/`.para-block`/`article.qa-pair` 為 `content-visibility: auto`，視窗外的區塊不排版也不繪製，使用者向下捲動時要等瀏覽器「跑到附近」才渲染。本模組以 IntersectionObserver（`rootMargin: '-50% 0px 300% 0px'`，即上方保留半屏、下方預熱三屏）監看 `article.qa-pair, .para-block`：進入預熱區 → 加 `.w2e-prewarmed`（CSS 連帶把內層 `.question`/`.answer`/`.para-block` 設為 `content-visibility: visible`）並把區塊內 `loading="lazy"` 的圖片改為 `eager` 且呼叫 `decode()`；離開預熱區 → 移除 class，交回 `contain-intrinsic-size: auto` 的記憶高度（不造成捲動位置跳動）。進入預熱區的區塊分批處理（`requestIdleCallback`，預設每批 8 個）避免同幀大量排版造成掉幀；`navigator.connection.saveData` 或 `effectiveType` 為 2g/slow-2g/3g 時不預熱圖片（本地渲染預熱仍做）；首頁與無 IntersectionObserver 的瀏覽器不啟動；`window.W2E_PREWARM = {below, keepAbove, images, batch}` 可覆寫預設值；isolated IIFE |

> 編號 `12-bookmarks-manager.js`（首頁總目錄底部的「我的書籤」跨章節管理區塊）已移除，
> 編號保留空缺、不重排。書籤本體功能（03a/03b/03c：章節頁加書籤、浮動目錄書籤分頁、
> 書籤計數）不受影響；書籤改由浮動目錄面板的書籤分頁檢視與管理。

### Requirement: Zero-Length Paragraph Click Starts the Next Paragraph

GIVEN 段落跟播為 ON，且目前講次含至少一個可播放的定時段落
WHEN 讀者點擊帶 `data-para-zero` 的段落
THEN 系統 SHALL 從該段之後、文件順序最近的可播放段落起點開始播放，連續零長度段也一併略過
AND 搜尋 SHALL 限制在目前講次，講尾沒有下一段時不得播放或跨講
AND 一般定時段落的點擊行為 SHALL 維持從自己的起點播放
AND 零長度點擊的立即捲動 SHALL 只對齊實際播放段，不得沿用「保留前一有聲段」的前段參數，避免被點擊的零長度段被捲回視窗頂附近；一般定時段落點擊的前段保留規則不變
AND 零長度點擊後的 800ms 平滑捲動窗口內，舊 `currentTime` 的 `timeupdate` SHALL NOT 改寫點擊所選的高亮／捲動目標；逾時、換講或關閉跟播後 SHALL 立即恢復一般時間追蹤
AND 跟播 OFF 時，上述點擊 SHALL 不啟動播放

### Requirement: Single Output File
`StaticAssetsManager` SHALL concatenate all `modules/*.js` files (sorted by
name) and wrap them in one `DOMContentLoaded` listener to produce the single
`script.js` that is copied to the ebook output.

#### Scenario: Module concatenation
- GIVEN `assets/js/modules/` contains ordered `.js` module files
- WHEN `StaticAssetsManager.get_full_js_content()` is called
- THEN the returned string SHALL start with `document.addEventListener('DOMContentLoaded'`
- AND the returned string SHALL contain the content of every module file

### Requirement: Search Scope State
Search SHALL keep a session state variable `searchScope` with values
`question`, `answer`, or `both` (default `both`). Scope buttons with
`data-scope` SHALL update this state, toggle `is-active` / `aria-pressed`, and
re-invoke `performSearch` when the current query is at least 2 characters.
`clearSearch` SHALL NOT reset `searchScope`. The scope control SHALL stay hidden
until `performSearch` yields at least one result (`setSearchScopeVisible(true)`);
empty query, short query, zero hits, clear, and collapse SHALL hide it again.

#### Scenario: Scope change re-searches
- GIVEN an active query of length ≥ 2 and `searchScope` is `both`
- WHEN the user activates the `answer` scope button
- THEN `searchScope` SHALL become `answer` and `performSearch` SHALL run again
  with an answer-only filter

#### Scenario: Scope hidden until results exist
- GIVEN search has finished loading and the user has not yet produced results
- WHEN the search panel is shown
- THEN `.search-scope` SHALL NOT have class `is-visible`

### Requirement: Search Index Download Progress
When the index page downloads `search_index.json` / `search_index_trad.json`
over the network, the UI SHALL show a progress bar (same `.search-progress-*`
pattern as index building) with downloaded / total megabytes and a percentage.
The total byte count SHALL come from the companion `.hash` file's `size` field
(uncompressed JSON size), NOT from HTTP `Content-Length` (which reflects the
gzip-encoded transfer size under GitHub Pages). UI updates SHALL be throttled
(about every 100ms or when the percentage changes). When `size` is unavailable,
the UI SHALL show downloaded megabytes with an indeterminate progress bar.
When the index is loaded from IndexedDB cache, the download progress UI SHALL
be skipped and a short cache-loading message MAY be shown instead.

#### Scenario: Network download shows percentage from hash size
- GIVEN `.hash` reports `size` equal to the uncompressed index byte length
- WHEN `loadSearchIndexWithProgress` streams the index body
- THEN the status text SHALL include loaded MB, total MB, and a percentage
  that reaches 100% when the stream completes

#### Scenario: Missing hash size shows bytes only
- GIVEN no usable `.hash` `size`
- WHEN the index is downloaded
- THEN the status text SHALL show downloaded MB without a percentage denominator

### Requirement: Dark Mode Persistence
The system SHALL read `localStorage['darkMode']` on page load and add the
`dark-mode` class to `<body>` if the value is `'true'` (`shouldUseDarkMode`);
when the key is unset, first paint SHALL honor the OS preference via
`matchMedia('(prefers-color-scheme: dark)')`. The theme classes SHALL be on
`<body>` before its first paint: the inline head script resolves the
preference (recording it in `window.__W2E_THEME_*` and applying it to
`<html>`), and the first-child inline body script (template-level, see
html-generation spec) applies it to `<body>`; `00-base.js` then re-applies it
idempotently at DOM ready and removes the temporary `<html>` class.

### Requirement: Reading Settings Pre-Paint
Font size, line height, content width, and the TOC/search font sizes derived
from them SHALL be applied **before first paint**, not on `DOMContentLoaded`.

The single source of truth SHALL be `assets/js/reading-prepaint.js`
(standalone, copied verbatim, exposed as `window.W2EReading`). It SHALL execute
synchronously in `<head>` and apply itself on load. `03d-reading-settings.js`
SHALL only wire user interactions to `W2EReading` and SHALL NOT keep a second
copy of the ladder constants or the derived-CSS generation.

Rationale (measured): applying these from `DOMContentLoaded` painted chapter
pages at 16px/800px and then re-laid-out to 20px/834px, shifting the whole TOC
(indent 251px → 234px) and reporting CLS ≈ 0.005.

Because it runs before `<body>` exists, `reading-prepaint.js` SHALL write CSS
custom properties on `<html>` — `--w2e-font-size`, `--w2e-content-width`,
`--line-height` — which `00-base.css`'s `body` rule consumes, and SHALL NOT use
`document.body.style`.

#### Scenario: Script tag placement is load-bearing
- GIVEN `reading-prepaint.js` injects a `<style>` whose `.toc > ul > li`
  declaration has the same specificity as `04a-toc-levels.css`'s
  `.toc > ul > li { line-height: 1.4 !important }`, both `!important`
- WHEN the `<script src="assets/js/reading-prepaint.js">` tag precedes the
  stylesheet links in `<head>`
- THEN the injected style loses the cascade, TOC line height renders as 1.4
- AND when `03d` re-injects it later (now after the stylesheet) line height
  becomes 1.6, shifting every TOC row
- THEREFORE the template SHALL place the tag after the **last** stylesheet link,
  and SHALL NOT mark it `defer`

#### Scenario: No layout shift on load
- GIVEN any generated index or chapter page loaded with JS enabled
- WHEN measured under throttled network until the deferred bundle has run
- THEN cumulative layout shift SHALL be 0
- AND `body` width/font-size SHALL already equal the final values at first paint

### Requirement: Default Reading Font Size
The system SHALL derive the default body font size from the viewport width as
`base + FONT_SIZE_STEP × steps`, where one step is the A+/A- increment
(`FONT_SIZE_STEP = 2`). The per-device ladder SHALL be:

| Viewport | Base | Steps | Default |
|----------|------|-------|---------|
| ≤400px (small phone) | 19 | 0 | 19px |
| ≤600px (phone) | 18 | 0 | 18px |
| ≤768px (tablet) | 17 | 1 | 19px |
| >768px, fine pointer (desktop) | 16 | 2 | 20px |
| >768px, coarse pointer (handheld) | 17 | 1 | 19px |

The desktop default SHALL equal the size reached by pressing A+ twice, the
tablet default by pressing A+ once, and phones SHALL keep their former defaults.
A touch-primary device (`matchMedia('(pointer: coarse)')`) SHALL resolve to the
tablet tier at any width, so a landscape phone or tablet does not inherit the
desktop's base and +2 boost. A touchscreen laptop keeps the desktop tier because
its primary pointer is still a mouse.

On TOC pages (`isIndexPage()` — `index.html` / `index_trad.html` of either
book) the boost SHALL NOT apply at any width: `getDefaultFontSize` SHALL return
the bare base value (19 / 18 / 17 / 16), because a larger TOC font wraps more
titles onto extra lines and doubles the scrolling needed to scan the book.

A reader-stored preference SHALL still win over the default (the load path must
not persist a default on its own), so a size chosen on a TOC page carries over to
chapter pages unchanged. See "Font Preference Stored as a Step Offset" for the
storage format and the legacy migration.

`updateFontSize` SHALL clamp to `[FONT_SIZE_MIN, FONT_SIZE_MAX]` = `[14, 28]`.
The floor is 14px rather than 12px because Latin script stays marginally legible
at 12px while Chinese glyph strokes merge together. The ceiling stays three
steps above the boosted desktop default, and the A+ / A- handlers SHALL move by
`FONT_SIZE_STEP` rather than a hard-coded 2.

### Requirement: Font Preference Stored as a Step Offset
`localStorage['fontStep']` SHALL hold the reader's font size as a signed count
of steps relative to the current page default, not as an absolute pixel value.
`fontSize` SHALL be `clampFontSize(getDefaultFontSize() + fontStep ×
FONT_SIZE_STEP)`. An absolute value ties the preference to the device it was
chosen on — 22px on a desktop becomes oversized on a 390px phone — while a step
count ("two steps above the default") holds on every device.

A legacy absolute `localStorage['fontSize']` SHALL be migrated once on load:
`step = round((legacy − getBaseFontSize()) / FONT_SIZE_STEP)`, measured against
the device-independent base (16/17/18/19) because that is what the old absolute
values were derived from. The migration SHALL write `fontStep` and SHALL remove
the legacy key so it cannot re-run on every load. A step of `0` is a legitimate
value and SHALL NOT be treated as "unset". A reader who never touched the
setting SHALL have no `fontStep` key written, so a future change to the default
ladder still reaches them.

`updateFontSize` SHALL recompute the step from the resulting size
(`round((fontSize − getDefaultFontSize()) / FONT_SIZE_STEP)`) and persist it.
The `A` (`font-normal`) button SHALL set the step to `0` and persist that; it
no longer needs a page-type guard, because `0` means "the default" on both page
types rather than the compact TOC size. The `A` button's selected state SHALL be
driven by `fontStep === 0` instead of comparing against a hard-coded pixel
value. The size is resolved once at load and SHALL NOT be recomputed on resize,
matching the previous behaviour.

#### Scenario: A desktop preference travels to a phone
- GIVEN `fontStep` is `2`, recorded on a desktop
- WHEN the same reader opens a chapter page on a 500px-wide phone
- THEN the body font size SHALL be 22px (18px phone default + two steps)
- AND NOT the 24px that the old absolute storage would have produced

#### Scenario: Legacy absolute value migrates once
- GIVEN `localStorage['fontSize']` is `16` and no `fontStep`, on a desktop
- WHEN the page loads
- THEN `fontStep` SHALL be written as `0`
- AND `localStorage['fontSize']` SHALL be removed
- AND the chapter page SHALL render at the 20px default

#### Scenario: Resetting writes a portable step
- GIVEN `fontStep` is `2` on a TOC page
- WHEN the user presses `A`
- THEN `fontStep` SHALL be `0`
- AND the TOC SHALL render at its 16px default
- AND a chapter page opened afterwards SHALL render at 20px, not 16px

### Requirement: Measure-Linked Content Width
`getDefaultContentWidth()` SHALL size the column from the font size rather than
from the viewport: `min(max(MEASURE_TARGET_CHARS × fontSize + CONTENT_CHROME_PX,
CONTENT_WIDTH_MIN), CONTENT_WIDTH_MAX)` with `MEASURE_TARGET_CHARS = 40` and
`CONTENT_CHROME_PX = 34` (the `.question`/`.answer` horizontal padding and
border). This keeps the CJK measure at 40 characters per line — inside the
30–45 comfortable band — for every default font size, and still ≥34 characters
at the 28px ceiling.

In-paragraph overlays (ebook's top-right `⋯` bubble and bookmark mark) SHALL NOT be given room by shrinking the text column: they sit outside the paragraph box so the measure is untouched.

The previous rule (`innerWidth >= 1400 ? 1000 : 800`) SHALL no longer exist: at
20px it produced a 48-character measure on wide screens. TOC pages SHALL keep a
fixed 800px column, since chapter titles are short labels rather than prose and
the existing layout is established. An explicit 窄/中/寬 choice stored in
`localStorage['contentWidth']` SHALL still win; with only an automatic width no
width button shows as selected, which correctly means "no explicit choice".

#### Scenario: Wide screen no longer over-uses the line
- GIVEN no stored `fontSize` or `contentWidth` and a 1920px viewport
- WHEN a chapter page applies reading settings
- THEN the content width SHALL be 834px
- AND the measure SHALL be 40 characters per line

#### Scenario: Measure holds at the largest font
- GIVEN the user has raised the font to 28px
- WHEN the page re-applies reading settings with no stored width
- THEN the content width SHALL be capped at 1000px
- AND the measure SHALL be at least 34 characters per line

#### Scenario: First visit on a desktop viewport
- GIVEN no `localStorage['fontSize']` and a viewport wider than 768px
- WHEN a chapter page applies reading settings
- THEN the body font size SHALL be 20px
- AND pressing A+ twice from the former 16px base would have produced the same size

#### Scenario: Tablet gets one step, phone gets none
- GIVEN no `localStorage['fontSize']`
- WHEN a chapter page applies reading settings on a 700px-wide viewport
- THEN the body font size SHALL be 19px
- AND on a 390px-wide viewport it SHALL be 19px (unchanged from the old default)

#### Scenario: TOC page stays compact
- GIVEN no `localStorage['fontSize']` and a viewport wider than 768px
- WHEN `/ebook/index.html` or `/wenda2_ebook/index.html` applies reading settings
- THEN the body font size SHALL be 16px
- AND `/ebook/chapter_01.html` on the same viewport and same session SHALL be 20px

#### Scenario: Stored preference is kept
- GIVEN `fontStep` is `1`
- WHEN a chapter page applies reading settings on a desktop
- THEN the body font size SHALL be 22px
- AND the `A` button SHALL NOT be shown as selected

#### Scenario: Landscape phone is not treated as a desktop
- GIVEN a touch-primary device reporting an 844px-wide viewport
- WHEN a chapter page applies reading settings
- THEN the body font size SHALL be 19px (tablet tier), not 20px

### Requirement: Initial Anchor Highlight
When a chapter page loads with a valid URL fragment, `handleInitialAnchor`
SHALL scroll the matching element into view and apply the
`anchor-target-highlight` class for three seconds. The highlight SHALL be
class-based so it remains visible on elements such as `.sutra-text` that
already have a gradient background.

The element's resting offset SHALL be `anchorTargetOffset(el)`: when the
element sits inside a sticky 經文置頂 group the offset SHALL be
`W2E.sutraPin.reserveFor(el)` (pinned-sutra height + gap) so the pinned sutra
never hides it; otherwise the element SHALL be vertically centred. Because
`content-visibility: auto` + `contain-intrinsic-size` makes the document height
change while scrolling (estimated heights are replaced by real ones as blocks
enter/leave the viewport), a single scroll lands off-target — `settleAnchorTo`
SHALL re-measure and correct every 150ms until the position is stable twice in
a row (max ~6s), and SHALL stop immediately when the user scrolls
(wheel/touchstart/arrow/page/home/end/space) so it never fights the reader.

#### Scenario: Search result opens a scripture paragraph
- GIVEN a search result URL targets a `.sutra-text` element in a new tab
- WHEN the chapter page loads
- THEN the scripture paragraph SHALL scroll into view
- AND a temporary red highlight SHALL remain visible for three seconds

#### Scenario: External link jumps into a lectured paragraph
- GIVEN a讲经 page and a link `NN.html?q=…#p-xxx` whose target paragraph is
  inside a sticky 經文置頂 group
- WHEN the page finishes loading
- THEN the paragraph SHALL rest below the pinned sutra (offset ≥ sutra height
  + gap) and no pixel of it SHALL be hidden behind the pinned sutra
- AND the same clearance SHALL apply to in-page jumps that align the target to
  the viewport top (floating TOC, bookmarks, `.toc-count`, in-page anchors),
  because 09c writes the reserve as `scroll-margin-top` on the group

#### Scenario: Page without sutra pinning
- GIVEN a chapter page with no `.sutra-text`
- WHEN it loads with a fragment
- THEN the target SHALL be vertically centred with `scroll-margin-top: 0`

#### Scenario: Page opted out of sutra pinning
- GIVEN a chapter page whose `<body>` carries `no-sutra-pin` (books2ebook emits
  this for books converted from already-published PDFs — 金剛經 心經／圓覺經 —
  which keep `.sutra-text` blocks for styling/search anchors but are not
  lecture-transcript pages with follow-along audio)
- WHEN it loads
- THEN `09c-sutra-pin.js` SHALL return before any DOM surgery: no runtime
  host/group wrapping (the build-time opt-out must not be undone in the
  browser), no 經文置頂 toggle, no `--w2e-pin-reserve`, and
  `W2E.sutraPin` SHALL stay undefined so 09b/03d fall back to zero reserve

#### Scenario: Chapter-opening full scripture is never pinned
- GIVEN a chapter page whose sutra list contains a block marked
  `.sutra-full` (books2ebook marks the chapter-opening full scripture — e.g.
  《四十二章經》每章開頭「第十五章请问力明」＋全章經文一次)
- WHEN `09c-sutra-pin.js` collects the page's scripture blocks
- THEN it SHALL select `.sutra-text:not(.sutra-full)` — the chapter-opening
  full scripture SHALL NOT enter the scripture list, so it gets no host, no
  group, no measurement and never sticks (it is a chapter epigraph, not the
  passage being explained)
- AND the runtime fallback wrapping (used for pages without build-time
  wrappers) SHALL NOT wrap it either, since it iterates the same list
- AND the first re-quoted scripture passage after the chapter epigraph SHALL
  still be pinned (only the full scripture is excluded)

#### Scenario: In-page TOC anchor click lands on target
- GIVEN any chapter page and an in-page `#…` anchor link (TOC, back-links)
- WHEN the link is clicked and the smooth scroll finishes
- THEN `05-search-btn-visibility.js` SHALL re-measure and correct the
  position every 150ms until stable twice in a row (same convergence rules
  as `settleAnchorTo`: max ~6s, user input cancels), because
  `content-visibility` height estimates change the document height mid-scroll
  and a one-shot scroll lands off-target (observed ±600px in both books)

#### Scenario: Sidebar TOC / bookmark jump lands on target in one click
- GIVEN any chapter page with many never-rendered blocks ahead of the target
- WHEN the user clicks a floating-TOC item in the sidebar panel
- THEN `04-events.js` SHALL smooth-scroll with `block:'start'` and run the
  same `settleInPageAnchor` loop (subtracting the target's
  `scroll-margin-top`), so the chapter text rests at the viewport top after a
  single click instead of requiring two or three clicks
- WHEN the user clicks a bookmark item in the sidebar panel
- THEN the page SHALL smooth-scroll with `anchorNeedsHeadroom ? 'start' :
  'center'` and run `settleAnchorTo` (03d), matching the on-load anchor path
- GIVEN the homepage TOC list, a chapter-page `.toc-count` badge, or the
  image lightbox's jump-to-source
- WHEN any of these performs an in-page jump
- THEN the same settle loop SHALL run (03b directly; 16 and 09 via
  `W2E.settleInPageAnchor`, since they are isolated IIFEs)

#### Scenario: Sidebar jump never flickers between two positions
- GIVEN the sidebar panel is open and the user clicks a far-away TOC item
  (or the click starts any settle loop)
- THEN `updateCurrentSection`'s sidebar auto-scroll SHALL scroll only the
  panel's own `.floating-toc-content` and SHALL NOT use
  `activeItem.scrollIntoView()` — scrollIntoView also scrolls the window
  (the panel is `position: fixed`, so its items never move with window
  scroll, but the browser scrolls the window anyway to "center" them),
  creating a second window writer that fights the settle loop: the viewport
  ping-pongs between the old and target positions for 3-4 s
- WHEN a settle loop starts after an initiating `scrollIntoView({behavior:
  'smooth'})`
  - THEN the loop SHALL first wait for that smooth scroll to finish (poll
    `scrollY` until it stops changing, 1.6 s cap) before making any
    instant correction, so only one window writer is active at a time
- WHEN a new in-page jump starts while a previous settle loop is still
  running (each loop's minimum runtime is ~1.8 s, e.g. the user clicks
  another TOC item right after the first)
- THEN the new loop SHALL supersede the old one immediately: every loop
  holds a run id from the shared `w2eSettleRunId` counter (00-base), and a
  mismatch makes the old loop step down in **both** its wait-animation and
  tick phases — two live loops with different targets fighting over the
  window is precisely the position ping-pong flicker
- GIVEN `localStorage 'w2e:scrollDebug' = '1'`
- THEN the settle loops (05, 03d) and the sidebar panel sync SHALL log
  their decisions and warn `外部捲動介入` whenever an external writer moves
  the window mid-settle, so window-writer fights can be diagnosed from a
  user console transcript; with the flag unset there SHALL be no logging

### Requirement: Stable Q&A IDs
JavaScript IDs for Q&A elements SHALL be computed using the same algorithm as
the Python side: `MD5(questioner + normalized_time + first_50_chars)[0:12]`.
`02-reader-ux.js` SHALL compute this with a full MD5 implementation
(`md5Hex`, UTF-8 via TextEncoder) so JS and Python digests match exactly;
`simpleHash` is `md5Hex(str).substring(0, 12)`. Legacy fallback id schemes and
their multi-id lookups are removed.

#### Scenario: ID consistency
- GIVEN a question with questioner "甲", time "2024-01-15 10:30", and text "內容"
- WHEN the JavaScript `generateStableContentId` function runs
- THEN the resulting hash SHALL match the Python `IDGenerator.generate_stable_qa_id` output

### Requirement: Console Output Discipline
The ebook pages SHALL keep the browser console clean for regular readers:
development diagnostics are gated behind `localStorage 'w2e:debug' = '1'`
(default off, zero output), while genuine error paths keep their
`console.warn` / `console.error`.

#### Scenario: Dev logs gated behind w2e:debug
- GIVEN the flag is unset (default)
- WHEN a page loads, search indexes build or restore from cache, the TOC
  display level is chosen, reading settings apply, bookmarks migrate, the
  floating controls adapt, or the IndexedDB search cache runs
- THEN none of these SHALL emit `console.log` output: modules 01a, 01b,
  01e, 03a, 06, 07 (gated on the shared `debugOn()` helper from 00-base)
  and the standalone `reading-prepaint.js` / `search-cache.js` (gated on
  their own local `W2E_DEBUG` flag, same localStorage key — they load
  outside the concatenated IIFE scope); error paths (index download
  failure, jieba degradation, cache init failure…) still warn normally
- GIVEN `localStorage 'w2e:debug' = '1'`
- THEN those diagnostics SHALL print again, so problems can be traced from
  a user console transcript

### Requirement: Bookmark Navigation
`jumpToBookmark` SHALL navigate in the same tab (`window.location.href`),
consistent with search-result and TOC navigation (no tab accumulation).

### Requirement: Bookmark Persistence
Bookmarks SHALL be stored in `localStorage` under language-specific keys:
- `ebook-bookmarks-simplified` for simplified pages
- `ebook-bookmarks-traditional` for traditional pages

### Requirement: QA Per-Segment Audio Playback
On pages containing `.qa-play` buttons, the system SHALL play the segment's audio
clip from `data-start` to `data-end` (seconds) using the URL in `data-audio`, and
SHALL display a bottom floating mini-player showing the decoded audio filename and
the `data-label` time range. During playback the time-range label SHALL update to
the current playback position followed by the segment end time (e.g.
`00:12:34 - 00:36:39`), replacing the static start–end label so the user always
sees the live position; when loading it SHALL temporarily show a loading message
instead. The mini-player SHALL provide:

- A play/pause toggle button
- A draggable progress bar (pointer drag on the track) to seek within the current
  segment bounds (`data-start` … `data-end`)
- `−5s` and `+5s` skip buttons that adjust playback within the same segment bounds
- A volume control in Bilibili style: the only visible element is a speaker
  button (an inline pink SVG speaker icon at roughly 3/4 the size of the original
  emoji, with sound waves hidden and a slash shown when muted). Hovering the
  speaker button SHALL show a popup containing a vertical volume slider (0–100
  scale) that sets `audio.volume` / `audio.muted`; moving the pointer away from
  the button and popup SHALL hide it. Clicking the speaker button SHALL toggle
  mute: muting SHALL remember the current volume and unmuting SHALL restore it
  (falling back to 1 when unmuting from 0). The popup SHALL show a numeric
  readout (0–100) of the current volume above the slider and SHALL fill the
  reached portion of the track (from the bottom up to the current level) with the
  primary colour. The popup SHALL also close when the user clicks outside it,
  presses `Esc`, or closes the mini-player. The volume value SHALL persist in
  `localStorage['qa-volume']` and be restored on page load (default 1). Dragging
  the slider to 0 SHALL mute; dragging above 0 while muted SHALL unmute.
- Keyboard support on the progress bar: Left/Right arrows for ±5s, Space/Enter for
  play/pause

Clicking a segment's button SHALL seek and play that segment; reaching `data-end`
SHALL auto-stop; clicking the active segment again SHALL pause. Switching between
segments of the **same** audio file SHALL seek without reloading the source. The
audio filename SHALL be decoded for display with `decodeURIComponent`. The module
SHALL no-op on pages without `.qa-play` buttons. This module is isolated in its own
IIFE so its identifiers do not collide with the shared `DOMContentLoaded` scope.

While the audio resource is buffering (first load, mid-file seek, or a stall during
playback), the system SHALL show a loading state so the user can tell the wait is
intentional:

- The active `.qa-play` button SHALL gain a `loading` class, replace its speaker
  icon with a spinner (restoring the SVG via saved `innerHTML` when loading ends),
  and MAY fill a progress overlay from `--qa-load-pct` when buffer percent is known
- The mini-player SHALL gain `is-loading`, show a spinner on the toggle, display a
  loading message (with percent when available) in place of the time-range label,
  and treat the progress track as a buffer indicator (indeterminate pulse when
  percent is unknown)
- Seek / skip controls SHALL be inert while loading
- Loading UI SHOULD be delayed briefly (~100–150ms) to avoid flicker when the
  audio is already cached
- Loading SHALL clear on `playing`; an `error` event SHALL clear loading and show
  a failure message

#### Scenario: Play and auto-stop a segment
- GIVEN a QA chapter page with `.qa-play` buttons
- WHEN the user clicks a segment's play button
- THEN the mini-player SHALL appear, playback SHALL start at `data-start`, and it
  SHALL stop automatically when `currentTime` reaches `data-end`

#### Scenario: Seek and skip within a segment
- GIVEN the mini-player is visible for an active segment
- WHEN the user drags the progress bar or clicks `−5s` / `+5s`
- THEN `audio.currentTime` SHALL be clamped to `[data-start, data-end]` and the
  progress UI SHALL update accordingly

#### Scenario: Loading feedback on first play
- GIVEN a QA chapter page whose audio file is not yet buffered
- WHEN the user clicks a `.qa-play` button
- THEN the play button and mini-player SHALL enter a loading state (spinner /
  loading message, optional buffer percent) until the `playing` event fires
  (or an `error` clears loading with a failure message)

#### Scenario: Live playback position in the time-range label
- GIVEN the mini-player is visible and audio is playing
- WHEN the audio emits `timeupdate`
- THEN the time-range label SHALL show `HH:MM:SS - HH:MM:SS` where the left value
  is the current playback position (formatted from `audio.currentTime`) and the
  right value is the segment end time (`data-end`, falling back to the audio
  duration when `data-end` is absent)

#### Scenario: Volume control, mute toggle, and persistence
- GIVEN a QA chapter page with the mini-player
- WHEN the user moves the pointer over the speaker button
- THEN a popup with a vertical volume slider SHALL appear and the button SHALL
  have `aria-expanded="true"`
- WHEN the user moves the pointer away from the button and popup
- THEN the popup SHALL close and `aria-expanded` SHALL become `"false"`
- WHEN the user drags the slider to 80
- THEN `audio.volume` SHALL become 0.8, the numeric readout SHALL show `80`, the
  filled portion of the track SHALL cover 80% (from the bottom), and
  `localStorage['qa-volume']` SHALL be `"0.8"`
- WHEN the user clicks the speaker button while audible
- THEN the audio SHALL mute, the icon SHALL hide the sound waves and show the
  muted slash, and the current volume SHALL be remembered
- WHEN the user clicks the speaker button again
- THEN the audio SHALL unmute and the previous volume SHALL be restored
- WHEN the user reloads the page with `localStorage['qa-volume']` set
- THEN the mini-player SHALL restore `audio.volume` from that value (defaulting to 1)

### Requirement: Same-Page Image Lightbox
On chapter pages, clicking an `img` whose `src` contains `assets/images/` SHALL
open a full-screen lightbox showing that image at its file resolution (not
constrained by the in-flow `max-width: 100%`). The lightbox SHALL:

- Fit the image to the viewport on open
- Allow zoom in/out via toolbar buttons, mouse wheel, and pinch-to-zoom
- Allow panning by drag when zoomed
- Toggle between fit-to-viewport and 1:1 via double-click / reset control
- Navigate previous/next among all matching images **on the same HTML page**
  (DOM order); prev/next SHALL be disabled at the ends (no wrap)
- Provide a control to jump to the image's Q&A context: close the lightbox and
  smooth-scroll to the enclosing `.question` / `.answer` (or the image itself
  if it is outside a card)
- Close on backdrop click, close button, or `Esc`
- Support keyboard: `←`/`→` for prev/next, `+`/`-` for zoom, `0` for fit
- Lock `body` scroll while open
- No-op on pages with no matching images
- Be isolated in its own IIFE so identifiers do not collide with the shared
  `DOMContentLoaded` scope

#### Scenario: Open original from chapter image
- GIVEN a chapter page with at least one `img[src*="assets/images/"]`
- WHEN the user clicks that image
- THEN an `.img-lightbox.is-open` overlay SHALL appear showing the same `src`
  fitted to the viewport

#### Scenario: Prev/next within the page
- GIVEN the lightbox is open on image 2 of 5 on the page
- WHEN the user activates next (button or `→`)
- THEN image 3 SHALL be shown and the counter SHALL read `3 / 5`
- WHEN on the last image
- THEN the next control SHALL be disabled

#### Scenario: Jump to Q&A from lightbox
- GIVEN the lightbox is open on an image inside a `.question` card
- WHEN the user activates the jump-to-Q&A control
- THEN the lightbox SHALL close and the page SHALL smooth-scroll to that
  `.question` element

#### Scenario: Zoom and close
- GIVEN the lightbox is open
- WHEN the user zooms in and then presses `Esc`
- THEN the overlay SHALL close and page scrolling SHALL be restored

## Technical Notes

- Source modules: `assets/js/modules/`
- Build step: `StaticAssetsManager.get_full_js_content()` in `templates/static_assets.py`
- The `DOMContentLoaded` wrapper open/close strings are defined as module-level
  constants `JS_WRAPPER_OPEN` and `JS_WRAPPER_CLOSE` in `static_assets.py`

### Requirement: Toolbar Button Semantics
Toolbar control groups (`.toolbar-controls`) SHALL carry `role="group"` with
`aria-label`; state-toggle option buttons SHALL reflect their state via
`aria-pressed` (synchronized by `syncToolbarAriaPressed` on theme/reading
updates). Action buttons (e.g. font-adjust) SHALL NOT carry `aria-pressed`.

### Requirement: Escape Closes Floating Panels
Pressing the `Escape` key SHALL close all floating panels (action menu,
floating TOC, reading toolbar) via `closeSidebars()`.

### Requirement: TOC Icon State Sync
All TOC expand-icon mutations SHALL go through `setTocIconState(icon, expanded)`
which toggles the collapsed class, swaps ▼/▶, and keeps `aria-expanded` in sync
(`06-toc-collapse.js`). The handler MUST be delegated and idempotent for
`<button>` icons (no double-toggle).

### Requirement: TOC Level Resolution Agrees With the Server
`selectValidLevel()` and the generators' `resolve_display_level()` SHALL agree,
because JS re-applies the level on startup and any disagreement causes a visible
reflow of an already-correct server-rendered TOC:
- default level — index 2, chapter 3 (`DEFAULT_TOC_LEVEL_INDEX` /
  `DEFAULT_TOC_LEVEL_CHAPTER` in `toc_generator.py` mirror
  `defaultLevel = isChapterPage ? '3' : '2'`);
- snapping — when the default level has no items, the *nearest* level that has
  both items and a level button wins, ties resolving to the smaller level;
- `setTocDisplayLevel()` visibility — items with `data-level` greater than the
  target level get `.hidden`, matching the server-emitted `hidden` class;
- icon state — items *below* the target level expand, items *at* it collapse.

JS SHALL treat the server-rendered state as the baseline and only override it
with the user's stored preference; `initializeTocExpandableItems()` SHALL remain
a no-op re-assertion of the already-present `toc-expandable` class.

### Requirement: QA Play Button Accessibility
Rendered QA play buttons SHALL include
`aria-label="播放 {HH:MM:SS - HH:MM:SS}"` (server-side in `qa_play_markup`);
the client mini-player SHALL continue announcing via the label element.

### Requirement: Image Markup Contract
All `<img>` tags in generated HTML SHALL carry `loading="lazy"`, a meaningful
`alt` (nearest text context, e.g. `alt_from_context`), and, when the file is
readable, explicit `width`/`height` (from `image_dimensions`, which detects
PNG/JPEG/WebP) to prevent layout
shift (`utils/image_markup.py::render_img_tag` — shared by document_parser,
pdf_parser and books2ebook).
