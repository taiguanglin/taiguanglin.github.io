# taiguanglin.github.io — Agent Guide

> Repo-wide conventions only；各工具細節看它自己的 `AGENTS.md`／`README.md`（清單：`tool/AGENTS.md`）。
> 寧可改這裡（或工具文件），不要加 `.cursor/rules/*.mdc`。
> 規則已程式化守門，下文以「Guard:」標注；改完任何東西跑一次驗證入口即可。

## What this repo is

Static **GitHub Pages** site for TaiGuangLin（`taiguanglin.info` via `CNAME`）。Deploy = push to `main`（無 CI 建置）。行銷頁 chrome 為繁中（zh-TW）。

## 驗證與重建（唯一入口）

```bash
python3 tool/check_all.py [--pytest]   # 一鍵全站驗證（含 3 支 node harness）；--pytest 自動跑 tool/*/tests（鎖版 venv）
python3 tool/regen_all.py              # 一鍵重建全部 HTML 產物（兩套電子書→sync→audio_index→stories→sitemap）
tool/word_audio_map2/.venv/bin/python tool/word2ebook/gen_all.py    # → wenda2_ebook/（固定 12 章）
tool/word_audio_map2/.venv/bin/python tool/books2ebook/gen_all.py   # → ebook/
python3 tool/site_chrome/sync.py && python3 tool/site_chrome/sitemap.py
tool/infographic2webp.sh  # 只在新增／替換圖解原圖時跑（cwebp 版本會影響 thumbs 位元組）
python3 tool/audio_index/build_index.py
python3 tool/stories2html/extract.py && python3 tool/stories2html/build.py \
  && python3 tool/stories2html/build_index.py
```

- 重建是確定性的（來源沒改＝零差異）。一律用鎖版 venv（`utils/env_guard.py` 會自動切換並驗 PyMuPDF 版本），**不要 pip 安裝 root 依賴**。
- `sitemap.py` 的 `<lastmod>` 會把工作樹中未提交的檔案當成今天，所以 commit 前後產物一致；若仍因 commit 後的 `git log` 日期變動而讓 `--check` 失敗，再跑一次 `python3 tool/site_chrome/sitemap.py`。

## Golden rules

1. **先分清 source vs output**：generated 目錄只改產生器／來源後重建，不手改產物。
2. **電子書功能一律改 `tool/word2ebook/`（或 `tool/books2ebook/`）再重建**。`gen_all.py` 預設三段全跑＝固定 12 章；`--draft-only` 的 21 章底稿不可發布（`gen_all_and_push.py` 會在 push 前擋下）。播放鈕只改映射 JSON／注入器，不改章節 HTML。
3. **`qa2/`／`qa2_admin/` 是 `tool/qa2/` 的產物**：改 `tool/qa2/site/`（讀者網站）或 `tool/qa2/admin/`（校對網站）後用 `build.py` 重建，勿手改發布產物。
4. **`audio` 是本機 symlink**（gitignored），永不 commit 音檔。（Guard: check_repo_rules.py CH-2）
5. **root chrome（`shared.js`／`style.css`）≠ 電子書 `assets/`**；root `script.js` 已除役。（Guard: CH-6）
6. `/audio_map*/` 是校稿 UI＋音頻映射 SoT（規則見 `audio_map/AGENTS.md`、`audio_map2/AGENTS.md`）。
7. **三個圖解頁必須顯示 AI 免責聲明**：`infographic.html`、`world_model.html`、`cosmos.html`。（Guard: check_site.py AI_PAGES）
8. **共用 chrome CSS 的 SoT 是 root `style.css`**（`index.html` 內嵌 `<style>` 僅頁面本地）；多頁共用 class 必須進 `style.css`，注意 `:not(.x)` 測不了子元素，要用 `:not(:has(.x))`。改 chrome 後跑 `sync.py --check`。
10. **內部頁不得被索引**：`audio_map*/` 三條件缺一不可——頁面自帶 noindex meta、不進 sitemap、robots.txt Disallow。（Guard: check_site.py＋CH-5）robots.txt 不是存取控制，PAT 輸入欄真正的修法是移出公開 repo。
11. **頁面顯示圖片一律 WebP**，SoT 是 `tool/word2ebook/utils/image_markup.py`（品質 85，三個生成器共用）；crawler／manifest 例外以 check_repo_rules.py 的 `RASTER_ALLOWLIST` 管理，新增例外必附「為何不能是 WebP」。（Guard: CH-1）
12. **電子書初始畫面由伺服器端渲染，不得留給 JS**：TOC 的 `toc-expandable`／預設層級 `.hidden`／展開鈕狀態、閱讀設定（字級／行距／寬度，經同步 `<script>` 的 `reading-prepaint.js` 寫 `<html>` CSS 變數）都必須在首繪前輸出；兩套電子書層級解析須同規則。根因與細節見 `tool/word2ebook/AGENTS.md` 與 openspec。（Guard: `tool/word2ebook/tests/test_html_generator.py::TestTOCInitialState`＋`test_static_assets.py` 的 `test_prepaint_js_*`）
13. **段落跟播三不變量**（Guard: `tool/books2ebook/tests/test_follow_along_build.py`；細節見 `tool/books2ebook/README.md`）：
    - pid＝段落文字雜湊，改文字正規化＝pid 全換、跟播靜默失效。修法：`python3 tool/books2ebook/sync_para_pids.py --apply` → 重建 `ebook/`。
    - 原檔 PDF「點陣掉字」要掃文字層：全書掃描 `tool/books2ebook/check_dropped_glyphs.py`；修復流程（`fix_lengyan_dropped_glyphs.py`）與守門測試見 README。
    - `reviewed=true` 是唯一開關；`audio_map3/*.json` 與 `ebook/*.html` 不得手改後直接 commit。問答錄映射 qid 碰撞由 `tool/word2ebook/core/audio_map_guard.py` fail closed。
