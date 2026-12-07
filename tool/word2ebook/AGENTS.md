# word2ebook — Agent / LLM Maintenance Guide

> **Tool-specific** guide for `tool/word2ebook/`: code map, pipeline, OpenSpec, tests.  
> Repo-wide layout and conventions: see [`../../AGENTS.md`](../../AGENTS.md) at the repository root.  
> Put cross-tool / site-wide rules in the root file; keep this file focused on the converter.

---

## What this project does

Converts a `.docx` file (and, optionally, one or more monthly-Q&A `.pdf` files
and/or a `qa/` folder of AI-transcribed Q&A text files) into a static HTML ebook with:
- Bilingual output (Simplified + Traditional Chinese)
- Full-text search via [MiniSearch](https://lucaong.github.io/minisearch/) + jieba WASM
- Collapsible TOC, bookmarks, reading settings, floating controls
- All output files are plain HTML/CSS/JS — no runtime server needed

Entry point: `python main.py <input.docx> <output_dir> [--pdf <a.pdf>] [--pdf <b.pdf>] [--qa <qa_folder>]`

**問答錄 2 一鍵完整重建**：在 `tool/word2ebook/` 執行 `python3 gen_all.py`（Word +
Jun–Sep PDF + Nov–Mar PDF → `wenda2_ebook/`，含首頁與搜尋索引）。2025年11月–2026年3月
改由第二份 PDF 產生，不再餵入 `qa/`。

**發布版永遠是 12 章**（硬規則）：`gen_all.py` 預設跑完三段——stage 1 重建
21 章時間序底稿（01–12 Word ＋ 13–21 PDF 月度章）→ stage 2
（`tool/qa_split_ebook/extract.py`）→ stage 3
（`gen_classified.py`，就地轉成 **固定 12 章**的分類合併版，13–21 換成跳轉頁），
最後驗證 12 章形狀才回傳成功。PDF 產生的每一則問答都必須依
`tool/qa_split_ebook/classified/*.jsonl`（已完成的 12 章分類）併入 01–12 章；
新 PDF 月份若尚未分類，stage 3 會列出未分類條目並失敗，不會靜默漏掉。

⚠️ 只有要重新分類（LLM 自制作業）時才用 `python3 gen_all.py --draft-only` 停在
21 章底稿；**該底稿不可發布**。

**重建並推送**：執行 `python3 gen_all_and_push.py` 會先 `git pull` 同步遠端到本地，
再跑 `gen_all.py` 的完整三段流程，最後以 `git add :/`、`git commit`、`git push`
推上遠端（預設 commit 訊息：`Rebuild wenda2_ebook from Word + PDFs`）。

Each `--pdf` is parsed into month-based chapters (date + source sub-headings,
including `官网` / `贴吧` / `微信公众号`, plus embedded images) and appended after
the Word chapters in flag order. A `--qa` folder can still be appended after the
PDFs with audio/proofreading UI. Dev-only `--only-word` / `--only-pdf` /
`--only-qa` modes regenerate just one source's chapter pages (skipping index +
search rebuild).

---

## Pipeline (execution order)

```
main.py
  Word2EBookConverter.convert()
    1. _setup_output_directory()          → FileManager cleans/creates output dir
    2. copy_favicon_after_setup()         → FaviconManager copies favicon
    3. _parse_chapters()                  → DocumentParser (.docx) + PDFParser (.pdf) + QAParser (qa/) → List[Chapter]
    3.5 inject_chapters()                 → PDF audio_map → `.qa-play` on in-memory Chapter.content (no-op if maps absent)
    3.6 inject_word_chapters()            → audio_map2 (reviewed, chapter_question_ids keyed) → `.qa-play` on Word chapters (no-op if maps absent)
    4. HTMLGenerator.generate_chapter_pages()   → writes chapter .html files
    5. HTMLGenerator.generate_index_pages()     → writes index.html / index_trad.html  (skipped in partial mode)
    6. SearchIndexGenerator.generate_search_indexes()  → writes search_index*.json     (skipped in partial mode)
    7. _generate_static_assets()          → copies CSS/JS bundle to output/assets/
```

**Audio play buttons are never hand-patched under `wenda2_ebook/`.**  
PDF month maps live in the site-root `audio_map/` (single SoT, 2026-10-26 起；built by `tool/pdf_audio_map/`, 與校對 UI 同一份);  
Word chapter maps (前 12 章) come from the **reviewed** `audio_map2/*.json`
(via `chapter_question_ids`, which are already frozen into those JSONs — the
script that wrote them has been removed).
The legacy `data/audio_map_word/word-*.json` flow has been removed. Only
the injectors inside this converter insert `.qa-play`; then step 4 writes the
ebook. Regenerate with `gen_all.py` / `main.py` after mapping changes.

