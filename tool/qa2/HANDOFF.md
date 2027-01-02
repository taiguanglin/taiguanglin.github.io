# 問答錄2 新系統：現況、規則與接手步驟

更新：2027-01-02。給接手的人或模型。先讀本檔，再讀 `README.md`；要查設計背景才讀 `docs/wenda2-redesign/`（設計文件保留原案，現況一律以本檔為準）。
一律用正體中文回覆使用者，程式註解照周圍檔案的寫法。

## 0. 目前狀態

- **新舊系統暫時共存**（使用者 2027-01-02 決定）。舊系統（`wenda2_ebook/`、`audio_map*/`、`tool/word2ebook/` 等）維持運作，**不執行** `IMPLEMENTATION.md` §10 的切換與刪除；除非使用者之後明確改口。
- 新版讀者網站已上線：<https://taiguanglin.info/qa2/>（繁體入口 `index_trad.html`）；管理員網站已上線：<https://taiguanglin.info/qa2_admin/>（noindex＋robots Disallow）。
- 發布入口 `tool/qa2/publish.py`：預設只預覽；`--push` 驗證、重建 `qa2/`、`qa2_admin/`、`sitemap.xml`，跑 `check_all.py` 後逐檔提交並推送。遠端只允許快轉，不可 force。
- **收錄政策（2027-01-02 使用者決定）**：`wenda2_ebook/` 裡存在的每一段都要收錄。`qa2_data/` 全部 9,277 段 `publish.in_book = true`，191 個 `suggest_exclude` 已全部清除，`in_book = false` 的 4 段已改為 true。個資與電話已由使用者確認沒有問題，32 個 `privacy` 標記已清除。
- **尾端修剪（2027-01-02 已套用）**：350 段全部套用（230 A1、34 A2、34 S、52 R），9 段依使用者試聽自訂結尾；`audio_map/`（128 筆）與 `audio_map2/`（163 筆）同步更新 `end`/`end_label`，`wenda2_ebook/` 與 `qa2/` 已重建。手動再微調舊 map 的流程見 §4.1。
- **內容品質／分段修正（2027-01-02）**：`question-37b35cba5903-1` 補回完整第 2 問與回答；`question-5dafa1f264b1` 書稿移除提問句；2024-08-12-main #8 結尾 792.32→791.5（與 #9 不再重疊）；`question-29d8e9c45c94` 驗證結尾 2002.092 未含下一題引言。B 的 14 段同步差異已全部由 `sync_from_maps.py` 支援（9,198 段、0 跳過）。使用者後續決定已套用：A1 `question-fdd9990c5009` 書稿移除音頻缺失提示（口語稿保留）；五組 `question-d66f8ef6710f`、`question-afdc5decfa2c`、`question-8e039fad65cb`、`question-6b4d4b0d19da`、`question-f9d222ae15c3` 在 `wenda2_ebook/`、`qa2/` 與 `audio_map2/` 都拆成兩個獨立問答（第二張卡 qid 對齊 qa2 第二段）；`question-adece2c8513c` 與 `question-a0951a205496` 合併為單一問答（保留 `question-adece2c8513c`／`answer-882e51fd2ff4`，`legacy_redirects.json` 指向合併後段落，`audio_map/2026-01.json` 為單張合併卡）。拆分後第二段的目錄與標籤已依 `wenda2_ebook/` 章節校正：`question-8cff82ff186d-2` → `l-04-07-04-11`／`t-yili-09-08`、`question-01d8bc9d7a2f` → `l-12-01-04`／`t-xiuxin-01-05`、`question-2d1611c48721` → `l-02-02-05`／`t-yili-03-04`、`question-32424d9a0a63` → `l-08-02-03`／`t-xiuxin-02-02`；兩段標籤依各自內容拆分。合併後 `question-adece2c8513c` 沿用 key 路徑（`l-12-01-09`／`t-xiuxin-08-09`），`classified/batch_031.jsonl` 的 `question-a0951a205496` 列僅保留作覆蓋率檢查。暫時複查頁 `qa2_fix_review/` 與其 robots 暫行規則已移除。
- 全庫 9,277 段：已校對 821（含 `question-219ea3dcb722`，見 §1.2）、AI 稿 8,453、無書稿 3；沒有被擋下的 AI 稿，沒有未歸類的段落。
- PWA：`manifest.webmanifest` 的 `start_url` 為 `/qa2/index_trad.html`；`/qa2/` 引用 manifest、註冊根目錄 `/sw.js`，頁面與 `data/` 走 network-first，離線快取已測。
- 匯出：`build/export/` 已於 2027-01-02 用目前資料重匯（Word、EPUB、PDF、HTML；日期 2027-01-02），`roundtrip.py` 一致；EPUB 尚未經外部 epubcheck（本機沒有可用的 Java）。
- 驗證現況（2027-01-02）：`accept.py` 全部通過；`tool/qa2/tests` 142 項通過；`tool/check_all.py --pytest` 全部 12 項通過；`browser_check.mjs` 209 項通過；`publish.py` 預覽與 `--push` 無變更情境通過。
- 線上確認：`https://taiguanglin.info/qa2/index.html`、`manifest.webmanifest` 與 `/audio/` 音檔皆回應 200。

