# audio_map2 — 時間序 Word 音檔 Mapping 審核 UI 與進度

> Repo-wide rules: [`../AGENTS.md`](../AGENTS.md)。
> **毫秒級校準 skill（以 2024-03-29／03-30 人工 golden 歸納；工具 `tools/golden_calib.py`）**：[`SKILL.md`](SKILL.md)。
> 產生器／規則：[`../tool/word_audio_map2/README.md`](../tool/word_audio_map2/README.md)。

## 這是什麼

`index.html` 審核「**時間順序版 Word 彙總**」對音檔的 mapping 結果
（2024-02 … 2025-05，共 14 個月份 JSON 放在本資料夾）。

- **JSON 內所有文字（問題／回答／提問人／開收場）來自 Word 檔**；SRT 只用來取播放起訖與
  `srt_preview` 對照——不是校對稿。
- **已 review 的段**以 `chapter_question_ids`／`chapter_indexes`（電子書 stable qid 清單／章節編號
  1–12）對應到 `wenda2_ebook` 前 12 章；電子書播放鈕由此注入（舊 `data/audio_map_word/word-*.json`
  已移除）。對應由 `tool/word_audio_map2/link_chapters.py` 內容比對寫回（分段調整時需重跑），欄位
  只在段上新增、不改文字／時間／status。

### 「圖片題」block（沒有題目段的答案）

前 12 章有 **16 個 block 沒有 `<div class="question">`**：提問以截圖送出（`<img alt="提問人：日期 …">`）
或題目被換成 `（此問題丟失或未收集到）`／`问题缺失`／`(TAI師父自白)` 之類佔位。這種 block 沒有 qid，
`link_chapters.py`／`audit_html_blocks.py` 只走 question block，比對不到，過去一律沒有播放鈕。

- 對應寫在 **`chapter_answer_ids`**（該 block 自己的 `answer-…` id）＋ `chapter_indexes`，
  **不放進 `chapter_question_ids`**。
- 產生方式：`tool/word_audio_map2/link_image_blocks.py`（dry-run 預設、`--apply` 才寫檔），
  以**答案文字**比對（OpenCC t2s ＋ 著/着 摺疊），只動上述兩欄與 `notes`。
- 注入：`tool/word2ebook/core/audio_map_injector.py` 的 `inject_word_html_from_audio_map2()`
  有第二個 pass 專門處理這種 block（走 `by_answer`）；審核 UI 的「HTML 對應」在
  `chapter_question_ids` 為空時也會渲染 `答` anchor。
- 合併段（一段連講多個 block）也會掛上多個 `answer-…` id，並在 `notes` 記
  `html-portion: …播放鈕共用本段時間`——該 block 的時間是整段範圍，不是精準切點。

**完成／review 判定以「最後播放」為準**：UI 實際播放某段時寫入 `meta.lastPlayed`。只有
「有 `meta.lastPlayed`」且 `start != null` 的段，重建電子書後前 12 章才會出現播放鈕。
唯一例外：`zero: true`（無音訊）段即使無 `lastPlayed`／`lastEdited` 也一律視為已確認。
align 器產出的 `status`（`manual/reviewed/auto/missing`）**不再是注入閘門**。

## ID 衝突守門（2026-12-19）

`audio_map2/*.json` 的 `chapter_question_ids` / `chapter_answer_ids` 必須能唯一對到電子書的
HTML 區塊。載入器（`tool/word2ebook/core/audio_map_guard.py`，stage 1 注入與測試共用）現在
**fail closed**：未消歧義的重複 qid/aid 會直接中止重建，不再默默取第一段或後一段。

合法例外只有兩種：

- 同一 `two_part_group`（兩段式播放，兩段的 qid/aid 本來就相同）；
- 同一 qid 由**不同且非空**的 `chapter_answer_ids` 區分（同一題跨章拆分）。

同一題若在電子書是 base 與 base-2 兩張卡，第二段必須改掛實際發出的 `-2` qid，且
`chapter_answer_ids` 也要換成該卡自己的 answer id（2026-12-19 已修正 2024-02 的 4 組與
2024-04 的跨日重複掛接）。不要只改 qid 或只手改產物。

## 使用

本機需走 http server（fetch 相對路徑）：

```bash
python3 -m http.server -d ~/tai/taiguanglin.github.io 8000
# → http://localhost:8000/audio_map2/
```

