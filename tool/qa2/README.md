# qa2：問答錄2 新系統

**目前狀態、決策與未辦事項的唯一入口是 [`HANDOFF.md`](HANDOFF.md)。** 本檔只列目錄地圖與常用指令；
設計原案與驗收條件見 `docs/wenda2-redesign/`（歷史基準，狀態以 `HANDOFF.md` 為準）。

目前新舊系統**暫時共存**（使用者 2027-01-02 決定）：新版讀者網站已發布到根目錄 `qa2/`
（<https://taiguanglin.info/qa2/>），校對網站已發布到 `qa2_admin/`（<https://taiguanglin.info/qa2_admin/>）；
舊版 `wenda2_ebook/` 仍由 `tool/word2ebook/` 產生並保留入口，暫不執行切換與刪除。
`qa2_data/` 全部 9,277 段都已收入新書稿，包含 `wenda2_ebook/` 的每一段。

- `site/`：讀者網站與搜尋，見 `site/README.md`。
- `admin/`：校對網站，見 `admin/README.md`。
- `export/`：匯出 Word（收入書稿的全部段落，未校對者有標示與清單）、EPUB 與 PDF（只收已校對），
  輸出到 `build/export/`，見 `export/README.md`。

| 路徑 | 用途 |
|---|---|
| `schema/*.schema.json` | `qa2_data/` 的格式定義 |
| `schema/canonical.py`、`schema/canonical.mjs` | 固定序列化（兩種語言輸出必須逐位元相同） |
| `schema/check_data.py` | 資料檢查，發布前必跑 |
| `publish.py` | 發布入口：驗證、重建讀者／管理員網站與 sitemap、檢查後逐檔提交並推送；預設只預覽 |
| `migrate/import_all.py` | 舊系統 → `qa2_data/`，並產生 `migrate/REPORT.md` |
| `migrate/verify.py` | 匯入驗收，直接比對原始來源 |
| `migrate/sources.py` | 讀取舊系統各種來源 |
| `migrate/probe_audio.py` | 量測音檔長度 → `migrate/reference/audio_durations.json` |
| `migrate/reference/time_fixes.json` | 舊映射無法表達的起訖（例如一段答案分成兩處） |
| `migrate/reference/excel_new_toc.json` | Excel 的新目錄歸類，只供階段 2 參考 |
| `audio_tail/tail_trim.py` | 結尾修剪：辨識（`decode`）、分級（`classify`）、機器試聽（`listen`） |
| `audio_tail/apply.py` | 把修剪結果寫入 `qa2_data/`、還原、驗收 |
| `audio_tail/sync_from_maps.py` | 把 `audio_map/`、`audio_map2/` 手動微調的起訖同步回 `qa2_data/`（只改時間；支援 parts／多檔時間軸／`legacy_redirects.merged`） |
| `draft/RULES.md` | 改稿準則（附版本號） |
| `draft/check_draft.py` | 書稿自動檢查 |
| `draft/pick_pilot.py`、`draft/pack.py` | 選試稿段落；把手寫格式的書稿轉成 JSONL |
| `draft/toc_proposal.txt`、`draft/proposal.py` | 新目錄提案；檢查有無遺漏並估算段數 |
| `draft/tags_proposal.txt`、`draft/pilot_labels.txt` | 標籤表提案；50 段的目錄與標籤示範 |
| `draft/batch.py` | 階段 6：切批、檢查、把書稿與歸類寫入 `qa2_data/` |
| `draft/review_page.py` | 產生審閱頁 `draft/build/review.html`（含提問原文，不進版控） |
| `input/` | 使用者提供的 Word／Excel，不進版控 |

## 文件分工

- `HANDOFF.md`：目前狀態、使用者決策、未辦事項與接手步驟（唯一現況入口）。
- `README.md`：本目錄地圖與常用指令。
- `site/README.md`、`admin/README.md`、`export/README.md`：各子系統的操作與規則。
- `draft/RULES.md`、`draft/WORKER.md`：日後新答疑的改稿準則與分工。
- `migrate/REPORT.md`：階段 1 匯入報告（歷史紀錄；人工改稿後不重跑匯入）。
- `../../docs/wenda2-redesign/`：設計與驗收規格（歷史基準；狀態以 `HANDOFF.md` 為準）。

## 指令

```bash
PY=tool/word_audio_map2/.venv/bin/python
$PY tool/qa2/migrate/import_all.py    # 整批覆寫 qa2_data/（有 .frozen 時禁止）
$PY tool/qa2/migrate/verify.py        # 階段 1 驗收；人工改稿後部分差異為預期
$PY tool/qa2/schema/check_data.py
$PY -m pytest tool/qa2/tests

# 發布（預設只預覽；--push 才重建、提交並推送）
python3 tool/qa2/publish.py
python3 tool/qa2/publish.py --push

# 階段 2 審閱頁
$PY tool/qa2/draft/proposal.py --md tool/qa2/draft/build/toc_proposal.md
$PY tool/qa2/draft/review_page.py

# 階段 3 結尾修剪（decode 可中斷續跑，可分成多個程序）
SV=tool/sense_voice/.venv/bin/python
for k in 0 1 2 3; do $SV tool/qa2/audio_tail/tail_trim.py decode --shard $k/4 & done; wait
$SV tool/qa2/audio_tail/tail_trim.py classify
$SV tool/qa2/audio_tail/tail_trim.py listen     # 有一段「修剪後少了答案結尾」就不可套用
$PY tool/qa2/audio_tail/apply.py apply          # 等使用者同意才可執行；還原：revert
$PY tool/qa2/audio_tail/apply.py check --partial

# 手動微調 audio_map/ 或 audio_map2/ 後：同步到 qa2_data 再重建（詳見 HANDOFF §4.1）
$PY tool/qa2/audio_tail/sync_from_maps.py
$PY tool/qa2/audio_tail/sync_from_maps.py --apply
```

## 規則

- **開始人工編輯前，先建立 `qa2_data/.frozen`。** 匯入會刪掉整個 `qa2_data/` 重寫，
  有這個檔案時會拒絕執行。
- 段落 `id` 與 `n` 分配後不再改變。改文字不重算 `id`。
- `seq` 是該段在原場次的題號，只供對照：合併後會跳號，拆開的兩段同號。
  排列順序以檔案內的陣列順序為準。
- `audio.parts` 是**各檔案內**的秒數。
- 段落的結束時間不等於下一段的開始。套用結尾修剪時，以 `qa2_data/` 的 `parts`
  為基準，不要拿 `audio_map*/` 的值直接覆蓋：`time_fixes.json` 列出的段落和
  `import_all.py` 的 `SPLITS` 在兩邊並不相同。
- `book.byline` 只在範本的署名或日期寫法與段落資料不同時存在，匯出時優先採用。
- `REPORT.md` 會公開，只寫 ID，不寫提問內容或暱稱。
