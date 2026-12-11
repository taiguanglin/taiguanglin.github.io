---
name: liuzutanjing-milli-align
description: >-
  《六祖壇經》專用「段落↔音檔」毫秒級對齊 skill。依 L2–L11 全講與 L17 前70段人工
  confirmed golden 校准：先判內容轉場再選實體停頓，禁止疑難一律退 contact 或最近停頓吸附；
  own_first 對應本段語義開頭，播放 start 另留可驗證段前預留；contact 不得再貼前段 END；
  有實念短經文一律 READ，不因下段重引而 zero；常見晚切必查較早完整段頭但禁止固定減秒；
  連念兩首偈（書面 S1E1S2E2／音檔 S1S2E1E2）必須先在產生器併段再對齊（L15）。
---

# 六祖壇經專用毫秒級段落對齊

本 skill **優先於** `audio_map3/skills/milli-align/SKILL.md` 的通用寬鬆規則。通用工具仍可使用，但 own_first、zero、短收尾與人工 golden 的解釋以本檔為準。L2／L3 差異實證見 [`GOLDEN_ANALYSIS.md`](GOLDEN_ANALYSIS.md)；L4／L5 回歸見 [`GOLDEN_L4_L5_ANALYSIS.md`](GOLDEN_L4_L5_ANALYSIS.md)；L6／L7 zero／重引反例見 [`GOLDEN_L6_L7_ANALYSIS.md`](GOLDEN_L6_L7_ANALYSIS.md)；L10／L11 後半場晚切見 [`GOLDEN_L10_L11_ANALYSIS.md`](GOLDEN_L10_L11_ANALYSIS.md)；**L17 前70段人工 diff、contact 系統性晚切與 lead 防線**見 [`GOLDEN_L17_ANALYSIS.md`](GOLDEN_L17_ANALYSIS.md)。

## 1. 權威與不可侵犯事項

1. **先 pull／確認最新人工版**。L2–L11 現行 SoT 全段 confirmed，段級人工值全部不可改；L5 雖講層 `reviewed=false`，保護不變。歷史基準：L2 80/80、L3 89/89（`8872eda`）、L4 113/113（`9261ecd`）、L5 102/102（`c6eac18`）、L6 90/90、L7 97/97（2026-11-24 使用者確認滿意）。**L10 116/116（`b230680`）、L11 99/99（`2dbbbcd`）confirmed 且 reviewed=true**；兩講分析見 `GOLDEN_L10_L11_ANALYSIS.md`。**L17 UI 第1–70段＝index 0–69 在 `37a8f7c` 全部 confirmed，是 2026-12-11 最新人工 golden**；分析見 `GOLDEN_L17_ANALYSIS.md`。若之後有更新，以新版為準；舊表／舊建議值不得覆蓋現行人工值。
2. `reviewed` 或 `confirmed` 的講次／段落，其 `start/end/conf/confirmed/zero/reviewed` 全部不可改；agent 永不代勾。
3. 只動目標講次；其他講次套用前後 canonical JSON **byte-identical**。pid、段落文字、音檔、duration 不改。
4. 不以 `method=ngram` 推斷演算法：人工 UI 存回會改成 ngram。看字級證據、start/end 與人工旗標。
5. 先快照 SoT 再施工；不得對整個 `liuzutanjing.json` 下 `git checkout`。本地 WIP 用 stash／`/tmp` 保存，pull 後不得把舊草案覆蓋人工版。
6. **鏈是草案預設，不是改寫人工值的理由**：新草案以 READ `end[i]=start[next READ]`、末 READ end=duration、start 單調、無負長度為目標；但 L5 人工 [69].end 比下一 READ start 晚 2.339s，[70] 又是未標 `zero` 的零寬段。此類交疊／零寬只能憑音訊另記例外，絕不可為了讓鏈轉綠而改 golden 或吞段。
7. **sub-agent 並行上限＝1**：初裁 agent 未完成前不得啟動 reviewer，reviewer 未完成前不得啟動下一期；root 可自行跑工具與整合，但不得用多個並行 agent 趕進度。**若使用者明確禁止 sub-agent，全程不得啟用**；完整初裁落地後由 root 從原始證據另做高風險覆核，並統一記 `review_mode=root_only_recheck_not_independent_reviewer`，不得宣稱完成獨立 reviewer。