- 左側選月份 → session；卡片 ▶ 播放該段（`../audio/*.opus`）；過濾器可只看
  ⚠低信心／插補／待人工／缺時間。
- **月份 JSON 只讀同源檔案**（與 `/audio_map/` 相同，`loadMonth()` 裡直接 `fetch`）：
  localhost／本機預覽讀工作樹，線上讀 Pages 部署副本，**不再**繞去
  `raw.githubusercontent.com`（2026-10 移除：那個讀法在部分網路下不穩，8 秒逾時＋退回同一個
  已部署檔案，實際只是多一個失敗點）。代價：commit 後要等 Pages 建置才看得到新資料；
  要立刻確認遠端版本用衝突對話框的「重新載入遠端」（走 contents API）。
  **topbar 常駐徽章 `#dataSourceBadge`** 標「來源 本站檔案 · 10/1 22:42」，滑過有完整 URL、
  **該 JSON 在 main 最後一次 commit 的時間**（含「8 小時前」相對時間）與判讀說明——
  **看見舊資料先看這顆**。`#saveStatus` 是會被播放／校時／存檔洗掉的暫時訊息，不能拿它當來源依據。
  - 時間來源是 `getLastCommit()`（commits API）。同源檔案**沒有** `Last-Modified`、contents API 也
    **沒有**日期欄，commits API 是唯一來源；`Promise.allSettled` 與既有的 `getFile` 並行，不拖慢載入。
  - 讀不到（離線／額度用完）顯示「時間未知」並把徽章轉成虛線灰（`data-unknown="true"`），**不猜**。
    存檔成功時 PUT 回應自帶新 commit 時間，徽章立刻更新——重新整理後時間對得上＝存檔確實落地。
- 快捷鍵：`P` 播放暫停、`↑↓` 段落導覽、`N` 定位下一個未確認段（`Shift`+`N` 下一個已確認；
  只捲動不播放、不寫 `lastPlayed`）。
- topbar「跳瀏工具列」⤒/⤓ 同款循環定位（右鍵／長按才定位並播放）；徽章顯示本月份剩餘未確認
  段數（開場不計入，與側邊欄 `mustCalibrateItems` 口徑一致）。
- **完成＝實際聽過**：播放該段才寫入 `meta.lastPlayed`、session 才變綠；只微調時間不算完成。
  要持久化（寫回 GitHub JSON）按底部「💾 儲存」或「存收聽進度」。
- **防遺失機制（不要改壞它）**：本機草稿是唯一能救回「按了儲存但沒存完就離開」的東西。
  - **草稿本體在 IndexedDB**（`assets/draft_store.js`；`/audio_map/`、`/audio_map3/` 各有一份**相同**
    的副本，共用同一個 database，key 帶 `audio_map2/…` 路徑所以三個 UI 不會互相覆蓋；
    Guard: check_repo_rules.py CH-3 逐 byte 比對三份副本）。
    localStorage 只留每個草稿一筆 metadata 索引（`audioMapEditor:draft:<path>`，約 120 bytes），
    所以 `listDraftPaths()`／`hasDraft()`／草稿徽章仍是同步的。
    ⚠️ **不要**改回把文字塞 localStorage：一個月份 JSON 就是 1–3.4 MB，而 localStorage 額度約 5 MB
    且**三個 UI 共用**；寫滿時 `setItem` 丟 `QuotaExceededError`，而存檔流程在第一個 `await` 之前
    會先 `flushDraft()`，於是整個上傳被中止（2026-10 實際發生過）。舊版留在 localStorage 的草稿會由
    `initDraftStore()`（`bootstrap()` 開頭 await）自動搬進 IndexedDB 並縮小索引，順便把額度還回去。
  - `scheduleDraft()` 是 800ms debounce，但有 **2500ms 硬上限**（`DRAFT_MAX_DELAY_MS`）——
    連續校稿不會把本機副本無限期往後推。
  - `flushDraft()` **回傳 promise、而且永不 reject**（草稿只是保險，寫不進去只 warn，不擋存檔）。
    按「儲存到 GitHub」時 `saveCurrentMap()` 會 `await flushDraft()` 再上傳——上傳途中重整仍找得回草稿。
    `beforeunload`／`pagehide`／`visibilitychange:hidden`（手機切 app、下拉重整）也各自觸發；
    ⚠️ IDB 沒有同步 API，這些離頁點只能「啟動」寫入，真正有充分時間落地的是
    `visibilitychange:hidden`（還有 debounce 已經寫過的那份）。
  - `pendingSave` 標記（`storage.js`）記錄「上傳開始但沒完成」；存檔成功才清除。下次開頁看到草稿時，
    對話框會明說上次上傳未完成、遠端仍是存檔前版本。該 key 與 prefs／PAT 走 `safeSetItem()`：
    localStorage 滿時只 warn 不拋（拋出去同樣會中止存檔）。
  - 存檔**失敗不會丟任何東西**：草稿與標記都留著，可直接重試。