### 0.1 不可做的事

1. **標「等同意」的步驟，使用者沒有明確同意就不可執行。** 不可自行推定，也不可由另一個模型代替同意。
2. 推送前先確認使用者是否已授權；提交時逐檔 `git add 路徑`，不可用 `git add -A` 或 `git add :/`，因為同一 repo 可能有其他工作。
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
| 3 結尾修剪 | **已完成（2027-01-02）**：350 段全部套用（9 段使用者自訂結尾），舊 `audio_map/`、`audio_map2/` 同步更新 |
| 4 讀者網站 | 完成，已上線：<https://taiguanglin.info/qa2/> |
| 5 管理員網站 | 完成，已上線：<https://taiguanglin.info/qa2_admin/>（noindex＋robots Disallow；仍在模擬的 GitHub 上測） |
| 6 全量改稿、歸類 | 完成，308 批全部寫入，不要重做 |
| 7 匯出 | 完成並於 2027-01-02 重匯；EPUB 未經外部 epubcheck |
| 8 切換、刪除舊系統 | **暫不執行**：使用者 2027-01-02 決定新舊暫時共存 |

### 1.1 已定案規則（現行行為）

- 首頁放師父的序言，預設收合；段落預設照日期由舊到新，可切記住的日期倒序；同一天維持原順序。
- 每段預設顯示書稿，右上只剩「書稿 ⇄／口語稿 ⇄」，滑鼠移上去不改變文字、外觀或邊框，直接按一下才切換；沒有總開關；觸控裝置一直有框線。`aria-label` 說明按下會換成哪一種。
- 段落不顯示出處與音檔連結；日期時間在播放鈕右側 `.when`；書籤與分享在標籤列最右側 `.acts`。搜尋結果與開場／收場仍保留出處與音檔。
- 讀者畫面不顯示「AI 整理、可能有誤」之類文字，AI 稿也只標「書稿」。Word 匯出保留「【未校對 N】」編號。
- 書籤頁仍「最近加入的在前」；首頁與導覽連到新版，舊版入口保留並列。
- 自架字型子集缺部分簡體字，簡體標題用系統字型，只有繁體標題用 `Noto Serif TC`。
- 沒有書稿的 3 段（`question-cbc920325e2c`、`question-9a86ae94cc29`、`question-8cff82ff186d-2`）仍收入書稿，讀者看到口語稿與「書稿整理中」，Word 匯出也收錄。

### 1.2 特殊段落處理

- `question-219ea3dcb722`：原 AI 稿因把誤放在回答欄的追問移回提問欄、並改寫編號，觸發「回答過短／提問長度／少了數字」檢查；逐段比對後內容完整、語氣與否定詞一致，已依使用者授權標為已校對（`reviewed_at` 保留時間），`checks` 的歷史提示保留。

### 1.3 抽查與已知備註

- 抽查 100 段，沒發現漏掉意思或添加內容。
- 掃描 AI 稿，寫法不一致但不影響意思：中文與阿拉伯數字混用、結尾留有收場語或「好吧」、開頭「这位…」、提問空白（原文即遺失）等；多半是原話，不可機械刪除。
- 仍保留的審閱標記：`unclear` 321、`low_confidence` 737（供管理員佇列參考，不影響收錄）；`privacy` 已依使用者確認全部清除。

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
- 改過書稿、序言或順序，要重匯：`$PY tool/qa2/export/export.py --date YYYY-MM-DD`，再跑 `$PY tool/qa2/export/roundtrip.py`，結尾應為「✓ 一致」。
- 發布：`python3 tool/qa2/publish.py` 預覽；`python3 tool/qa2/publish.py --push` 重建、檢查、提交並推送。發布範圍是 `qa2/`、`qa2_admin/`、`sitemap.xml`；執行前 `qa2_data/` 與這三者必須乾淨。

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