## 2. 輸入與工具

- SoT：`audio_map3/liuzutanjing.json`；電子書：`ebook/09.html`。
- 字級毫秒源：`/tmp/funasr_cache/liuzutanjing/<N>.json`。缺失時以 `tool/sense_voice/.venv/bin/python tool/jiangjing_para_map/funasr_dump.py --series liuzutanjing --lecture <N>` 重建。
- 通用證據器：`audio_map3/skills/milli-align/scripts/` 的 `boundary_walk.py`、`seq_align.py`、`milli_refine.py`、`milli_audit.py`、`batch_verify.py`、`clip_probe.py`。
- 專用保護稽核：`scripts/audit_alignment.py --baseline <施工前快照> --lectures <N或範圍>`；最後加 `--require-clean` 驗目標講次。音訊交疊例外在 table 用 `preserve_end:true`＋明示 end＋note，不能借它隱藏未解決鏈破口。
- 停頓：先 `volumedetect` 量底噪；本系列常用 **−28dB/0.20–0.30s strict** 與 **−22dB/0.20s soft**，高底噪檔不可只用 −38dB。V4 以 gap 與實體停頓 **重疊≥0.10s** 判讀。
- `build_maps.parse_ebook` 已改用 HTMLParser 巢狀深度收齊全部 `.para-block`，修掉舊 regex 對 `.sutra-pin-host` 的漏段；`tool/jiangjing_para_map/tests/test_parse_ebook.py` 守門全五系列全量段落的 pid/text 一致。不得再讓 span_audit 或 `series_cls` 回退到 regex 段落解析；重分段後總段數可改，不得寫死。
- `span_audit` 只把 `end<=start` 當 zero；**短於 1 秒的實念仍按 READ 稽核**，不得再出現 L6[48] 被誤報 `skip_ok` 的假綠。

## 3. own_first：先語義、後時間

### 3.1 必要條件

own_first 是「**本段語義開頭，在音檔中的第一次實際宣讀**」。必須同時有：
1. 本段印字開頭的 6–12 字上下文（文言同音錯字可用拼音，note 要標）；若取未逐字印出的解說引子，必須另證明前段印字已結束、引子已進入本段語義（L4[61]），不得只靠時間近；
2. 字級 onset／END 或實體停頓證據；
3. 與前段尾、下一段開頭不相混的雙向判讀。SUTRA 首次宣讀前的敘述轉場與 COMM 後方重述要分開（L5[18][52]）。

### 3.2 不得當 own_first 的材料

- 前段 SUTRA 殘頭、後半插引、前段白話收尾；
- 未印出的「這個／那麼／還有／我們／然後」等過場；
- 同字或同音在前段、第二遍重引、DTW j_first DEL 假命中；
- 僅因離舊 start 最近而選出的 ASR 字。

實證：L2[20] 不取「這個」而取印字「時」；L2[54] 不取前段「喂」而取「這是」；L3[47] 不取前段「房」而取「一宿」；L3[50] 不取前段「天明」而取「等天亮」。

### 3.3 SUTRA 與 COMM 分則

- **SUTRA**：取本段位置上的首次獨立宣讀；後面 COMM 重引不是它的起點。
- **COMM**：取本段白話開頭。若 COMM 印字本身以引文開始，可取該重引；若印字先講解，不得拿前段經文重引當 COMM 開頭。**SUTRA→COMM 必須分列「SUTRA 首次宣讀」與「COMM 白話開頭」兩個時間**；L7[76] 人工為 1487.512，不是 agent 的 1478.883（+8.629s），較早音節屬前段經文脈絡，即使前兩字看似吻合、span_ok／前一輪 accept 也不能合併。
- **語序前置**：只有確屬本段印字內容的提前講解才可提前；不能借語序之名吞前段。
- **插講**：依音訊順序切。若白話已先開始，後到的經文可由白話段攜帶，不可製造 start 倒序或負 span。