### 卡片顏色

| 樣式 | 意義 |
|------|------|
| 紅框整卡 | confidence < 0.5，需特別仔細聽 |
| 徽章 高/中/⚠低信心 | ≥0.8 / 0.5–0.8 / <0.5 |
| notes: 待人工確認 | 找不到逐字對應、時間為比例夾入（用「待人工」過濾鍵集中審） |
| 雙檔合併時間軸 | 該日音檔分（上）（下）或文字檔未分段，UI 自動換檔播放 |
| 紅左框淡化卡 | 「無音訊」段（師父未念）：時間清空、不可點播、自動算確認 |

## 段落結構操作：合併／分拆／刪除

卡片右上角（手機在 ✎ 編輯模式）提供結構鈕，慣例對齊 `tool/word_audio_map2/apply_resplit.py`；
三種操作都會重產 `index`／`stable_key`（`session_id#N`）／`question_id`／預覽欄位，即存本機草稿、
可 ↶ 復原。**結構變更後該 session 的「↺ 回復原樣」停用**。

- **⬆ 併上段／⬇ 併下段**（開場／收場不可併）：問答逐字併接、提問人相同保留否則「、」並列；時間取
  包絡 `[min start, max end]`（不內移已確認邊界）；章節取聯集、信心度取 min。**兩段都聽過才保留
  `meta.lastPlayed`**。
- **✂ 分拆**：文字分界＝游標處（無游標退第一個空行）；時間分界優先＝播放位置，否則＝本段結束時間。
  前半 `[start,分界]`、新段 `[分界,原結束]`；章節對應留前半、新段不帶、`q_text` 留空、`notes` 記
  `ui-split from #N`，須聽過才寫 `lastPlayed`。**無音訊段不可分拆。**
- **🗑 刪除**：整段移除（帶章節對應會警告）；後面重新編號；**前後段時間邊界不連動**。

## 特別注意

- **2024-02…08**：主題式講解（未逐題念問題）且 ASR 差，「待人工」比例高，每段都要人工聽檔。
  **2024-11 之後**：逐題念名＋`师父说` 開收場，品質高、抽查即可。
- `2025-03-12`、`2024-12-09`：合併時間軸特例（見 tool README）。
- **無音訊 `"zero": true`**：師父沒念。勾選後 `start/end=null`、`start_label/end_label=''`、
  時間欄唯讀、▶ 變「☐ 無音訊（無音可播）」、點文字不可播；不需也不應寫 `meta.lastPlayed`，
  但此旗標仍直接視為已確認。調整前後段時可穿越本段，且不得把時間填回。`zero` 是既有
  JSON／注入器的相容旗標；注入器 `tool/word2ebook/core/audio_map_injector.py` 遇 `zero` 直接跳過。
  ⚠️ **與 audio_map3 的「零長度」不同**：答疑這裡是「無音訊」，必須清空時間；audio_map3 的講經
  才是「零長度」，保留 `start == end` 的零寬錨點，兩種行為不得互相套用。
- 重新產生 JSON：`tool/word_audio_map2/build_maps.py --all --apply`（會覆蓋月份 JSON；章節子題拆分
  已凍結，重跑**不會**再拆被併的子題）。

## 微調 `audio_map/` 或 `audio_map2/` 後的同步與重建

手動調整任一邊的 `start`／`end` 後，讓舊版 `wenda2_ebook/` 與新版 `qa2/` 都套用：

```bash
PY=tool/word_audio_map2/.venv/bin/python
$PY tool/qa2/audio_tail/sync_from_maps.py            # 預覽要同步的段（目前 9,199 段、0 跳過）
$PY tool/qa2/audio_tail/sync_from_maps.py --apply    # 把 audio_map/、audio_map2/ 的起訖同步回 qa2_data/
$PY tool/word2ebook/gen_all.py                       # 重建 wenda2_ebook/（讀 audio_map/、audio_map2/）
# 提交 audio_map/、audio_map2/ 與 qa2_data/ 的修改（publish.py 要求 qa2_data 乾淨）
python3 tool/qa2/publish.py --push                   # 重建 qa2/、qa2_admin/、sitemap.xml 並推送
```