先前估計全量辨識約需電腦 5 小時，複聽約 12 小時。兩者都可中斷，重下同一個指令會續跑。

判讀 `listen` 的結果（存於 `audio_tail/build/listen.json`）：

| 結果 | 意義 | 處理 |
|---|---|---|
| 通過 | 答案完整 | — |
| 結尾多出其他文字 | 仍留有下一題的話，沒有切掉答案 | 可接受 |
| 兩者都對不上，需看文字 | 文字與錄音不同 | 列出 ID 回報 |
| **修剪後少了答案結尾** | 可能切到答案 | **有一段就不可套用**，列出 ID 回報 |

不要自行調整 `tail_trim.py` 的門檻。規則一改，就要重新抽樣試聽。使用者無法自己試聽，只能靠工具判斷。

目前進度（2027-01-02）：`candidates.json` 350 段（r1 238、r2 112）已全部完成 `listen`（`listen.json` 350 段）：
- 通過 303、結尾多出其他文字 38、兩者都對不上需看文字 9；**修剪後少了答案結尾 0**。
- 需看文字的 9 段（2027-01-02 使用者已逐段試聽並給自訂結尾）：`question-08ec65960231`、`question-26e4d15e37cf`、`question-29d8e9c45c94`、`question-3055bc905f76`、`question-52a5f7e67f67`、`question-aaaf977f1c1e`、`question-accab3a2fd73`、`question-c1bd96a19cde`、`question-ef65e756279e`。暫時試聽頁與 robots 暫行規則已移除。
- `question-26e4d15e37cf` 在 qa2 是兩段式；舊 `audio_map2` 也已對齊：26e4 以 `parts` 收錄兩段（1106.95–1142.01、1208.4–1231.364），21d6 縮短為 1142.01–1208.4；wenda2 對應播放鈕同步更新。

### 3.2 套用（已完成 2027-01-02）

```bash
$PY tool/qa2/audio_tail/apply.py check --partial
$PY tool/qa2/schema/check_data.py
```

- 2027-01-02 已套用全部 350 個候選：230 A1、34 A2、34 S、52 R；9 個自訂結尾以使用者提供值覆蓋並設 `tail.checked_at`（`suggested_end=None`）。`check --partial` 仍列出 2 段提前超過 8 秒，都是使用者已確認的自訂值（`question-accab3a2fd73` 8.6 秒、`question-3055bc905f76` 8.2 秒）。不用 `--partial` 會因其他尚未修剪分級的段落而失敗。
- 同步更新舊 `audio_map/`（128 筆）與 `audio_map2/`（163 筆）的 `end`/`end_label`；其餘 59 筆原結束時間不變。
- 還原方式：`$PY tool/qa2/audio_tail/apply.py revert`（只還原尚未 checked 的段；自訂段需手動）。

## 4. 上線與發布（2027-01-01 上線；2027-01-02 確認新舊共存）

已上線：

1. 讀者網站：`$PY tool/qa2/site/build.py --out qa2`（或 `publish.py --push`）→ 根目錄 `qa2/`，網址 <https://taiguanglin.info/qa2/>（繁體入口 `index_trad.html`）。
2. 管理員網站：`$PY tool/qa2/admin/build.py --out qa2_admin`（或 `publish.py --push`）→ 根目錄 `qa2_admin/`，網址 <https://taiguanglin.info/qa2_admin/>（noindex＋robots Disallow，沒有權杖不能寫入，但任何人都能打開）。
3. `tool/site_chrome/sitemap.py` 已收錄 `qa2/` 的可索引頁面（`view`、`search`、`s` 是 noindex，自動跳過）；`check_site.py` 已把 `qa2_admin` 納入三守門。
4. `robots.txt` 已有 `/qa2_admin/`、`/tool/qa2/admin/` 的 Disallow。
5. 本站首頁與導覽已連到新版（`qa2/`）；舊版入口仍保留並列。音檔路徑 `../audio/` 與舊電子書相同，線上 `/audio/` 已確認可取得。
6. PWA 入口為 `/qa2/index_trad.html`，`/qa2/` 註冊根目錄 `/sw.js`；`sw.js` 快取 `/wenda2_ebook/`、`/ebook/`、`/qa2/` 頁面與 `/qa2/data/`。

舊網站（`wenda2_ebook/`、`audio_map*/`）在新舊共存期間照常運作；除依使用者指示同步音訊時間外，不執行階段 8 切換與刪除。

### 4.1 手動微調 `audio_map/` 或 `audio_map2/` 後重建兩套網站

