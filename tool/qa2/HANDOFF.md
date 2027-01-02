# 問答錄2 新系統：進度與接手步驟

更新：2027-01-01 08:45。給接手的人或模型。先讀本檔，再讀 `README.md`；要改規則時才讀 `docs/wenda2-redesign/DESIGN.md`。
一律用正體中文回覆使用者，程式註解照周圍檔案的寫法。

## 0. 不可做的事

1. **標「等同意」的步驟，使用者沒有明確同意就不可執行。** 不可自行推定，也不可由另一個模型代替同意。
2. 使用者 2027-01-01 早上要求在 07:57 前把全部檔案提交並推送一次（是否成功看 `git log origin/main`）。之後的推送仍要先問。提交時逐檔 `git add 路徑`，不可用 `git add -A` 或 `git add :/`，因為另有其他工作同時在改這個 repo。
3. `tool/books2ebook/gen_all_and_push.py` 會提交整個工作樹；`qa2_data/`、`tool/qa2/` 有改到一半的內容時不可執行。
4. 不可刪除 `qa2_data/.frozen`，有這個檔案時也不可重跑 `import_all.py`。不可刪掉 `draft/build/batches/` 或重跑 `batch.py make`。
5. 不可為了讓檢查通過而放寬檢查、改測試或改 `RULES.md`。
6. 本檔、`REPORT.md`、`docs/` 會公開，只寫段落 ID，不寫提問內容或暱稱。
7. 不可把 `audio_map/`、`audio_map2/` 的時間覆蓋到 `qa2_data/`。
8. 檢查失敗而原因不明時，停下來回報，不要試著繞過。

`build/`、`input/`、`draft/build/`、`audio_tail/build/` 都不進版控，只在使用者這台電腦上。

## 1. 進度

| 階段 | 狀態 |
|---|---|
| 1 資料搬遷 | 完成 |
| 2 準則、試稿、目錄、標籤 | 完成，使用者 2027-01-01 同意 |
| 消業篇 12 條 | 完成，照使用者同意的建議寫入 |
| 3 結尾修剪 | 350 段有候選值並機器試聽過；其餘約 8,844 段還沒辨識；套用**等同意** |
| 4 讀者網站 | 完成，已上線：`https://taiguanglin.info/qa2/`（繁體入口 `index_trad.html`） |
| 5 管理員網站 | 完成，已上線：`https://taiguanglin.info/qa2_admin/`（noindex＋robots Disallow；仍在模擬的 GitHub 上測） |
| 6 全量改稿、歸類 | 完成，308 批全部寫入，不要重做 |
| 7 匯出 | 完成；EPUB 未經 epubcheck，版面未經人眼確認 |
| 8 切換、刪除舊系統 | 未開始，**等同意** |

全庫 9,271 段：AI 稿通過 8,450、未通過 1（`question-219ea3dcb722`，見 §5）、已校對 820；沒有未歸類的段落。

### 1.1 使用者 2027-01-01 早上的五項要求：都已完成

| 要求 | 做法 |
|---|---|
| 首頁放師父的序言，預設收合 | `site/pages.py` 的 `prefaces()`，原生 `<details>`；內容在 `qa2_data/book/front_matter/`，匯入時漏掉的 4 處追蹤修訂文字已補 |
| 可選日期正序或倒序 | 目錄各節、原 12 章、標籤頁的標題列有「日期正序／日期倒序」（與標題、段數同一行，靠右對齊；寬度不夠才換行），選擇記在瀏覽器（`qa2-order`）；同一天的段落維持原順序。只有一個日期的清單不顯示按鈕。排序在 `site/assets/prepaint.js` 的 `byDate()` |
| 段落照日期排列 | 讀者網站預設由舊到新；`toc.new_order`（範本或管理員排的順序）只用在匯出的書，見 `export/content.py` 的 `segs()` |
| 預設書稿，點「書稿」才切到口語稿 | 每段頂端右側一顆「書稿 ⇄」，滑鼠移上去不變文字，按一下才切換；觸控裝置一直有框線 |
| 不要總開關 | 已移除；`?mode=verbatim` 只套用在分享連結指向的那一段 |