`DocumentParser`, `PDFParser`, and `QAParser` all build their chapters through the
shared `core/chapter_finalizer.py` (`finalize_chapter`), so Word, PDF, and QA
chapters have identical markup, TOC, Q&A counts, and search behaviour. QA chapters
additionally set `Chapter.is_qa = True`, which triggers the per-chapter source
banner and (for the per-segment audio/badge UI) the `qa-meta-bar` markup.

---

## Source vs generated output (`wenda2_ebook/`)

`../../wenda2_ebook/` is **build output**, not the place to implement features.  
(Repo-wide: also see root `AGENTS.md` — `wenda2/` is a separate hand TOC, not this output.)

| Edit here (source of truth) | Do **not** hand-edit (regenerated / overwritten) |
|-------------------------------|--------------------------------------------------|
| `templates/i18n_templates.py` | `wenda2_ebook/index.html`, `index_trad.html`, chapter `*.html` |
| `assets/js/modules/*.js`, `assets/js/i18n-text.js`, `assets/js/search-cache.js` | `wenda2_ebook/assets/js/script.js` (concatenated) and copied standalone JS |
| `assets/css/modules/*.css` | `wenda2_ebook/assets/css/style.css` (concatenated) |
| `generators/`, `core/`, `config.yaml`, `config/settings.py` | `wenda2_ebook/search_index*.json` / `.hash` (from `SearchIndexGenerator`) |
| `openspec/specs/**` | Any one-off patches under `wenda2_ebook/` for UI/behaviour |

**Rules for agents and humans:**

1. Implement HTML/CSS/JS/i18n/behaviour changes under `tool/word2ebook/` only.
2. After source changes, run `python3 gen_all.py` (or `main.py` / a targeted rebuild) so `wenda2_ebook/` is rewritten from the pipeline — do not “fix” the live ebook by editing files inside `wenda2_ebook/` and treating that as the fix.
3. Previewing or temporarily syncing built assets into `wenda2_ebook/` is fine only if the same change already exists in the source tree; a later `gen_all` must still produce the correct result without those hand edits.
4. Same rule as audio: never rely on hand-patched chapter HTML under `wenda2_ebook/`.

---

## Python file map