```bash
PY=tool/word_audio_map2/.venv/bin/python
$PY tool/qa2/audio_tail/sync_from_maps.py            # 預覽要同步的段
$PY tool/qa2/audio_tail/sync_from_maps.py --apply    # 將 audio_map/、audio_map2/ 的 start/end 同步回 qa2_data/
$PY tool/word2ebook/gen_all.py                       # 依 audio_map/、audio_map2/ 重建 wenda2_ebook/
# 先提交 audio_map/、audio_map2/、qa2_data/ 的修改（publish.py 要求這些工作樹乾淨）
python3 tool/qa2/publish.py --push                   # 重建 qa2/、qa2_admin/、sitemap.xml 並提交推送
```

`sync_from_maps.py` 只改 `qa2_data/` 的段落音訊時間，不動書稿／校對／目錄／標籤；支援舊 map 的 `parts`、跨多檔時間軸與 `legacy_redirects.merged` 的兩段合併。拆成兩段的問答在舊 map 也各自一張卡、qid 直接對到 qa2 段落，逐張同步起訖（不再需要特例只同步外圈）。目前 9,198 段音訊全部可對照、0 段跳過。不要為此重跑 `import_all.py`（會覆寫整個 `qa2_data/`）。

## 5. 需要使用者決定或提供

| 項目 | 說明 |
|---|---|
| EPUB 外部驗證與版面驗收 | `build/export/` 已重匯且 `roundtrip.py` 一致；外部 epubcheck 需要 Java，Word／PDF 版面仍需使用者人眼確認 |
| 真 GitHub 存檔測試 | 需要私人測試 repo，以及只授權該 repo「Contents 讀寫」的權杖；權杖直接填在管理員頁面，不可貼進對話或檔案 |
| 實體裝置與瀏覽器實測 | 實體手機、Safari、Firefox、螢幕報讀器、微信內建瀏覽器尚未測試 |

（`bNNN` #N 是 `draft/build/batches/` 的批次與序號，只在本機。）

## 6. 其他待辦

- **校對：** 尚有 AI 稿 8,454 段、無書稿 3 段待人工校對（已收入書稿與讀者網站）。`unclear` 321、`low_confidence` 737 仍可在管理員佇列查看；`privacy` 已清零。
- **截圖：** 已於 2027-01-02 重拍並看過主要截圖（`mobile-dark-2-index-open.png`、`mobile-light-5-section-toc.png`、`desktop-light-4-section.png`），版面正常。重拍：`SHOTS=tool/qa2/build/shots node tool/qa2/site/browser_check.mjs tool/qa2/build/site`。
- **匯出：** 已於 2027-01-02 重匯全部格式至 `build/export/`（日期 2027-01-02）；對外提供下載前仍需用 epubcheck 驗一次。
- **已知小問題：** 手機播放跨檔錄音時檔名被擠得很窄；原 12 章有兩個節點既有段落又可展開，部分報讀器可能讀不出連結。
- **內容品質備註（不影響收錄）：**
  - `question-fdd9990c5009`：來源註明以下音頻缺失（音檔只到「這就是冤親債主走了」；之後五點無錄音）。依使用者決定，書稿移除音頻缺失提示、口語稿保留。
  - 其餘 2027-01-02 前列入的 A2／A3／A4／A5 已處理或驗證，見 §0。

## 7. 日後有新的答疑要改稿

檔案格式見 `draft/batch.py` 開頭，分工見 `draft/WORKER.md`。

1. **改稿：** 讀 `RULES.md` 全文與 `bNNN.src.md`，寫 `bNNN.txt`。每段都要寫，不可用「同上」或省略號代替。
2. **歸類：** 寫 `bNNN.labels.txt`，只能用既有節點與標籤；沒把握時最後一欄寫「低」。
3. **自動檢查：** `$PY tool/qa2/draft/batch.py check bNNN`。「✗」要改好；「提示」要逐條對照原文。
4. **獨立複查：** 由沒有參與改稿的一輪回答 `RULES.md` §8 的三個問題，寫 `bNNN.review.txt`。不可由改稿的同一輪自己寫「通過」。
5. 有問題的段落重寫並再複查一次；仍有問題就保留說明，讀者會看到口語稿。
6. **寫入：** `$PY tool/qa2/draft/batch.py apply bNNN --model 實際使用的模型名稱`，再跑 `check_data.py`。`apply` 可以重跑，不會覆寫已校對或使用者改過的內容。

換模型後先只做 3 批給使用者看。一批重寫後仍有超過 10% 未通過，或發現編造師父沒說的話，就停止並回報。
