# qa2/site：讀者網站與搜尋

由 `qa2_data/` 產生靜態網站。預設輸出到 `tool/qa2/build/site/`（不進版控）；發布由 `tool/qa2/publish.py --push` 統一重建到根目錄 `qa2/`（已上線：`https://taiguanglin.info/qa2/`，繁體入口 `index_trad.html`）；手動時用 `--out qa2`。
規格見 `docs/wenda2-redesign/DESIGN.md` §6、§7.1、§9、§11。

| 路徑 | 用途 |
|---|---|
| `build.py` | 建置。只改寫有變動的檔案，並列出變動與待處理的段落 |
| `model.py` | 讀資料並決定什麼可以公開：未通過檢查的 AI 稿、匿名暱稱、繁體轉換與例外 |
| `pages.py` | 靜態頁 HTML |
| `strings.py` | 介面文字（繁體撰寫，建置時轉簡體） |
| `indexer.py` | 搜尋索引 |
| `qtext.py` | 字形統一、拼音、分片、序號壓縮 |
| `tables.py` → `tables/*.json` | 產生字形對照表與單字拼音表，兩個 JSON 進版控 |
| `assets/prepaint.js` | 首繪前套用語言、深色、閱讀設定、目錄展開狀態與側欄（同步載入，不可 defer） |
| `assets/app.js` | 每頁共用：單段切換書稿與口語稿、書籤、分享、閱讀設定、`s.html` 轉址；在 `/qa2/` 註冊根目錄 `/sw.js`（PWA） |
| `assets/toc.js` | 目錄元件：首頁、原 12 章、日期，以及閱讀時的側欄與抽屜 |
| `assets/view.js` | 原 12 章、日期、標籤、書籤 |
| `assets/find.js` | 搜尋頁畫面與篩選 |
| `assets/search.js`、`assets/text.js` | 搜尋核心，不碰 DOM，node 與瀏覽器共用 |
| `assets/render.js` | 讀資料檔、組出段落 |
| `assets/player.js` | 播放器，支援多區間與跨檔 |
| `accept.py` | 以全部資料驗收（建置四次，約 4～7 分鐘） |
| `browser_check.mjs` | 用本機 Chrome 在 375 px 與桌面寬度實際操作一遍 |

## 指令

```bash
PY=tool/word_audio_map2/.venv/bin/python
$PY tool/qa2/site/build.py              # → tool/qa2/build/site/（--data、--out、--changes N）
$PY tool/qa2/site/tables.py             # 只在改字形或拼音規則時跑，會改變全部索引
$PY -m pytest tool/qa2/tests/test_site.py
$PY tool/qa2/site/accept.py

# 瀏覽器檢查。第二個目錄是測試資料，有 AI 稿、標籤與匿名段落
$PY tool/qa2/tests/fixtures/site_data.py tool/qa2/build/sample-data
$PY tool/qa2/site/build.py --data tool/qa2/build/sample-data --out tool/qa2/build/sample
node tool/qa2/site/browser_check.mjs tool/qa2/build/site tool/qa2/build/sample
SHOTS=tool/qa2/build/shots node tool/qa2/site/browser_check.mjs tool/qa2/build/site   # 只截圖：手機與桌面、淺色與深色

# 預覽（從 repo 根目錄開，才讀得到 /audio 與 /fonts）
python3 -m http.server 8000             # http://localhost:8000/tool/qa2/build/site/index.html
```

預覽時文字、搜尋都正常，但音檔網址是 `../audio/`，要掛在 `/qa2/` 才能播放；
`browser_check.mjs` 內建的伺服器就是這樣掛的。

## 產物

| 路徑 | 內容 |
|---|---|
| `index.html`、`t-*.html` | 目錄與各節，不需 JavaScript 即可閱讀；`_trad` 為繁體 |
| `view.html`、`search.html`、`s.html` | 由資料檔組成，`noindex` |
| `data/s/*.json`、`data/t/*.json` | 簡、繁段落文字，每檔 8 個序號 |
| `data/idx/{g,p,u}/*.txt` | 相鄰兩字、同音、單字索引，各 256 片 |
| `data/id/*.json` | 段落 ID 與舊錨點 → 目前位置 |
| `data/{new,legacy,sessions,status,tags,synonyms}.json`、`data/day/` | 目錄、日期、篩選用的清單，開場與收場 |
| `build_manifest.json` | `source_commit`、可收錄頁面、每段內容雜湊 |