## 4. zero／READ：有 R 就 READ

1. 先量本段位置上的實際 vocalization R。**R 存在就 READ**，即使只有數字、短偈、殘頭，或下段會重念。
2. R 不存在才 `zero:true`；後段重引不溯歸本段，也不反過來抹掉本段已有的 R。
3. zero→READ 必須明確 `zero:false`，並用鏈推 end；只改 start 不算恢復。
4. zero 錨＝鏈後前個 READ end；head-zero（首個 READ 之前）＝**0.000**。`milli_refine` 重套 2、3 次不得漂移。人工 golden 若有未標旗零寬（L5[70]），只記例外，不擅自補旗。
5. confirmed zero 擋路時不可改它；先重審它是否真的 zero。人工實證 L2[21][53]、L3[14] 都是 zero→READ 後，COMM 才接在 R 後面，而非把 COMM 壓在 zero 同點；L5[20] 則是 READ→zero，因舊 R 其實屬 [18]。**zero 必須雙向驗且證據綁 pid/text，不得只沿用段號。**
6. **R 的存在與 R 的所有權是兩個判斷**：L6[48] 人工改為 zero@857.875，[49] 白話從同點起，證明「何名摩訶…」由後段 COMM 攜帶，不是前段獨立 READ。不得因短念、重引或高字率就搶先配給前段；每次 R 都要核對 pid/text、首次宣讀位置與前後段語義。

## 5. 邊界：壇經從嚴否決吞段

依序執行每個邊界：

1. **前段尾**：找前段末句實際音訊與最後內容字精確 END。
2. **本段 own_first**：按 §3 確認，不得先套公式再找理由。
3. **先選內容轉場停頓，再取位**：own_first 前 10 秒的 dump gap 只是候選；須以 strict/soft 實體停頓及「前段尾在左、本段頭在右」選正確轉場。**不是永遠取最後一個 gap**（L4[47][61]），也不是把舊 start 吸附到最近停頓（L2–L5 回測 MAE 反而 0.702→0.914s）。
   - 已選定實體停頓後，L2–L5 人工取位中位數可按 `<0.5 / 0.5–1 / 1–1.5 / ≥1.5s` 暫用 `.458 / .554 / .804 / .804 × g`；這組係數**只用於實體停頓**，不可套 dump gap。
   - 舊 `.374 / .560 / .650 / .780` 是 dump gap 候選公式，不是內容選點依據，也不可混用。
4. **否決檢查＝淘汰該候選，不是自動退 contact**：
   - V1：gap 切在前段語義收尾或經文句中時列警示並重查雙側內容；長篇續講／切詞／切經文要淘汰，但 **1–3 字短收尾不是硬否決**（L4[107] 人工保留此型）。另找更早／更晚且雙向內容成立的實體停頓，不得自動吞，也不得自動退 contact。
   - V2：候選吞前段 ≥19 字或 ≥3.5s 材料，淘汰。
   - V4：strict/soft 皆無 ≥0.10s 重疊且吞 >3 字，淘汰。吞 ≤3 字也要查有沒有切詞或切經文。
   - 若被吞文字其實是本段自己的開頭，修正 own_first 到該開頭，不能把它誤記成前段。
   - **舊規則「V1/V2/V4 一律取前段末字 END」停用**：L4 contact 僅 14.3%、L5 僅 8.3% 落在人工值 ±0.3s，是主要微調來源。
5. **contact 只表示沒有合法實體停頓，不再表示貼前段 END**：內容已正確切分且 strict/soft 都證明連讀時，先以 **own_first−1.0s** 為播放起點候選，常見範圍0.3–1.8s；前段末內容字精確 END（`t_end_of()`）只作比對證據。1–3字短語尾／語氣詞可成為下一段的播放預留；完整句子、長篇前段材料或切掉本段首詞則須重裁。禁止一律 onset−1.0s、一律前段 END 或插值。
6. **記錄**：note 必含前段尾、own_first 字@時間、所選實體停頓起訖／門檻、其他候選淘汰理由、取位公式或無停頓證據、舊值差、zero 判定；table 另以結構化 `own_first/boundary_mode/lead` 記錄。沒有這些證據就降 conf，不硬猜。