14. **經文必須輸出為 `.sutra-text` 區塊**（經文置頂、樣式、搜尋錨點、每日精選經文防線都只認它），且盡量不改區塊切分（pid 與搜尋／每日精選連動）。判定細節與例外（金剛經／圓覺經重引條目、六祖壇經併偈、章首全文不置頂、成書兩本無置頂）見 `tool/books2ebook/README.md`；改判定後重跑 `tool/daily_quotes/` 三支管線。（Guard: `tool/books2ebook/tests/test_sutra_markup.py`＋`test_sutra_pin_wrappers.py`＋`test_liuzu_recited_merge.py`）
15. **SEO 由產生器負責、不得手改產物**：`sitemap.xml` 由 `tool/site_chrome/sitemap.py` 唯一產生（未提交變更的檔案 lastmod 自動標今天，commit 前後產物一致）；跳轉頁（`wenda2_ebook/13–21*.html`）noindex,follow＋canonical＋不進 sitemap；每頁恰好一個 JSON-LD＋動態描述（繁體頁須在 `convert_html_to_trad()` 之後注入）；`search_index*.json` 由 robots Disallow 但 `assets/` 不可擋。（Guard: check_site.py＋各 `test_seo_jsonld.py`＋`tool/site_chrome/tests/test_sitemap.py`）推送後 `gen_all_and_push.py --indexnow` 通知 Bing 重抓。
16. **每個工具目錄都要有入口文件（README.md／AGENTS.md），且頂層腳本都要在文件中列出**：新增腳本未寫文件等同對下一個 agent 隱形；`audio_map2/tools/` 與 `audio_map3/skills/*/scripts/` 的長尾輔助腳本同樣要列在各自的 README／skill Markdown。（Guard: `check_repo_rules.py` CH-11／CH-12／CH-13）
17. **現役程式與文件不得寫死個人 home 路徑**（`/Users/<name>/…`、`/home/<name>/…`）：改用 `Path.home()`／`~`／`$HOME`，讓其他機器與 agent 也能跑；歷史報告與資料 JSON 除外。（Guard: CH-14）

## Directory map

### Root 頁面（hand-edited；除非註明）