| File | Responsibility | Lines |
|------|---------------|-------|
| `main.py` | CLI entry, `Word2EBookConverter` orchestrator; `_parse_chapters` concatenates Word + PDF(s) + QA; repeatable `--pdf`/`--qa`/`--only-*` flags; shared `ImageHandler` | ~390 |
| `gen_all.py` | 問答錄 2 重建 **stage 1**：Word + Jun–Sep PDF + Nov–Mar PDF → `wenda2_ebook/`（就地重建成 21 章時間序底稿，無 `qa/`；stage 2/3 見 `tool/qa_split_ebook/`） | ~110 |
| `gen_all_and_push.py` | `git pull` → 三段重建（`gen_all.py` → `qa_split_ebook/extract.py` → `qa_split_ebook/gen_classified.py`）→ `git add :/` → `git commit` → `git push` from repo root; default message `Rebuild wenda2_ebook from Word + PDFs` | ~140 |
| `run.py` | Thin launcher that fixes import path and delegates to `main.main()` | ~20 |
| `models/document_models.py` | Dataclasses: `Chapter` (incl. `is_qa`), `TOCItem`, `QAPair`, `SearchItem`, `QACountMetadata`, `ConversionConfig` (incl. `pdf_files`, legacy `pdf_file`, `qa_folder`, `only_*`, start indexes) | ~210 |
| `config/settings.py` | `Settings` dataclass, `Constants` (CDN URLs, filenames, search weights, answerer names, heading ranges, `QA_AUDIO_BASE`, `QA_INDEX_LINK`) | ~135 |
| `core/document_parser.py` | Parses `.docx` → `List[Chapter]`; builds HTML content; delegates chapter finalize to `chapter_finalizer` | ~300 |
| `core/pdf_parser.py` | Parses monthly-Q&A `.pdf` → month-based `List[Chapter]` (date+source `<h2>` incl. 官网/贴吧/微信); cross-year `(year,month)` grouping; image extract via `ImageHandler`; shares `chapter_finalizer` | ~620 |
| `core/qa_parser.py` | Parses `qa/*.txt` (AI transcripts) → month-based `List[Chapter]` across years; filename→date/source; per-segment `qa-meta-bar` (play button with percent-encoded `data-audio` + `{{qa_proofread}}`/`{{qa_unproofread}}` badge); shares `chapter_finalizer` | ~415 |
| `core/qa_play_markup.py` | Shared `.qa-play` / meta-bar HTML helpers used by QA parser and both audio-map injectors | ~80 |
| `core/audio_map_injector.py` | Injects play buttons into PDF chapters from site-root `audio_map/*.json` (single SoT, 2026-10-26 起), and into Word chapters 01–12 from the reviewed `audio_map2/*.json` (`chapter_question_ids` keyed) | ~390 |
| `core/chapter_finalizer.py` | Shared block→`Chapter` finalize (QA merge, back-to-top, QA counts, chapter TOC) used by the Word, PDF, and QA parsers | ~190 |
| `core/content_processor.py` | Extracts search items from HTML; assigns element IDs | 216 |
| `generators/html_generator.py` | `HTMLGenerator` — renders chapter/index pages via `I18nTemplateManager`; simplified/traditional variants unified via `_generate_chapters`/`_generate_index`; QA banner + `{{qa_*}}` placeholder substitution + homepage QA source link | ~250 |
| `generators/toc_generator.py` | `TOCGenerator` — builds TOC HTML; public `generate_qa_count_metadata()` API; `resolve_display_level()` mirrors JS `selectValidLevel()`; emits the **server-side initial TOC state** (`toc-expandable` / `hidden` / expand-icon state) so pages render correctly before `script.js` arrives | ~380 |
| `generators/search_generator.py` | `SearchIndexGenerator` — reads HTML, calls `ContentProcessor`, writes `search_index*.json` | 176 |
| `templates/i18n_templates.py` | `I18nTemplateManager` — sole template source; renders chapter + index pages for both languages | 306 |
| `templates/static_assets.py` | `StaticAssetsManager` — concatenates CSS/JS module files for output | 162 |
| `utils/config_utils.py` | Reads `config.yaml` (book title, i18n strings, favicon) | 144 |
| `utils/favicon_utils.py` | `FaviconManager` — finds and copies favicon | 127 |
| `utils/file_utils.py` | `FileManager` — wraps all disk I/O | 112 |
| `utils/i18n_utils.py` | `I18nProcessor` — Simplified↔Traditional conversion (t2s → s2twp → 只/隻・發/髮・後/后・裡/里 語境修正 → 異體字標準化，字集語料硬化), filename transforms；`lang-switch.js` 有同源 JS 鏡像層，兩份字集須同步 | 350 |
| `utils/text_segmentation.py` | Jieba-based Chinese text segmentation | 125 |
| `utils/text_utils.py` | `TextProcessor` (formats paragraphs to HTML), `IDGenerator` (stable element IDs) | 177 |

---

## JavaScript file map

All JS modules live in `assets/js/modules/` and are concatenated (in numeric order) by `StaticAssetsManager` into `assets/js/script.js` in the output. There are no imports/exports — all modules share one `DOMContentLoaded` scope via a wrapper.