### 5A. L10／L11 golden 後的後半場晚切防線（L12 起強制）

1. **每段都向前重查完整段頭**：搜尋範圍至少包含舊 start 前 10 秒及前段尾；不得只掃舊值後方，或把離舊值最近的同字當 own_first。L10[74] 舊值漏「師言」、L10[78] 漏「人有兩種」，證明字級證據很多時仍可能選錯段頭。
2. **後半場逐一增加早段頭候選**：段序進入本講後半後，note 必須另含「較早完整段頭／現選段頭／兩者取捨」。L10/L11 後半分別有 50.0%／55.1% 邊界被人工前移 0.3–1.5s；這是強制重查訊號，**不是**固定減秒授權。
3. **完整首詞優先於舊 contact**：無合法實體停頓時，先確認本段完整首詞與 6–12 字上下文，再比較 `前段末字 END` 與 `own_first 前 0.3–1.2s` 的可聽預留候選；不得機械地把前段 END 當定案，也不得一律 onset−0.8s。預留不得吞入可辨識的前段完整句、破壞鄰段單調或製造交疊；證據弱就降 conf 並列耳核。
4. **停頓選對才談係數**：L10/L11 人工在停頓內的取位仍大致支持 `.458/.554/.804/.804` 候選組，但必須先證明左側為前段尾、右側為本段完整段頭。人工總體停頓內位置中位數約 .53；不可為迎合中位數而移動有人工值的段。
5. **雙向修正**：L10/L11 有 14 段人工後移；L11[47] 必須避開較早的重引／他段語音而 +2.934s。較早音訊若不是本段語義，就要後移，不能為降低 late 指標硬吞。
6. **有符號 lead 才是新輔助指標**：記 `lead = own_first − start`。人工 metric 覆蓋段的 lead 中位數 L10=.410s、L11=.805s，且多數在 .1–1.5s；因此 `|start−t_first|≤.3` 不再是唯一健康標準。要分開報 late、lead 分布、實體停頓覆蓋與未覆蓋段，不可把刻意段前留白當回歸。

## 5C. L17 人工 diff 後的 lead 防線（立即生效）

1. **語義首字與播放起點分開**：`own_first` 是本段語義首字；`start` 是含段前預留的播放邊界，`lead=own_first−start`。每筆裁決必須有結構化 `own_first`、`boundary_mode=contact|pause`、`lead`；note 仍保留完整雙側內容證據。
2. **舊 contact 已證明會整批晚切**：L17 前70段的22個舊 contact 中21個被人工改動，19個前移，非零 delta 中位數−1.057s；人工 contact lead 中位數1.053s。故 contact `lead<0.3s` 預設 FAIL，不得再用「前段末字 END」當答案。常態以 own_first 前1.0s 為候選，但須依前段短尾與試聽調整，不是固定減秒。
3. **異常雙向都查**：任何負 lead 都是明確晚切；contact lead>1.8s、pause lead>2.5s、pause lead<0.1s 都要重查 own_first 與內容所有權。例外須填 `pre_roll_exception`、`review_required:true`、conf≤0.75，並進高風險覆核與耳核。
4. **不得以例外恢復舊習**：contact 短 lead 例外超過1筆且超過該講 contact 的10%即 FAIL。停頓公式仍只產生候選；L17 有不少人工值比 r5 早0.2s，但也有不變與後移，禁止全場固定減0.2s。
5. **施工前必跑**：`scripts/pre_roll_audit.py --table <表> --out <報告>`；sandbox 會自動再跑一次，未 PASS 不得套 SoT。分析證據與統計見 `GOLDEN_L17_ANALYSIS.md`。
6. **confirmed 前段形成的邊界**：若第一個可調段需要前移，而前一 READ 已 confirmed，前一 READ 的 end 絕不可改。第一個可調段須明示 `preserve_confirmed_boundary:true`＋音訊 note，保留交疊／留縫並列耳核；不得偷偷改人工值，也不得為了鏈轉綠保留錯誤的 lead≈0。