| Path | Role / Rebuild |
|------|----------------|
| `index.html` | Landing。故事卡可被 `tool/stories2html/build_index.py` 補丁。「每日精選」依本地日期播種輪播；**觸控滑動必須走 Touch Events**（`touchmove`+`passive:false`，Android Chrome 的 pointer 串流會被 `pointercancel` 中斷），改手勢／DOM id 後跑 `node tool/site_chrome/daily_quote_swipe_harness.js`。 |
| `stories.html` | 故事列表殼；列表區塊由 `build_index.py` 更新。 |
| `infographic.html` | 圖庫：`thumbs/`（640px）格＋`webp/` 燈箱（`data-src`）。 |
| `world_model.html` | 三千大千世界立體模型（three.js）。獨立終點頁、不掛導覽；素材 `tool/world_model/`。 |
| `cosmos.html` | 娑婆世界宇宙圖（three.js）。獨立終點頁、不掛導覽。 |
| `404.html` | GitHub Pages 404，自帶 noindex、不進 sitemap。（Guard: CH-10） |
| `shared.js`, `style.css` | root＋`stories/` 共用導覽／版型（規則 8）。 |
| `lang-switch.js` | 全站繁/簡切換：一般頁 OpenCC 即時轉換；電子書區依偏好跳轉 `XX`↔`XX_trad`。一對多誤轉字集須與 `tool/word2ebook/utils/i18n_utils.py` 同步（Guard: CH-4）。**每頁都要含**（`audio_map*/` 刻意不加）；跨語系轉址保留 `location.hash`、繁簡雙頁段落 id 完全相同，改後跑 `node tool/site_chrome/lang_switch_harness.js`。 |
| `sitemap.xml` | 由 `tool/site_chrome/sitemap.py` 產生（勿手改；`--check` 可驗）。 |
| `robots.txt`, `CNAME` | Crawl／domain 設定。 |
| `sw.js`, `manifest.webmanifest` | PWA：入口為新版問答錄 `/qa2/index_trad.html`；`wenda2_ebook/`、`ebook/`、`qa2/` 頁面與搜尋／內容資料 network-first（部署後開頁即最新，離線才吃快取）；音檔永不快取。 |

### Content & media

| Path | Kind | Notes |
|------|------|-------|
| `問答錄2/` | Source | Word＋月度 PDF，`gen_all.py` 預設輸入。 |
| `wenda2_ebook/` | **Generated** | 問答錄2 舊版 12 章電子書；本機殘留的 `wenda2_ebook_sep/` 已除役，勿編輯勿提交。 |
| `stories/` | Hybrid | 原始檔＝source；`*.html`＋`assets/img/` 由 stories2html 產生。 |
| `infographic/` | Assets | 圖解圖片，WebP only（`webp/`＋`thumbs/`）。 |
| `images/` | Assets | 全站共用圖；顯示用一律 WebP，例外見規則 11。 |
| `fonts/` | Assets | 自架字型子集；新增頁面／用字後跑 `tool/fonts/build_fonts.py`。 |
| `audio` | External symlink | 本機 `.opus` 庫（不在 git）；`index.html` 由 `tool/audio_index/build_index.py` 產生，勿手改。 |
| `audio_map/` | UI＋SoT | 分類版校對 UI；月份 JSON 唯一真相就在這裡（`tool/pdf_audio_map/`、注入器直接讀寫）。規則：`audio_map/AGENTS.md`。 |
| `audio_map2/` | UI＋data | 時間序 Word 彙總（2024-02…2025-05）校對；完成判定以 `meta.lastPlayed` 為準。規則：`audio_map2/AGENTS.md`。 |
| `audio_map3/` | UI＋data | 講經系列段落↔音檔對齊（`tool/jiangjing_para_map/build_maps.py` 產出）；只注入 `reviewed=true` 講次。 |
| `books/` | Source | 九本著作 PDF＋《感恩與講經》卷首（後者不算一本書）。 |
| `ebook/` | **Generated** | 坐禪＋講經系列合集電子書，由 `tool/books2ebook/gen_all.py` 重建。 |
| `vendor/` | Assets | 自架第三方 JS（OpenCC、three.js）；只升級不改寫。 |
| `DESIGN.md` | Doc | 非電子書頁面的視覺規格；改 root／`qa2/`／`stories/` 樣式前先讀。 |
| `docs/wenda2-redesign/` | Doc | 問答錄2 重新設計的設計文件（`DESIGN.md`）與實作文件（`IMPLEMENTATION.md`，歷史基準）；目前狀態、決策與未辦事項以 `tool/qa2/HANDOFF.md` 為準。 |
| `qa2/`, `qa2_admin/` | **Generated** | 坐禪之問答錄 2 新版電子書讀者網站／校對網站，由 `tool/qa2/` 重建（發布用 `tool/qa2/publish.py --push`），勿手改；與舊版 `wenda2_ebook/` 暫時共存（2027-01-02 決定）。 |
| `qa2_data/` | Source | 問答錄2 新系統的資料（由 `tool/qa2/` 匯入，已上線於 `qa2/`／`qa2_admin/`）；規則見 `tool/qa2/README.md`。 |
| `錯字複查報告_2026-12-22.md`, `search_index_rebuild_research.md` | Doc (archive) | 歷史調查報告，不隨程式碼維護。 |

