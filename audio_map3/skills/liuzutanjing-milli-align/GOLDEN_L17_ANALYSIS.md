# 《六祖壇經》L17 前70段人工 golden 差異分析（2026-12-11）

## 1. 權威來源與範圍

- 人工版：`audio_map3/liuzutanjing.json`，提交 `37a8f7c`（2026-12-11 15:30:42 +0800）。
- UI 第1–70段＝JSON index 0–69，全部 `confirmed:true`；`reviewed=false`。這70段的 `start/end/conf/confirmed/zero` 全是不可侵犯的人工值。
- 機器基準：`liuzutanjing_L17_adjudication_r5.json`。只比較相同 `pid + text`；人工存回的 `method=ngram` 不代表重新使用 ngram 對齊。
- 字級證據：2026-12-11 重建 `/tmp/funasr_cache/liuzutanjing/17.json`（10,095字）。strict/soft 實體停頓分別為 `-28dB/0.20s`、`-22dB/0.20s`。
- `delta = 人工 start − r5 start`；負值是人工前移。`lead = own_first − start`；這裡的 own_first 來自 r5 note，只用于分析常態案例，大偏移段必須重判 own_first，不能把舊 note 當人工事實。

## 2. diff 量化

| 項目 | 數量／結果 |
|---|---:|
| 人工 confirmed 邊界 | 70 |
| start 有改動 | 53 |
| 人工前移／後移／不變 | 46／7／17 |
| 前移 0.3–1.5s（含端點） | 26 |
| 前移 >1.5s | 7 |
| 後移 ≥0.3s | 6（其中2段 >1.5s） |
| 其他小幅非零修正 | 14 |

### 2.1 contact 是主要系統性缺陷

r5 note 含 `contact=` 的22段：

- 21段被人工改動；19段前移、2段後移。
- 非零 delta 中位數 **−1.057s**，MAE **1.146s**。
- 人工 lead 中位數 **1.053s**，IQR **0.783–1.368s**；16/22 在0.1–1.5s。
- r5 很多 contact 直接取前段末字 END，導致 `lead≈0`；這不是 ASR 精度限制，而是邊界規則本身製造晚切。

代表（JSON index）：[49] −1.248s、[51] −1.650s、[53] −1.310s、[57] −1.695s、[60] −1.601s、[65] −0.972s、[69] −1.246s。人工起點可落在短語尾／過場之前，為下一段保留可聽預留；前段末字 END 不是不可穿越的牆。

### 2.2 停頓型不能全場固定減秒

r5 其餘有停頓證據的32段中，27段被改，非零 delta 中位數 **−0.200s**；人工 lead 中位數約 **0.462s**。不少人工值比 r5 再早0.2s，但也有不變與後移。

→ `.458/.554/.804/.804` 只能當已選定實體停頓後的候選。新流程必須同時檢查完整段頭、lead 與試聽，不得把所有停頓一律減0.2s，也不得用一組新係數取代內容判讀。

### 2.3 大偏移是 own_first／所有權錯誤，不是預留量問題

- **[27]** 221.709 → **209.034**（−12.675s）：r5 漏掉更早的完整段頭。不能用「提前1秒」修，必須向前找完整6–12字語義開頭。
- **[14]/[15]** 分別 −2.263s／−3.968s：SUTRA 首次宣讀、COMM 白話與轉場必須重新分列，不能只吸附附近停頓。
- **[21]** +1.986s、**[48]** +2.619s：r5 把較早過場／前段材料當本段；人工反而後移。證明「越早越好」同樣錯誤。
- **[61]** +1.226s：舊 own_first 收了不屬本段的評述引子。

因此 negative lead 或 lead 異常大也要示警：它常表示 own_first 選錯，而非只要把 start 後移／前移。

## 3. L17 起強制規則

1. **own_first 與播放 start 分開記錄**：own_first 是本段語義首字；start 是含段前預留的播放邊界。每筆 table 必須有結構化 `own_first`、`boundary_mode`、`lead`、`pre_roll_exception`（無例外則 null）。
2. **禁止無停頓即貼前段 END**：contact 的常態候選是 own_first 前約 **1.0s**，常見範圍0.3–1.8s；須檢查前段短尾、完整詞句與鄰段。前段 END 只作證據，不是定案。
3. **短語尾可以成為播放預留**：1–3字短收尾／語氣詞可被下一段的 lead 攜帶，不算吞段；若包含完整句子、長篇前段材料或切掉本段首詞，必須重裁。
4. **停頓型仍先選內容轉場**：實體停頓左側須是前段尾、右側是本段完整段頭；公式只產生候選，最後必看 lead。禁止全場固定減0.2/0.8/1.0s。
5. **雙向搜查**：至少重查舊 start 前10秒與前段尾；後半場逐段列「較早完整段頭／現選段頭／取捨」。較早材料不屬本段時要後移。
6. **機械防線**：`scripts/pre_roll_audit.py` 對 contact `lead<0.3s`、任何明確晚切、缺結構化欄位與未解釋異常直接 FAIL；例外必須 `pre_roll_exception`＋`review_required:true`＋降 conf，並進入耳核與高風險覆核。不得用大量例外繞過（contact 短 lead 例外超過1筆且超過10%即 FAIL）。
7. **人工邊界不可改**：UI 第70段（index69）的 end 是人工值。若 index70 需要前移，保留 index69.end，使用明示 `preserve_confirmed_boundary:true` 的交疊例外並列耳核；不得偷偷改寫 index69，也不得為了鏈轉綠放棄正確的 index70 start。

## 4. 驗收新增項目

- L17 index0–69 canonical JSON byte-identical；其他講次也不變。
- 逐段 `lead` 分布按 contact／pause 分開報告；contact 不得再出現整批 `lead≈0`。
- 所有短 lead、負 lead、lead>1.8s、>2s 改動、SUTRA→COMM、ASR 洞與 confirmed-boundary 交疊都進高風險覆核。
- sandbox 先跑 `pre_roll_audit.py`，再做三次冪等、結構保護、metric/batch/milli/span/pin；工具未覆蓋仍算未判定。
- agent 不代勾 `confirmed`／`reviewed`；人工版 `37a8f7c` 是唯一 L17 前70段 golden。