## 5B. 連念兩首偈：先併段，再談邊界（L15 實證）

**書面順序 ≠ 音檔順序時，問題不是「邊界差幾百毫秒」，而是「整段時間落在別的段落裡」。**
《六祖壇經》L15〈無相頌〉前兩首：書面是「偈1／解1／偈2／解2」，音檔是「偈1 → 偈2 → 兩首一起講」：

| 音檔 | 實測 | 內容 |
|------|------|------|
| 1303.71–1306.49 | 偈1 | 迷人修福不修道，只言修福便是道。 |
| 1307.58–1310.00 | 偈2 | 布施供养福无边，心中三恶元来造。 |
| 1310.61–1341.83 | 解1＋解2 | 「迷人呢，這個迷信的人呢…」一路講到「後世雖然有這個福報，但是罪還在」 |

照書面分段硬對，[77]（偈2）的 start 只能落在 [76] 的講解中間——跟播會停在解1、解2 又跳回偈2，永遠對不上，且**任何邊界微調都救不回來**。

### 5B.1 開工前的順序檢查（每講、每個經文區段）

1. 把該區段**每個經文段（`sutra-text`）的首字時間**排成一列（dump 字級流或 SRT 皆可）。
2. 核對音檔是否「念一句、講一段」交替。若出現**兩首（或以上）經文先連續念完、講解才一次講完**，即本節情形。
3. 這種情形**不得**用「把後段 start 往前挪」硬修（那段音訊屬於前段的講解，挪過去只是換一段錯），**必須併段**。

### 5B.2 併段只改產生器，不改 SoT、不改 `ebook/`

`tool/books2ebook/parsers.py` 的 `_LZ_RECITED_TOGETHER`（目前只有 L15）＋`_merge_recited_together()`：

- 鍵＝講次；值＝`(前一段開頭, 後一段開頭)`，做**後段併入前段**：`S1 E1 S2 E2 → (S1S2)(E1E2)`。
- 合併目標必須**往前找最近的同類段**：講次開頭另有一份「全章經文」（`.sutra-full`）也以同一句開頭，用「首次命中」會併到那份全文經文（第一版實測踩到，章首全文必須逐字不動）。
- 只列「師父真的一氣念完」的組；**念一句講一句的偈句一律不動**，不可為了段落整齊順手併。
- 守門：`tool/books2ebook/tests/test_liuzu_recited_merge.py`（單元＋建置產物，斷言「章首全文不被併」「其他講次不動」「字元不增減」）。

### 5B.3 SoT 的時間指派（不代勾）

併段後 pid 全變（`pid = p-` ＋ `md5(text + 段序)`），而 `sync_para_pids.py` **只能**處理「文字不變、段序位移」，**不能**自動把「新段＝舊兩段串接」對上 → 需一次性對齊：新段文字＝連續舊段文字串接，逐講貪婪比對，對不上就停（不猜、不動其餘段）。

- 經文段（兩首併一）：`start`＝原偈1 的 start；`end`＝偈2 念完處（L15＝**1310.400**）。
- 講解段（兩段併一）：`start`＝該 `end`；`end`＝原解2 的 end（L15＝**1341.827**）。
- `confirmed`／`zero`／`reviewed` 照舊、**不代勾**；來源含未確認段就維持未確認（L15 併後兩段仍 `confirmed:false`）。
- 併完必驗：時間單調、無重複 pid、該講 JSON 段落的 pid 與 `ebook/09.html` 的 `.para-block` **順序完全一致**（27 講逐講比對，不是只看目標講次）。

### 5B.4 併段後的重建鏈（pid 會整批位移）

少兩段 → 段序後移 → **L15 之後到 L27 的所有 pid 全換**。固定跑：