### Tools (`tool/`)

工具清單、用途與依賴圖見 **`tool/AGENTS.md`**（Guard: CH-8 保證每個工具都列入）。

## Main data flows

- **問答錄2 電子書**：`問答錄2/*.docx+*.pdf` → `tool/word2ebook/gen_all.py`（stage 1 就地重建 21 章底稿＋注入 `audio_map/*.json`）→ `tool/qa_split_ebook/extract.py`（stage 2）→ `gen_classified.py`（stage 3 轉 12 章發布版、13–21 換跳轉頁）。PDF 每則都須有分類紀錄（準則 SoT：`tool/qa_curation/`），否則 stage 3 失敗。發布版**永遠 12 章**。
- **坐禪＋講經電子書**：`books/*.pdf` → `tool/books2ebook/gen_all.py` → `ebook/`。
- **音頻映射**：SRT/opus → `tool/pdf_audio_map/` → `audio_map/*.json`（單一 SoT，`/audio_map/` UI 直接讀寫）；`audio_map2/*.json` 由 `tool/word_audio_map2/build_maps.py` 產生（重分段後以 `link_chapters.py` 寫回章節對應）。
- **實修故事**：`stories/<original>` → `extract.py` → `build.py` → `build_index.py`（補丁 `stories.html`／`index.html`／sitemap）；新故事註冊在 `tool/stories2html/docs.py`。
- **每日精選**：兩套電子書 `search_index_trad.json` → `tool/daily_quotes/`（`build_quotes.py` → `select_1095.py` → `audit_quotes.py`）→ 根目錄 `daily_quotes.json`；經文防線 SoT 是 `tool/daily_quotes/scripture_filter.py`。
- **ASR／去雜音**（離線，不參與部署）：mp3 →（`tool/audio_denoiser`）→ `tool/sense_voice` → srt/txt → `tool/pdf_audio_map`（補漏）。

首頁雙入口：新版電子書＝`qa2/`（生成，由 `tool/qa2/site/build.py` 重建）；舊版 12 章電子書＝`wenda2_ebook/index_trad.html`（生成）。

## Where to edit

| Want to change… | Edit… | Then… |
|-----------------|-------|-------|
| 電子書 UI／搜尋／i18n | `tool/word2ebook/` | `gen_all.py`（一鍵版 `gen_all_and_push.py`） |
| 坐禪/講經電子書 | `tool/books2ebook/` | `gen_all.py` |
| 段落跟播 | `audio_map3/*.json`＋`tool/books2ebook/` | `sync_para_pids.py --apply` → `gen_all.py` → pytest（規則 13） |
| 電子書原文 | `問答錄2/` | `gen_all.py` |
| 播放鈕時間 | `audio_map/*.json`（PDF 13–21）、`audio_map2/*.json`（Word 01–12） | `tool/qa2/audio_tail/sync_from_maps.py --apply`（同步 qa2_data）→ `tool/word2ebook/gen_all.py`（重建 `wenda2_ebook/`）→ commit → `python3 tool/qa2/publish.py --push`（重建並推送 `qa2/`） |
| Landing／導覽 | root HTML＋`shared.js`／`style.css` | `sync.py --check` → commit |
| 故事 | stories2html＋原始檔／`docs.py` | extract → build → build_index |
| 圖解 | `infographic/`、`infographic.html` 等圖解頁 | AI 免責聲明勿移除（規則 7）→ `sync.py --check` |
| 問答錄 2 讀者／校對網站 | `tool/qa2/site/`、`tool/qa2/admin/` | 以鎖版 venv 跑 `build.py` 重建 `qa2/`、`qa2_admin/` |
| 3D 模型頁 | `world_model.html`、`cosmos.html` | commit（素材 `tool/world_model/`） |

## 文件分工

跨工具／站台級慣例放這裡；單一工具內部放該工具的 `AGENTS.md`／`README.md`（清單與依賴：`tool/AGENTS.md`）。