書籤頁仍是「最近加入的在前」，沒有改成照日期。使用者若要改，在 `site/assets/view.js` 的 `bookmarks()`。

讀者畫面不顯示「AI 整理、可能有誤」之類文字，AI 稿也只標「書稿」（使用者決定，不可加回）。Word 匯出則保留「【未校對 N】」編號，供對照未校對清單。

### 1.2 使用者 2027-01-01 下午的三項調整：都已完成

| 要求 | 做法 |
|---|---|
| 段落不再顯示出處與音檔連結 | `site/pages.py` 的 `segment()` 與 `assets/render.js` 拿掉 `.from`、`.file`；舊目錄依日期排列改用 `data-day`（`prepaint.js`），不再從出處連結取日期。搜尋結果與開場／收場仍保留出處與音檔 |
| 問句結尾的日期改到播放列 | 問句不再加 `（日期）`；改成播放鈕右側的 `.when`，有 `asked_time` 時顯示到分鐘（無 `asked_on` 時用場次日期的日期），資料檔帶上 `time`。`wenda2_ebook` 的顯示規則相同 |
| 書籤與分享移到標籤列最右側 | `.acts` 放進 `.meta`，用 `margin-left: auto` 靠右，省一行高度 |

書稿／口語稿切換鈕只顯示目前文字「書稿 ⇄」或「口語稿 ⇄」，滑鼠移上去不改變文字、外觀或邊框顏色，直接按一下就切換（使用者 2027-01-01 要求，取代原本移上去變成「切換成口語稿」按鈕的做法）；`aria-label` 仍說明按下會換成哪一種。

### 1.3 抽查結果

- 抽查 100 段，沒發現漏掉意思或添加內容。
- 掃描 8,451 段 AI 稿，寫法不一致但不影響意思：中文與阿拉伯數字混用 118、結尾留有收場語或「好吧」97、開頭「这位…」75、提問空白 6（原文就遺失）。後三種多半是原話，不可機械刪除。

## 2. 指令

都在 repo 根目錄執行。zsh 不會拆開變數裡的多個字，所以變數只放直譯器路徑：

```bash
PY=tool/word_audio_map2/.venv/bin/python
SV=tool/sense_voice/.venv/bin/python
```

改過任何程式或資料後，依序執行，全部要通過：

```bash
$PY tool/qa2/schema/check_data.py
$PY tool/qa2/tests/fixtures/site_data.py tool/qa2/build/sample-data
$PY tool/qa2/site/build.py --data tool/qa2/build/sample-data --out tool/qa2/build/sample
$PY tool/qa2/site/build.py
node tool/qa2/site/browser_check.mjs tool/qa2/build/site tool/qa2/build/sample   # 應為 209 項全過
$PY tool/qa2/site/accept.py                 # 約 5 分鐘，執行中不要改檔案
$PY -m pytest tool/qa2/tests -q
python3 tool/check_all.py --pytest
```

- 範例站（`build/sample`）沒有一起重建會誤報失敗。
- 管理員的瀏覽器測試（含在 pytest 裡）偶爾因電腦忙而逾時，先單獨重跑再判斷。
- 改過書稿、序言或順序，要重匯：`$PY tool/qa2/export/export.py word --part 消业 --lang s t`，再跑 `$PY tool/qa2/export/roundtrip.py`，結尾應為「✓ 一致」。

給使用者試用：

- 讀者網站：`python3 -m http.server 8000`，開 `http://localhost:8000/tool/qa2/build/site/index.html`（這個伺服器不能播音頻）。
- 管理員網站：`node tool/qa2/admin/dev/serve.mjs --port 8010`，開 `http://127.0.0.1:8010/tool/qa2/admin/`，權杖填 `test-token`，儲存只寫在記憶體。

## 3. 音頻結尾修剪

會長時間占用 CPU、GPU。**先確認楞伽經影片工作已結束**，下面的指令沒有輸出才開始：