```bash
V=tool/word_audio_map2/.venv/bin/python
$V tool/books2ebook/sync_para_pids.py                 # 應為 OK；出現 ? 才需人工判斷
(cd tool/books2ebook && ../../tool/word_audio_map2/.venv/bin/python gen_all.py)
(cd tool/books2ebook && ../../tool/word_audio_map2/.venv/bin/python -m pytest tests/)
$V tool/daily_quotes/select_1095.py --repair-urls     # 以文字重新定位，選文與順序不變
$V tool/daily_quotes/audit_quotes.py
$V tool/site_chrome/check_site.py
```

L15 實測：`sync_para_pids` 五系列全 OK；`09.html` 的 L15 114→**112** 段、全書 3003→**3001**；`--repair-urls` 修 **15** 筆（不修就是 15 筆斷鏈）；`audit_quotes` 通過；`check_site` 全綠；books2ebook **118** 測試全過。

### 5B.5 併完要回頭掃「後面還有沒有」

同一偈頌群常混排（L15 就是：前兩首連念、後面恢復逐句講）。併完**必須逐句再核對本講剩下的偈句**：
L15 [79]@1342.0、[81]@1360.4、[83]@1378.9、[85]@1394.3、[87]@1422–1427、[90]@1450.5–1454、[92]@1472.2–1476、[94]@1497.4–1501.1 全部是「念一句、講一段」→ 只有最前面那一組要併，不可套用整段偈頌。

## 6. ASR 洞、切片與信心

- ≥2.5s dump 洞不直接套長洞 rel；以 strict/soft 實體停頓定界。
- 切片 ASR 原則上只信文字，不信時間戳；主 dump 找得到同字就回主 dump 精確值。多窗時基互斥時棄用切片時間。**單窗字尾＋實停互證仍不是 golden**：L7[83] 人工 1628.985（非 1632.610）、[84] 1651.424（非 1652.840）、[85] 1661.717（非 1663.472），長洞段必須整組驗內容順序、實停與鄰段，不能只憑一個已驗窗。
- **標點／timestamp 必須先對齊**：`clip_probe.py --chars` 先以 `PUNCT_RE` 過濾 text 再對 timestamp；若模型 timestamp 含標點才接受 raw 對齊，兩者數量仍不符就全部 `nan` 並標 `invalid`，禁止直接 `text[k]→ts[k]` 製造假漂移。L11 實證校正後長洞三窗可到 0.00–0.08s 一致；守門 `tests/test_clip_probe.py`。
- **人工解決後以人工值為準**：L7[15]–[18] 現為 READ、confirmed=true、無 zero 旗，start 分別 124.103／127.883／148.171／175.848；舊 blocked 建議值不得回套。切片用來恢復 R 與用來定毫秒邊界是兩件事。
- `volumedetect` 先分辨有聲掉字與真靜音；沒有 ASR 輸出不等於沒念。
- conf 建議：逐字長前綴 .85–.95；拼音／同音 .70–.85；實體停頓補救 .60–.80；弱證據或洞中估計 .50–.65。不得為了全綠灌 conf。

## 7. 施工與驗收