- `sync_from_maps.py` 只改 `qa2_data/` 的音訊 start／end，不動書稿、校對、目錄、標籤；支援舊 map 的 `parts`、多檔時間軸、`legacy_redirects.merged` 的兩段合併，以及 qa2 依 wenda2 問題邊界拆成兩段的情況（只同步最外圈 start／end，中間切點維持 qa2）。目前 9,199 段音訊全部可對照、0 段跳過。
- 只改 `audio_map2/` 時，舊版重建同樣跑 `tool/word2ebook/gen_all.py`；`tool/qa2/publish.py --push` 會檢查 `qa2_data/`、`qa2/`、`qa2_admin/`、`sitemap.xml` 是否有未提交修改。

## 校對進度與歷史（耐久教訓索引）

全部 14 個月（2024-02…2025-05）的第一字錨定與毫秒級重校**已完成**；逐月明細、
錨點證據與驗收數字遷至 **`HISTORY-2026-10-recal.md`**（2026-12-26 起日誌屬於
「查歷史才需要」的上下文，不進常駐文件）。留下來的耐久教訓：

- **`refine_onsets` 已 fail closed（2026-12-26 程式化）**：白名單（2024-03/04/05）
  以外月份一律拒跑——2024-06…12 六個月實證有害，listen_check 例外數
  7→13／4→10／4→9／4→13／7→14／8→18。繞過＝`--allow-high-coverage`，
  跑完必須 listen_check＋first_char_audit 一起驗收。
  （守門：`tools/refine_onsets.py::refine_guard`，測試
  `tool/word_audio_map2/tests/test_refine_onsets_guard.py`）
- **收尾腳本印 0 必須先證明「本來就該是 0」**：`session_id` 形狀寫死 `-main`
  曾讓 2024-12 整月「靜默沒檢查」看起來像完美收尾（HISTORY §2024-12 教訓 1）。
  直接 grep 原始例外輸出比對筆數。
- **`listen_check` 與 `first_char_audit` 必須一起看**：前者全綠時後者仍可能
  LATE 2→6——合併錨點把 `start` 推後、播放前 6 秒仍聽得到答案開頭
  （HISTORY §2024-12 教訓 2）。
- **回歸保護值規則**：HEAD 沒報例外、現在報了、且新值比 HEAD 更晚 → 寫保護值
  回退。第六次生效：06 12 筆／07 7 筆／08 3 筆／09 5 筆／11 3 筆／12 13 筆，
  單筆最大 −69.9s（HISTORY §2024-06 §3）。
- **雙檔串接場（`media_parts` 長度 2）**：`closing.end` 應＝各段長度加總，
  不是單檔長（2024-12-09-wechat：2927.255＋2419.435=5346.69）
  （HISTORY §2024-12 教訓 3）。
- **驗證文字有沒有改要比「字元多重集」不是逐段串接**——重切一定改段落順序；
  拆段後 `tools/<month>_overrides.json` 必須重對映（鍵號 ≠ index，要用
  「鍵值 == 某段 start」比對）（HISTORY §2024-11-16 教訓 4／§「這批踩到的坑」）。
- **復原陷阱**：`git checkout -- audio_map2/<month>.json` 會把同檔其他 session
  的未提交修正一起砍掉；復原前先比對段數（HISTORY §「復原陷阱」，附腳本）。
- **「長度不符」≠ 結構錯**：BIG 差異先排除四種良性（暱稱時間戳表頭／用字差／
  收場語／跨 session 重複），再分 SILENT（純文字搬位）vs SPOKEN（要重量音檔）；
  SILENT 不是通行證，每一案都要看 SRT（HISTORY §「全庫逐段長度比對稽核」）。
- 逐月結果一句話：2024-02…2025-05 全部收斂（`listen_check` 例外 1.5–7.6%→
  全為 ASR 聽歪、真錯位 0；`first_char_audit` LATE ≤2）。
  2025-03-12、2024-12-09 為合併時間軸特例（見 `tool/word_audio_map2/README.md`）。