```bash
pgrep -fl lengqie
```

### 3.1 可以直接做（只寫快取，不改資料）

```bash
for k in 0 1 2 3; do $SV tool/qa2/audio_tail/tail_trim.py decode --shard $k/4 > tool/qa2/audio_tail/build/decode_$k.log 2>&1 & done; wait
$SV tool/qa2/audio_tail/tail_trim.py classify
$SV tool/qa2/audio_tail/tail_trim.py listen
```

先前估計辨識約需電腦 5 小時，複聽約 12 小時。兩者都可中斷，重下同一個指令會續跑。

判讀 `listen` 的結果（存於 `audio_tail/build/listen.json`）：

| 結果 | 意義 | 處理 |
|---|---|---|
| 通過 | 答案完整 | — |
| 結尾多出其他文字 | 仍留有下一題的話，沒有切掉答案 | 可接受 |
| 兩者都對不上，需看文字 | 文字與錄音不同 | 列出 ID 回報 |
| **修剪後少了答案結尾** | 可能切到答案 | **有一段就不可套用**，列出 ID 回報 |

不要自行調整 `tail_trim.py` 的門檻。規則一改，就要重新抽樣試聽。使用者無法自己試聽，所以只能靠工具判斷。

### 3.2 套用（等同意）

```bash
$PY tool/qa2/audio_tail/apply.py apply
$PY tool/qa2/audio_tail/apply.py check
$PY tool/qa2/schema/check_data.py
```

- `check` 列出的「提前超過 8 秒」要逐一對照 `listen.json`。
- 出錯就還原：`$PY tool/qa2/audio_tail/apply.py revert`。

## 4. 上線（2027-01-01 已由使用者確認網址並發布）

已上線：

1. 讀者網站：`$PY tool/qa2/site/build.py --out qa2` → 根目錄 `qa2/`，網址 `https://taiguanglin.info/qa2/`（繁體入口 `index_trad.html`）。
2. 管理員網站：`$PY tool/qa2/admin/build.py --out qa2_admin` → 根目錄 `qa2_admin/`，網址 `https://taiguanglin.info/qa2_admin/`（noindex＋robots Disallow，沒有權杖不能寫入，但任何人都能打開）。
3. `tool/site_chrome/sitemap.py` 已收錄 `qa2/` 的可索引頁面（`view`、`search`、`s` 是 noindex，自動跳過）；`check_site.py` 已把 `qa2_admin` 納入三守門。
4. `robots.txt` 已有 `/qa2_admin/`、`/tool/qa2/admin/` 的 Disallow。

仍未做：

1. **`tool/qa2/publish.py` 還沒寫**，規格在 `docs/wenda2-redesign/IMPLEMENTATION.md` §9。管理員網站的發布頁已經叫使用者執行它。要點：預設只預覽，`--push` 才推送；只提交 `qa2/`、`qa2_admin/`、`sitemap.xml`；遠端有新提交時只允許快轉；不可強制推送。
2. 現有網站的首頁與導覽還沒有連到新網站。要不要放連結、放哪裡，問使用者。
3. 音檔路徑 `../audio/` 與舊電子書相同；`audio/` 不進版控，線上能否播放取決於部署端是否提供 `/audio/`。

舊網站（`wenda2_ebook/`、`wenda2/`、`audio_map*/`）在階段 8 之前必須照常運作，不可改動。

## 5. 等使用者決定或提供