1. pull、快照、記錄 golden hash；建立 dump 與 strict/soft pauses；並先做 §5B 的「經文／講解順序」檢查——發現連念兩首就先併段重建，否則整段對齊白做。
2. 全講每個未 confirmed 邊界都走 §5／§5C；先盤點既有 rN，只寫下一個未用編號，只套用自己產生的表。**每完成一段就立即追加到完整累積工作表、更新總進度，兩者原子寫入並讀回後才做下一段**；3–6 段僅是 `boundary_walk` 證據顯示與彙總批次，不是保存週期。固定檔名、逐段／覆核 checkpoint、SHA 對帳與新 session 接手程序，一律依 `../audio-boundary-review/SKILL.md` §0.1；不得把全講數值只留在模型 context 或 `/tmp`。
3. **第二輪獨立複核先行**：zero 雙向翻轉、ASR 洞、首次宣讀／重引、>2s 改動、preserve_end 與 conf≤0.65 都要由未參與初裁的 agent 重看原始字流／停頓；單次 LLM 語義盲測在 L4 會退化，不得一人一案直接落地。**使用者禁止 sub-agent 時不得啟用 reviewer**，改依 §1.7 做 root 自我覆核並如實標記非獨立覆核。
4. **先 lead 稽核與 sandbox、後碰 SoT**：先跑 `scripts/pre_roll_audit.py --table <表> --out <lead報告>`，再以鎖版 ASR venv 跑 `scripts/sandbox_episode.py --lecture <N> --table <表> --baseline <快照> --workdir /tmp/l<N>_sandbox --require-clean`。sandbox 會再驗 lead、隔離套用3次驗冪等、跑結構保護及 before/after metric、batch、milli_audit；未 PASS 就回表重裁。
5. sandbox 全綠後才對 SoT 跑 `milli_refine.py` dry-run→apply；第 2、3 次必須 **0 段變更**。head-zero 另查，不得只看 READ 鏈。
6. 驗證其他講次 byte-identical、所有 confirmed／reviewed 不變、pid/text 不變、無負長度／非單調／鏈破口、末段 end=duration；交疊例外只走 `preserve_end` 並在 earcheck 逐段列出。
7. **L4–L7 與 L10／L11 分開回歸**：任何新自動規則都要逐講報 MAE、±0.3s／±0.5s 比例及 contact／hosting／zero 分組，且以最新人工值為準；L10／L11 另報前／後半前移 0.3–1.5s 段數、雙向修正、lead 中位數與實體停頓命中，禁止只報合計平均、nearest-pause snapping 或用舊表重現取代人工版。strong head/final 可低優先複核，舊 contact／weak-nearest 必須重裁；L7[76] 同型的 SUTRA 首次宣讀 vs COMM 白話開頭、L6[48] 同型的 R 所有權、L10[74][78] 同型的漏段頭必查。
8. 跑完整 HTMLParser `span_audit`、`pin_check`；metric 未被覆蓋＝未判定，不是正確，所有 >0.7s 殘餘逐筆裁定。span unknown／bad 逐段解釋，不能為比例把 READ 改回 zero。
9. `sync_para_pids.py`→鎖版 venv `gen_all.py`→books2ebook／word2ebook pytest→`check_site.py`。人工未勾 reviewed 前，公開 ebook 不注入新講次是正常閘門，不可代勾。
10. 交付 SoT、rN 裁決表、耳機清單與實際驗收輸出；每個 conf≤0.65、掉字洞、zero→READ、V1/V2/V4、語序／插講都列入人工試聽。

## 8. 第 4 期特別守門

- 不把舊 agent 草案直接套回人工版；只借作候選證據，逐段依本 skill 重裁。
- [21]/[22] 要先量「童子曰…」自己的 R，不能仿舊③直接 zero；若 R 成立，[21] READ，[22] 接在 R 後。
- [0]–[15] head-zero=0.000；[33] 這類白話先起、經文後到的插講不可倒序；[68] 須證明有無獨立偈語，不可一概 zero。
- 舊零寬 [52][67][83][92][97] 必須各自以 R 證明 READ，不能只是沿舊表恢復。
- 對所有自動提案先做「前段插引 vs 本段印字開頭」檢查，特別是 [24][69][80][85][92][93][94][96][100][106][112]。

## 9. 完成定義

- [ ] 最新人工 golden 未變；其他講次 byte-identical。
- [ ] 每個邊界都有 §5／§5C 證據與 note；own_first 不是前段插引／過場；`pre_roll_audit` PASS，contact 不再整批 lead≈0。
- [ ] 每個 zero 都證明 R 不存在；每個短 R 都 READ 且 `zero:false`。
- [ ] §5B 順序檢查已做：連念兩首（含以上）的經文已併段、逐句念的沒被誤併；併段後走完 5B.4 重建鏈（pid／daily_quotes／check_site 全過）。
- [ ] 鏈、head-zero、幂等、pid、非目標講次全過；音訊證實的交疊／未標零寬例外有逐段記錄，且未為轉綠改寫人工值。
- [ ] metric／span／pin 殘餘逐項裁定，未把工具無輸出當正確。
- [ ] 人耳清單完成；agent 未代勾 confirmed／reviewed；ebook 重建與測試通過。