`source_commit` 在 `qa2_data/` 有未提交的修改時為 `null`，所以要先提交資料再建置。

## 目錄

- 展開收合是原生 `details`，不開 JavaScript 也能用。`toc.js` 只加上記住、篩選與標示目前位置。
- 首頁由 `pages.py` 的 `tree()` 輸出，其他地方由 `toc.js` 的 `branch()` 組出，結構必須相同（`browser_check.mjs` 會比對）。
- 展開的節點存在 `localStorage` 的 `qa2-toc-new`、`qa2-toc-legacy`、`qa2-toc-date`；側欄關閉記在 `qa2-side`。
  只記讀者自己的操作，因篩選或目前位置而展開的不記。
- 抽屜開著時瀏覽紀錄多一筆，所以返回鍵會關閉它。從抽屜換節會取代那一筆，再按返回就回到原本那一節。
- 側欄與抽屜的分界是 1200 px，`site.css` 與 `toc.js` 的 `wide` 要一起改。
- `site.css` 的 `--bar` 是導覽列高度，篇名黏在它下方；改導覽列高度時要跟著改。
- 篇數與名稱都來自 `qa2_data/toc/`，不要在程式裡寫死。

## 規則

- **預設顯示書稿**（使用者 2027-01-01 決定）。沒有書稿或檢查未通過時顯示口語稿，並標「書稿整理中」。
  文字模式只有 `book` 與 `verbatim`；舊的 `auto` 當成 `book`。
- **能不能公開只在 `model.py` 判斷。** 之後的程式一律用它的結果，不要另外去讀 `qa2_data/`。
- `qtext.py` 與 `assets/text.js` 是同一套規則；`pages.py` 的 `segment()`、`pick()` 與 `assets/render.js` 也是。
  改一邊就要改另一邊，前者由共用案例 `site_text_cases.json`、後者由 `browser_check.mjs` 比對。
- 一次搜尋最多讀 6＋4＋3 片索引（`search.js` 的 `LIMIT`）。放寬前先用 `accept.py` 看下載量，上限 300 KB。
- 匿名是比對文字：同名、繁簡不同、本人段落裡的同音寫法會換掉；語音辨識寫成完全不同的字，或只唸暱稱的一部分，就找不到。
  出現在 20 段以上的暱稱視為一般詞語，在別人的段落只換稱呼位置。設匿名後要看一次該段。
- 一律先顯示書稿，沒有總開關。單段切換只在目前頁面有效，不寫進網址；分享該段時，連結以 `?mode=verbatim` 帶上它目前顯示的文字，只套用在連結指向的那一段。
- 段落預設照日期由舊到新，讀者可在目錄各節、原 12 章、標籤頁切換「日期正序／日期倒序」（按鈕在標題列靠右），記在瀏覽器（`qa2-order`）；倒序時同一天的段落維持原順序。`toc.new_order`（範本或管理員排的順序）只用在匯出的書。
- 首頁序言取自 `qa2_data/book/front_matter/`，用原生 `<details>` 收合。
- 段落不再顯示出處與音檔連結；問句結尾不加日期，日期與時間（`asked_on`／`asked_time`，缺提問日期時用場次日期）放在播放鈕右側的 `.when`。書籤與分享在標籤列最右側（`.meta` 內的 `.acts`）。搜尋結果與開場／收場仍顯示出處與音檔。
- `.seg` 的日期放在 `data-day`（場次），`prepaint.js` 的日期排序與 `browser_check.mjs` 都讀它，不要改回從連結取。
- 使用者資料一律以文字節點插入，不用 `innerHTML`。
- 自架字型的子集缺約 1,900 個簡體字，所以內文與簡體標題用系統字型，只有繁體標題用 `Noto Serif TC`。
- 每頁都引用根目錄 `/manifest.webmanifest`（`start_url` 為 `/qa2/index_trad.html`），並由 `app.js` 在 `/qa2/` 註冊根目錄 `/sw.js`；SW 安裝時預先快取簡繁首頁，瀏覽過的 `qa2/` 頁面與 `data/` 檔案以 network-first 快取供離線閱讀。
