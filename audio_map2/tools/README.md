# audio_map2/tools/ — 校對輔助腳本

`audio_map2/` 的月份 JSON（SoT）與 `wenda2_ebook/` 交叉校對用的長尾手動工具。
所有腳本都用鎖版 venv 執行（在 repo root）：

```bash
tool/word_audio_map2/.venv/bin/python audio_map2/tools/<script>.py --help
```

腳本多為一次性診斷／修補工具，預設 dry-run 或唯讀；只有明確 `--apply`／寫檔參數才會改資料。
正式流程與判定規則見 [`../SKILL.md`](../SKILL.md)、[`../AGENTS.md`](../AGENTS.md)。

## 稽核與比對

| 腳本 | 用途 |
|------|------|
| `length_audit.py` | 全量逐段比對 audio_map2 段 ↔ wenda2_ebook block 的保留字元數。 |
| `item_align.py` | 決定性逐段稽核：把每段視為「問題＋回答」字串與 block 逐項對齊。 |
| `full_triage.py` | 全庫逐案 triage：列出所有長度不符案例並分類。 |
| `content_check.py` | 內容定位檢查（§5.5）：以整場字級轉錄估每段答案內文位置。 |
| `listen_check.py` | 播放端視角收案：從 `start` 播放，答案開頭須在窗口內被唸到。 |
| `first_char_audit.py` | 第一字錨定稽核：段落首詞是否等於 `start` 處實際唸出的字。 |
| `audit.py` | Content-coverage audit：找 answer_text 不在時間窗內的段。 |
| `dup_scan.py` | 掃描首詞在視窗內被唸多次的邊界（漏抓第一次出現）。 |
| `cross_check.py` | 交叉比對短窗錨點與整場轉錄的「首內文時刻」。 |
| `verify_ledger.py` | 複驗 `RESEG_LEDGER_2026-10-17.md` 的 34 段／14 session 與實際 JSON。 |
| `verify_blocks.py` | 檢查 RESEG_LEDGER 的 34 段與 wenda2_ebook block 對應。 |
| `xscan.py` | 掃 session SRT 的「下一个问题／下一问」轉場標記。 |
| `seqloc.py` | 依音訊序定位每段答案開頭，提出真正 start。 |
| `session_overview.py` | 列出單場 session 的段列表與 SRT 骨架（主題對齊輔助）。 |
| `readspan.py` | 讀取 session 指定時間範圍的原始 SRT 文字。 |
| `inspect_span.py` | 單一边界的深度檢視：字級時間軸＋SRT cue＋Word 文字。 |

## FunASR 字級時間軸

| 腳本 | 用途 |
|------|------|
| `funasr_dump.py` | 逐段判讀 dump：印出 FunASR 字級時間軸與 SRT cue 窗口。 |
| `funasr_char_onset.py` | 對指定音檔窗口印出每個非標點字的毫秒起訖與關鍵詞 onset。 |
| `funasr_ctx.py` | FunASR 字流＋SRT cue 雙欄窗口檢視（讀 cache，不載模型）。 |
| `funasr_session_transcribe.py` | 整場 FunASR 字級轉寫，輸出 char-level timestamp JSON cache。 |
| `full_transcribe.py` | 整場 FunASR 字級轉寫（多段分檔自動接軌）。 |
| `funasr_verify.py` | 逐段驗證首詞實際開口時間與 `start` 的差。 |
| `funasr_onset_scan.py` | 全場字級掃描每段首詞 onset 與建議修正。 |
| `funasr_anchor_verify.py` | 批次以 opus＋mp3 雙解碼器複驗邊界錨點。 |
| `onset_at.py` | 在任意時刻量一次 opus＋mp3 雙解碼器字級 onset。 |
| `batch_anchor.py` | 批次量測整個月份的字級錨點（opus＋mp3 雙解碼器）。 |
| `batch_analyze.py` | 分析 `batch_anchor.py` 快取，判定 `start` 對首詞 onset 的偏差。 |
| `golden_calib.py` | 依人工 golden 學得規則，做毫秒級起點校準（learn／propose／apply）。 |

## 時間漂移與重新定位

| 腳本 | 用途 |
|------|------|
| `drift_curve.py` | 以 SRT cue 為參考點，量整場轉錄時刻與 SRT 時刻的漂移曲線。 |
| `driftmap.py` | 套用 `drift_curve.py` 的 `*_drift.json` 校正整場轉錄時間軸。 |
| `reanchor.py` | 用整場轉錄重新定位答案內文，修整段錯位或窗口太短。 |
| `rebuild_anchors.py` | 用整場轉錄內容探針逐段重建 `start`。 |
| `refine_onsets.py` | 逐一把每段 `start` 收斂到答案首字的字級 onset。 |
| `propose_fixes.py` | 依字級快取產生候選修正 `fixes.json` 供人工過目。 |
| `review_fixes.py` | 逐場過目 `fixes.json`（字級時間軸＋SRT cue＋Word 首詞）。 |
| `review_batch.py` | 把一批邊界壓成一屏：答案開頭、舊 `start` 與候選錨點。 |
| `apply_alignment.py` | 將候選錨點套回月份 JSON，並由 `start` 鏈反推所有 `end`。 |

## 修補與套用

| 腳本 | 用途 |
|------|------|
| `fix_length_cases.py` | `full_triage.py` 案例的修補器（dry-run 預設，`--apply` 才寫檔）。 |
| `fix_adj_pairs.py` | 依 `analyze_adj_pairs.py` 的 MOVE 判定搬移孤兒文字到目的段。 |
| `analyze_adj_pairs.py` | 分析鄰段搬移對，驗證候選 MOVE。 |
| `fix_unlinked_blocks.py` | 未連結 block 的拆分／連結套用器（length-fix 第二批 v2）。 |
| `batch_cases.py` | 批次處理 worklist 的 1:1 STRUCT 案例。 |
| `swap_order.py` | 依音訊序重排 `segments[]`（僅允許改順序）。 |
| `post_align.py` | 對齊後收尾：修 notes、標註驗證時間、重算 stats、結構校驗。 |
| `finalize.py` | 完成手動修補的月份 JSON：合併 note→notes、清除 pending。 |
| `fix_2024_11_seg29_prison_q.py` | 2024-11-11-main#29 個案：把「監獄」題幹搬回 `q_text`。 |

## 資料與紀錄

- `2024-02_overrides.json` … `2025-02_overrides.json`：各月份人工覆寫設定。
- `RESEG_LEDGER_2026-10-17.md`、`LENGTH_LEDGER_2026-10-18.md`：重分段與長度修補的逐案紀錄，供 `verify_ledger.py`／`verify_blocks.py` 與人工追查。
- `reseg_worklist.json`：待處理重分段案例清單（`batch_cases.py` 輸入）。
- `../HISTORY-2026-10-recal.md`：本輪校準的歷史調查報告。