| 項目 | 說明 |
|---|---|
| 套用結尾修剪 | §3.2 |
| 切換與刪除舊系統 | `IMPLEMENTATION.md` §10，切換與刪除分兩次提交 |
| 真 GitHub 存檔測試 | 需要私人測試 repo，以及只授權該 repo「Contents 讀寫」的權杖。權杖直接填在頁面上，不可貼進對話或檔案 |
| 建議不收 191 段 | 理由在各批 `draft/build/batches/bNNN.txt` 的 `@@` 行，也列在管理員網站的待辦 |
| 標了 `privacy` 32 段、`unclear` 320 段 | 在管理員網站逐段看 |
| 暱稱含或疑含電話號碼 | `b155` #16、`b175` #5、`b240` #18、`b279` #15、`b281` #3；`b111` #10 疑含真名 |
| 可能也要標個資 | `b186` #24、`b203` #1、`b210` #21、`b249` #2、`b250` #5、#8、#9 |
| 是否收錄 | `b085` #8、`b188` #14、`b300` #7、`b277` #9（可與 #10 合併） |
| `question-219ea3dcb722` | 檢查未通過是因為移回了誤放的提問，內容沒有漏；讀者目前看到口語稿 |
| 版面 | 請使用者用 Word 開 `build/export/word/消业_简体.docx`；PDF 目前是 A5。EPUB、PDF 放哪裡（文件建議 PDF 用 GitHub Release）、是否分冊也要問 |

（`bNNN` #N 是 `draft/build/batches/` 的批次與序號，只在本機。）

## 6. 其他待辦

- **音頻更正已查證：** 提交 `60b3164` 在 `audio_map*/` 改動時間的 13 段，`qa2_data/` 都已是更正後的數值，不必再處理。
- **看截圖：** 先前的模型不能讀圖；現有截圖拍於 2027-01-01 07:48，之後又改了切換鈕位置與標題列，要先重拍。能讀圖的模型請看 `build/shots/`，先看 `mobile-dark-2-index-open.png`、`mobile-light-5-section-toc.png`、`desktop-light-4-section.png`。重拍：`SHOTS=tool/qa2/build/shots node tool/qa2/site/browser_check.mjs tool/qa2/build/site`。
- **匯出：** `build/export/` 的 `pdf/`、`epub/`、`html/` 是 2027-01-01 00:03 的舊版，對外提供前要重匯。EPUB 要跑一次 epubcheck（這台電腦沒有可用的 Java）。
- **未測：** 實體手機、Safari、Firefox、螢幕報讀器、微信內建瀏覽器。
- **已知小問題：** 手機播放跨檔錄音時檔名被擠得很窄；原 12 章有兩個節點既有段落又可展開，部分報讀器可能讀不出連結。
- **待處理的段落：**
  - `question-fdd9990c5009`：來源註明以下音頻缺失。
  - `question-5dafa1f264b1`、`question-219ea3dcb722`：回答欄混入提問。
  - `question-37b35cba5903-1`：錄音比文字多很多。
  - `question-af36b4dc0190`：只有標記文字，建議不收。
  - `question-29d8e9c45c94`：結尾仍含下一題的引言。
  - `2024-08-12-main` 第 8、9 段：時間重疊約 0.2 秒。
- **校對時要聽錄音的書稿：** `b082` #4、`b272` #3、`b298` #12。

## 7. 日後有新的答疑要改稿

檔案格式見 `draft/batch.py` 開頭，分工見 `draft/WORKER.md`，準則見 `draft/RULES.md`。

1. **改稿：** 讀 `RULES.md` 全文與 `bNNN.src.md`，寫 `bNNN.txt`。每段都要寫，不可用「同上」或省略號代替。
2. **歸類：** 寫 `bNNN.labels.txt`，只能用既有節點與標籤；沒把握時最後一欄寫「低」。
3. **自動檢查：** `$PY tool/qa2/draft/batch.py check bNNN`。「✗」要改好；「提示」要逐條對照原文。
4. **獨立複查：** 由沒有參與改稿的一輪回答 `RULES.md` §8 的三個問題，寫 `bNNN.review.txt`。不可由改稿的同一輪自己寫「通過」。
5. 有問題的段落重寫並再複查一次；仍有問題就保留說明，讀者會看到口語稿。
6. **寫入：** `$PY tool/qa2/draft/batch.py apply bNNN --model 實際使用的模型名稱`，再跑 `check_data.py`。`apply` 可以重跑，不會覆寫已校對或使用者改過的內容。

換模型後先只做 3 批給使用者看。一批重寫後仍有超過 10% 未通過，或發現編造師父沒說的話，就停止並回報。