| File | Responsibility |
|------|---------------|
| `00-base.js` | `W2E` global namespace, dark mode init, shared helpers: `isIndexPage`, `isTraditionalChinesePage`, `getText`, `scrollDebugOn`（捲動偵錯開關，`localStorage 'w2e:scrollDebug'='1'`，預設零輸出）, `debugOn`（開發日誌開關，`localStorage 'w2e:debug'='1'`——01a/01b/01e/03a/06/07 的診斷 `console.log` 一律經此 gate，預設零輸出；錯誤路徑的 `console.warn`/`error` 不 gate。獨立載入的 `reading-prepaint.js`／`search-cache.js` 各自持有同鍵的 `W2E_DEBUG` 本份）。dark mode init 於 DOM 就緒重新套用 `<body>`（冪等）——主題 class 已由模板 head＋body 兩段內聯防閃腳本（`DARK_MODE_PREPAINT_SCRIPT`／`DARK_MODE_BODY_PREPAINT_SCRIPT`）首繪前掛好，00-base 另移除 `<html>` 上的暫時類別 |
| `01a-search-init.js` | Search state variables, `activateSearch`, loading/error UI, `loadSearchIndexWithProgress`, Jieba WASM init, `segmentWithJieba` |
| `01b-search-index.js` | `createSearchConfig`, `buildSearchIndexInBatches`, `buildSearchIndexInBatchesWithCache` |
| `01c-search-highlight.js` | `escapeHtml`, `getBestContextForHighlight`, `highlightSearchTerm` |
| `01d-search-perform.js` | `performSearch`, `displayPagedResults`, `loadMoreResults` |
| `01e-search-ui.js` | `getSearchElements`, `initSearch`, search event bindings (input, clear, collapse, load-more); result items open in **new tab** (`window.open(..., '_blank', 'noopener')`); search state (`#q=…&scope=…` hash, written by 01d) auto-restores + auto-activates search on back-navigation |
| `02-reader-ux.js` | Reading toolbar, floating TOC creation, DOM setup, action buttons, Q&A action overlays（2026-10 長文效能：`.qa-actions` overlay 改 IntersectionObserver 惰性建立，接近視窗 600px 才建、一次一批；`position: relative` 定位基準改由 `01a-layout.css` 供給，不再逐塊寫行內 style——啟動不再 O(全頁段落數)，楞伽經 4265 段省下 ≈1.7 萬節點、問答錄2 04 章 ≈4.8 萬） |
| `03a-bookmark-data.js` | Bookmark CRUD, localStorage persistence, chapter detection, visual indicators, `toggleBookmark` |
| `03b-bookmark-render.js` | `showBookmarkAddedFeedback`, `initializeHomepageTOC`, `renderBookmarkChaptersBatch`, toast messages |
| `03c-bookmark-ui.js` | Bookmark panel UI helpers: `renderIndexTOC`, `showBookmarkLoadingIndicator`, `renderBookmarks`, `updateBookmarkCount` |
| `03d-reading-settings.js` | 閱讀設置的**事件接線**（轉呼叫 `window.W2EReading`）＋跨模組狀態變數 `fontStep`/`fontSize`/`lineHeight`/`contentWidth`（供 02 按鈕狀態、04 重設讀寫）＋`updateReadingProgress`, `showToast`, `copyText`。`updateCurrentSection` 的側欄自動同步**只捲動 `.floating-toc-content`，絕不可用 `scrollIntoView`**——它連帶捲動視窗（面板是 position: fixed、項目不會隨視窗移動，瀏覽器仍捲動視窗去對齊），與收斂迴圈互搶捲軸＝目錄跳轉時畫面在原位置與目標間來回閃跳。`settleAnchorTo` 收斂迴圈：先等發動的平滑捲動結束（輪詢 scrollY 靜止，上限 1.6s）才開始瞬時修正（同一時間只留一個視窗寫入者）。**字級引擎已搬到 `assets/js/reading-prepaint.js`**（見下），此處不得留第二份 |
| `04-events.js` | Global event listeners that wire all modules together. Sidebar jump settling: floating-TOC item clicks run `settleInPageAnchor`; bookmark-item clicks use `anchorNeedsHeadroom ? 'start' : 'center'` + `settleAnchorTo` (03d) — both land correctly in one click even on never-rendered content |
| `05-search-btn-visibility.js` | Shows/hides the bottom search button based on scroll; also binds in-page `#…` anchor clicks (TOC links, back-to-top links) to smooth scroll **plus a settle loop** — `content-visibility` estimated heights change the document height mid-scroll, so a one-shot scrollIntoView lands off-target (both books; settle re-measures and re-scrolls until stable, user input cancels). The loop **first waits for the initiating smooth scroll to finish** (poll `scrollY` until still, 1.6 s cap) so its instant `scrollTo` never cuts the animation mid-flight — only one window writer at a time (03d `settleAnchorTo` follows the same rule). **單飛**：每回合持有 `w2eSettleRunId` 編號，使用者在前一回合（最短 1.8s）結束前又點另一個目錄項時，舊迴圈立即讓位——兩個 want 不同的迴圈互搶＝連點閃跳（03d `settleAnchorTo` 同規則）。Shared by 04 (sidebar TOC/bookmark clicks), 03b (homepage TOC list) and — via `W2E.settleInPageAnchor` — by the isolated IIFEs 16 (`.toc-count`) and 09 (lightbox jump-to-source); it subtracts the target's computed `scroll-margin-top` so sutra-pin headroom survives settling. `w2e:scrollDebug`='1' logs ticks and warns `外部捲動介入` on external window writers |
| `06-toc-collapse.js` | TOC expand/collapse and level filtering; manual expand state snapshot/restored via `sessionStorage` (`tocExpandState:<dir>` per book, `data-id` stable keys) so back/forward keeps the user's expanded TOC. **Only applies the user's `localStorage` preference on top of the already-correct server-rendered state** — `defaultLevel` (index 2 / chapter 3), `selectValidLevel()` snapping, and `setTocDisplayLevel()` visibility/icon rules must stay in sync with `DEFAULT_TOC_LEVEL_*` / `resolve_display_level()` in `toc_generator.py`, or the TOC visibly reflows on startup |
| `07-floating-controls.js` | Floating action button menu, floating level controls |
| `08-qa-audio.js` | QA per-segment audio: wires `.qa-play` buttons, bottom floating mini-player (seekable progress, ±5s skip, play/pause), seek-to-start + auto-stop-at-end, loading/buffer progress feedback; exposes `W2E.qaAudio` (isolated IIFE) |
| `09b-para-track.js` | 講經「段落跟播」：講次 h2 旁「段落跟播」toggle（`paraTrackEnabled`），播放中高亮當前段落並平滑捲動、點段落即播；點 `data-para-zero` 零長度段會依文件順序略過連續零長度段，從同講下一個定時段自動播放，捲動只對齊實際播放段（不得保留前一有聲段而把零長度段捲回視窗頂），且點擊後 800ms 內不得讓舊 `currentTime` 的 `timeupdate` 搶回捲動目標，講尾不跨講（經 `W2E.qaAudio` 掛接；isolated IIFE；行為測試 `tests/para_track_harness.js`）。⚠️ **段落歸屬必須以文件順序（`createTreeWalker`）劃講次，不可掃 h2 的直接兄弟節點**——經文之後的講解段落被 09c 的 `.sutra-pin-group > .sutra-pin-host` 包住，是 h2 的孫節點（2026-10 曾因此四十二章只跟到 L1 的一小截、其餘講次完全沒有 toggle） |
| `09c-sutra-pin.js` | 講經「經文置頂」（原經文原尺寸停留）：頁面含 `.sutra-text` 時啟動；以原生 `position: sticky` 讓即將捲出視窗頂的經文停在視窗頂（原尺寸、無白邊），`.sutra-pin-group` 以「下一段經文/標題 h1–h6/圖片」為界限制停留範圍，天生不遮這些內容；過長（> 55% 視窗高）經文不停留，且高度改變（閱讀設定／縮放／字型載入）時重新量測；`sutraPinEnabled` toggle、錨點跳轉暫停、`W2E.sutraPin.reserveFor` 供跟播讓位（isolated IIFE）。2026-10 長文效能：books2ebook 建置期即輸出 `.sutra-pin-group`/`.sutra-pin-host` 包層，本模組偵測到既有包層即沿用、跳過 runtime DOM 手術；量測改由 IntersectionObserver「接近視窗才量」（讀寫分批），resize／字級變化只重算已量過的群，啟動不再全頁掃 1482 群。**一個 host 可能含多段經文**（原書常把一段經文縮排切成數段，books2ebook 建置期把連續經文收進同一 host，否則 sticky 活動範圍只剩經文自身高度＝沒有置頂效果）→ host 清單須**去重**（`hostOf` 平行陣列對應每段經文），過長判定與 `--w2e-pin-reserve` 須量 **host 整體高度**（`host.offsetHeight`），不可只量第一段經文。**`<body class="no-sutra-pin">` 為選擇退出**：books2ebook 對成書 PDF 轉檔的兩本（金剛經 心經／圓覺經，`sutra_pin=False`）輸出此 class，09c 見到即整頁返回——runtime 後備包法也不做，否則建置期省下的包層會在瀏覽器裡被補回來。**章首「全文經文」（`.sutra-full`）絕不置頂**（2026-12 修正）：《四十二章經》每章開頭先用楷體排一次該章完整經文（文字以章標題開頭），它是章首引文、不是正在講解的經文段——books2ebook 建置期不包 host/group 並加 `.sutra-full` 標記，本模組的經文清單以 `:not(.sutra-full)` 排除（runtime 後備包法同樣不包它），否則它會與緊接的第一句重引經文一起停在視窗頂 |
| `10-search-return.js` | 「回到搜尋結果」浮動按鈕已移除（2026-09：快照跨分頁複製不穩、按鈕鮮少出現）。僅保留 index 頁快照 `{q, scope, displayed, scrollY}`（`w2eSearchSnapshot`，sessionStorage）供返回時由 01e 還原；另負責**簡繁切換原位恢復**——消化 `/lang-switch.js` 寫入的 `w2e:langjump`（優先同 id 錨點，其次比例，讀完即清；2026-10 起，原屬已刪除的 11-reading-resume） |
| `11-reading-resume.js` | **已移除（2026-10）**：閱讀位置記憶（`w2e:readpos`）與「上次讀到 XX%／回到位置」提示條功能裁撤，不重建；簡繁切換原位恢復改由 `10-search-return.js` 消化 `w2e:langjump` |
| `13-player-persist.js` | Cross-page audio persistence: snapshots `{src, t, file, page, anchor}` from `W2E.qaAudio` into `sessionStorage w2e:playerState`; resume pill on any page (same-page hands back to 08's player + `seekAbs`, other pages spawn their own `Audio`) |
| `14-search-plus.js` | Search UX: `/` / Ctrl+K focus, ↓/↑/Enter keyboard navigation on results, keyboard-focus reset via `MutationObserver` when the results list re-renders (never the removed `DOMSubtreeModified`), and chapter-page `<mark class="w2e-hl">` term highlighting driven by the `?q=` param that 01e appends when opening results |
| `15-mobile-toc.js` | Mobile TOC ergonomics: tap-out backdrop (≤768px), edge-swipe open / panel-swipe close. 「回到頂端」只留功能選單（☰ → ↑）內的按鈕，無常駐懸浮鈕 |
| `16-jump-share.js` | Clickable `.toc-count` (jump to the section's first `.question`); 🔗 anchor-share buttons on h2/h3 |
| `17-theme-pwa.js` | Second dark palette 「墨夜」 (`w2e:darkPalette=neutral` → `body.dark-neutral`; pre-paint scripts in templates add the theme classes to `<html>` **and to `<body>`** — the body-level script is the first child of `<body>`，否則每次頁面切換會先閃日間配色才轉暗); registers root `/sw.js` under the two ebook dirs for offline reading |
| `18-chapter-prefetch.js` | 章節頁預取（2026-10 長文載入效能）：以事件代理在 `pointerenter`/`touchstart`/`focusin` 即時預取即將點擊的同目錄章節連結；首頁閒置（`requestIdleCallback`，fallback `setTimeout`）逐一以 `priority:'low'` 序列預取**同語言**全部章節頁，經 sw.js 的 `networkFirst()` 直接暖機 PAGES_CACHE——頁面已改 network-first、線上開啟仍會重驗，預取主要保障離線可用（跨語言 `*_trad.html` 刻意不取）。整批預取受 `navigator.connection` 守門：`saveData` 或 2g/3g 不做（hover 預取不受限）；先查 `caches.match` 已有即略過（isolated IIFE） |
| `19-render-prewarm.js` | 背景預熱（向下捲動的預先渲染，2026-11）：`.question`/`.answer`/`.para-block`/`article.qa-pair` 有 `content-visibility: auto`，視窗外的區塊不排版也不繪製，使用者向下捲動時要等瀏覽器「跑到附近」才渲染 → 捲動中會看到空白／慢半拍。本模組用 IntersectionObserver（`rootMargin` 上方 −50%、下方 +300%）把「視窗下方三屏」的區塊提前`content-visibility: visible`（加 `.w2e-prewarmed`，CSS 連帶把內層 `.question`/`.answer` 一起 visible——外層不 visible 時內層不會被渲染），並把區塊內 `loading="lazy"` 的圖片改為 eager + `decode()`；離開預熱區（往回捲）即收回，交回 `contain-intrinsic-size: auto` 的記憶高度（不跳動）。進入預熱區的區塊分批處理（`requestIdleCallback`，預設每批 8 個）避免同幀大量排版掉幀；`navigator.connection.saveData`／2g／3g 時不預熱圖片（本地渲染預熱仍做）；首頁與無 IntersectionObserver 的瀏覽器不啟動；可用 `window.W2E_PREWARM = {below, keepAbove, images, batch}` 覆寫；診斷資訊掛在 `W2E.prewarm`（isolated IIFE） |

**Standalone JS files** (copied directly to output, not concatenated into `script.js`):

| File | Responsibility |
|------|---------------|
| `assets/js/i18n-text.js` | `window.I18N_TEXT` dictionary |
| `assets/js/reading-prepaint.js` | **閱讀設置引擎（字級階梯、行長連動、偏好儲存、動態 TOC／搜尋樣式生成）＋`<head>` 內同步套用**。模板以**同步** `<script src>`（不可 defer）引用，且必須排在**最後一個 stylesheet 之後**；套用方式是寫 `<html>` 的 `--w2e-font-size` / `--w2e-content-width` / `--line-height`（`<body>` 當時還不存在）。暴露 `window.W2EReading` 供 `03d` 讀寫。⚠️ 放在 `assets/js/` 而非 `assets/js/modules/`，否則會被 `StaticAssetsManager` 併進 `script.js` |
| `assets/js/search-cache.js` | `SearchCacheManager` class (IndexedDB cache for search index) |
| `assets/js/jieba_rs_wasm.js` | Auto-generated jieba WASM JS glue |
| `assets/js/jieba_rs_wasm_bg.wasm` | jieba WASM binary (~6.5 MB) — do not edit |

---

## CSS file map

All CSS modules live in `assets/css/modules/` and are concatenated (in numeric order) by `StaticAssetsManager` into `assets/css/style.css` in the output.

| File | Responsibility |
|------|---------------|
| `00-base.css` | CSS reset, `:root` design tokens (colors, radii, shadows), typography, `.question`/`.answer`, dark-mode base；另含長文 `content-visibility: auto` 規則與其 **`.w2e-prewarmed` 預熱例外**（19-render-prewarm.js：視窗下方的區塊提前 `content-visibility: visible`） |
| `01a-layout.css` | Reading toolbar, progress bar, action buttons, Q&A overlays, toast notifications |
| `01b-floating-toc.css` | Floating TOC panel, header, content area, items, tabs |
| `01c-bookmarks.css` | Bookmark list items, homepage groups, visual indicators, current-chapter bar |
| `02-search-btn.css` | Search activation button styles |
| `03-search.css` | Search panel, results, highlight styles, dark-mode search overrides |
| `04a-toc-levels.css` | TOC level-display buttons, floating level panel, expand/collapse icons, level-specific link colours, collapse animations |
| `04b-toc-dark.css` | Dark-mode overrides for TOC controls, floating TOC, bookmark items inside the TOC panel |
| `04c-qa-audio.css` | QA source banner, `qa-meta-bar` (number + `.qa-play` + status badge), opening/closing bars, `qa-opening`, bottom floating `qa-player`, loading states; 講經「段落跟播」（`.para-track-toggle`、`body.para-track-on`、`.para-block.para-active`）與「經文置頂」（`.sutra-pin-toggle`、sticky `.sutra-pin-host`、範圍容器 `.sutra-pin-group`，`body.sutra-pin-off`/`-suppress` 止停留）styles; dark-mode variants. Loads before `05` so its responsive overrides win |
| `05-responsive.css` | **All** `@media` breakpoints: height-based toolbar, ≤768px tablet, ≥800px wide, ≤600px mobile (incl. QA player full-width), ≤400px small-phone |
| `06-ux-plus.css` | 2026-09 UX 改善元件（無 `@media`）：墨夜深色面板（`.dark-neutral`；鏡像區塊＋「補遺」區塊——00–05 每條 dark-mode 規則都要有 dark-neutral 對應，否則同特異度的基礎鏡像會蓋掉 active/hover 狀態〔浮動目錄分頁 active 提示消失即此病〕，硬編碼粉色也會漏進中性面板；改動 00–05 的暗色規則時兩區都要同步）、續播膠囊、`.toc-count` 可點、`.anchor-share`、`mark.w2e-hl`、搜尋結果 `.kb-focus`、目錄 backdrop、目錄縮排導引線（**已移除**首頁「我的書籤」管理區塊的 `.w2e-bm-*`；**已移除**閱讀位置提示條 `.w2e-resume-*`，2026-10） |

**Design-token rule:** always use `var(--color-primary)`, `var(--radius-sm)`, etc. (defined in `00-base.css`) — never hardcode raw hex or pixel values in new CSS.

---

## OpenSpec docs

Behavioral specs live in `openspec/specs/<domain>/spec.md`. They define **what the code SHALL do** in GIVEN/WHEN/THEN format — keep them in sync after every code change.

| Spec | Covers |
|------|--------|
| `overview/spec.md` | CLI args, pipeline order, fast/skip modes, PDF + QA append, partial dev modes |
| `document-parsing/spec.md` | `.docx` parsing rules, QA merging |
| `pdf-parsing/spec.md` | `.pdf` → month chapters, date+source headings, reflow, source switching |
| `pdf-audio-map/spec.md` | PDF chapters ↔ site-root `audio_map/*.json` time ranges, build-time `.qa-play` injection, editor |
| `word-audio-map/spec.md` | Word chapters 01–12 ↔ reviewed `audio_map2/*.json` (`chapter_question_ids` keyed) |
| `qa-parsing/spec.md` | `qa/*.txt` → month chapters, audio playback data, proofreading badges, encoded audio paths |
| `html-generation/spec.md` | Chapter/index HTML structure, QA banner + badge placeholders + QA source link |
| `search/spec.md` | Search index generation, content extraction |
| `frontend-js/spec.md` | JS module responsibilities |
| `frontend-css/spec.md` | CSS module responsibilities |
| `static-assets/spec.md` | CSS/JS concatenation pipeline |
| `i18n/spec.md` | Simplified/Traditional conversion rules |

---

## Key data-flow contracts

### Python: Chapter object

`DocumentParser` returns `List[Chapter]`. Every downstream consumer (HTML generator, search generator) operates on this list. The shape is:

```
Chapter
  .title          str         chapter heading (may contain HTML)
  .filename       str         e.g. "chapter_01.html"
  .content        str         full HTML body (all paragraphs, QA pairs, etc.)
  .chapter_toc    str         pre-rendered inner TOC HTML
  .toc_items      List[TOCItem]
  .qa_count_metadata  QACountMetadata | None
  .is_qa          bool        True for chapters from the qa/ folder (adds source banner + per-segment audio/badge UI)
```

### JS: module communication

Modules communicate through **shared lexical scope** (concatenated into one IIFE) and:
- `W2E` namespace (`window.W2E`) — defined in `00-base.js`; register exported functions here
- `window.I18N_TEXT` — i18n dictionary (from `i18n-text.js`)
- `window.searchCacheManager` — IndexedDB cache (from `search-cache.js`)
- Legacy bare globals (`searchIndex`, `miniSearch`, `currentSearchResults`, `displayedResultsCount`) — declared in `01a-search-init.js`, consumed in `01b-e` modules

Module **load order** matters — it is determined by filename numeric sort.

---

## Editing rules

1. **Never edit `wenda2_ebook/` as the source of a feature** — see [Source vs generated output](#source-vs-generated-output-wenda2_ebook) above. Change `tool/word2ebook/` then rebuild.
2. **Never recreate** the monolithic `script.js` or `style.css` — edit the module files; `StaticAssetsManager` concatenates them.
3. **`I18nTemplateManager` is the sole template path** — `html_templates.py` has been deleted.
4. **`Constants` in `config/settings.py`** is the single source of truth for CDN URLs, index filenames, search weights, answerer names, and heading level ranges. Do not hardcode these elsewhere.
5. **i18n strings** shown in the UI should come from `config.yaml` (via `get_i18n_text`), not hardcoded in Python or JS.
6. **Simplified/Traditional generation**: use the parameterised `is_traditional` pattern — never duplicate logic for two language variants.
7. **CSS @media rules**: place all breakpoints in `05-responsive.css`; do not scatter `@media` blocks in component files.
8. **CSS design tokens**: use `var(--color-primary)` etc. (defined in `00-base.css` `:root`); never hardcode raw hex/pixel values in new CSS.
9. **Cross-module JS communication** goes through the `W2E` namespace (`window.W2E`), not implicit globals.

---

## After every code change

### 1. Update OpenSpec specs

When behaviour changes in any Python module or JS/CSS module, update the matching `openspec/specs/<domain>/spec.md`:

| Changed area | Spec to update |
|---|---|
| `main.py`, `Word2EBookConverter` | `overview/spec.md` |
| `core/document_parser.py` | `document-parsing/spec.md` |
| `core/pdf_parser.py` | `pdf-parsing/spec.md` |
| `core/audio_map_injector.py`, site-root `audio_map/` | `pdf-audio-map/spec.md` |
| `inject_word_chapters()` / `audio_map2/*.json` (`chapter_question_ids`) | `word-audio-map/spec.md` |
| `core/qa_parser.py` | `qa-parsing/spec.md` |
| `generators/html_generator.py`, `generators/toc_generator.py`, `templates/` | `html-generation/spec.md` |
| `generators/search_generator.py`, `core/content_processor.py` | `search/spec.md` |
| `assets/js/modules/*.js` | `frontend-js/spec.md` |
| `assets/css/modules/*.css` | `frontend-css/spec.md` |
| `templates/static_assets.py` | `static-assets/spec.md` |
| `utils/i18n_utils.py`, `utils/config_utils.py`, `config.yaml` | `i18n/spec.md` |

### 2. Keep unit tests passing

```bash
cd tool/word2ebook
python3 -m pytest tests/
```

- New function/class → add a test in `tests/test_<module>.py`
- Behaviour change → update the affected test
- Target: maintain ≥ 80% coverage on all non-parser modules

### 3. Adding a new JS or CSS module

1. Create the file with the correct numeric prefix in `assets/{js,css}/modules/`
2. Verify `StaticAssetsManager.get_full_{js,css}_content()` picks it up
3. Add/update the module table in `static-assets/spec.md`
4. Add a test in `tests/test_static_assets.py` confirming the new content appears in output
