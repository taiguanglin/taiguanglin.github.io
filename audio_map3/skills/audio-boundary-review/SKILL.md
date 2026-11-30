---
name: audio-boundary-review
description: >-
  以「全邊界重裁 → 高風險獨立覆核 → 隔離驗收 → 保護式套用」做音檔段落時間校準。
  適用講經、問答或逐字稿與音檔的段落級對齊、毫秒級重校、修掉反覆 1–3 秒微調、
  ASR 掉字洞、zero/READ 誤判、首次宣讀與重引混淆；也適用其他 agent 接手同一校準流程。
---

# 音檔邊界重裁與高風險獨立覆核

## 核心原則

**先判定話語屬於哪一段，再決定毫秒落點；先完成全邊界初裁，再讓未參與初裁的 reviewer 挑錯。**

不要把「小數點三位」當成準確度。真正的誤差常來自：
- 把前段經文、重引、過場語或下段解說誤配給本段；
- 疑難時一律取前段末字 END，或把舊 start 吸附到最近停頓；
- ASR 掉字時沿用錯的 `own_first`，或把切片時間戳當人工真值；
- 用鏈完整、span/metric 改善或高 conf 掩蓋錯的內容歸屬。

本流程的產出是「有逐段證據、經獨立覆核、可重現的候選校準」，不是自動保證人耳級完成。
`confirmed`／`reviewed` 只能由使用者在 UI 或明確人工流程中設定，agent 永不代勾。

## 適用與優先序

1. 先讀 repo、目錄與系列的 `AGENTS.md`／專用 skill；專用規則優先於本通用流程。
2. 《六祖壇經》另讀 [`../liuzutanjing-milli-align/SKILL.md`](../liuzutanjing-milli-align/SKILL.md)；
   通用工具與歷史規則見 [`../milli-align/SKILL.md`](../milli-align/SKILL.md)。
3. 工具、JSON schema、報告模板與指令見 [`REFERENCE.md`](REFERENCE.md)；必要反例見
   [`EXAMPLES.md`](EXAMPLES.md)。
4. 使用者指定「從某期開始」時，之前的期數全部凍結；指定「停止」時，停止 agent／job，
   不再改 SoT，只做使用者另外要求的文件工作。

## 0. 凍結人工成果與施工範圍

1. 確認工作樹與遠端／其他 session 的最新狀態；不可拿舊草案覆蓋較新人工版。
2. 快照 SoT 到 `/tmp/<series>_before_L<N>_r3.json`，記錄 SHA-256。
3. 明確列出：
   - 目標講次與可調段；
   - 所有 `confirmed`／`reviewed` 保護項；
   - 不得改動的非目標講次及其他使用者檔案。
4. 以目前 `pid + text` 核對段落。**重新分段後，舊表段號不是主鍵**；只能依 pid/text
   找候選證據，不得直接套舊索引。
5. 預設一次只進行一個 agent：初裁完成才啟動 reviewer，reviewer 完成才進下一期。
   root 可跑工具與整合，但不得用多個並行 agent 趕進度。

## 1. 備齊獨立證據

- 原音檔與真實 duration；
- 全講字級 ASR dump（保留 onset／END，不可用 SRT 行內插值代替）；
- 對應 ebook 的段落 pid/text/class，段落解析須能收齊巢狀 `.para-block`；
- 實體停頓：先量底噪，再選合適 strict／soft `silencedetect` 門檻並存全講結果；
- ASR 洞清單、現有 rN 表與 earcheck。舊表只是線索，不是答案。

常用工具：
- `audio_map3/skills/milli-align/scripts/boundary_walk.py`：段頭、前段尾與字級窗；
- `seq_align.py --mode chars`：精確 onset／END；
- `clip_probe.py --chars --times`：掉字區重轉寫；
- `volumedetect`：區分真靜音與 ASR 失效。

## 2. 第一階段：全邊界重裁

### 2.1 每個可調段都要判，不能只改工具旗標

對每個未保護段，依序做以下判斷：

1. **前段尾**：找前段實際結束語句與最後內容字的精確 END；語氣詞／過場的歸屬也要判。
2. **本段 own_first**：找本段語義開頭的第一次實際宣讀，需有 6–12 字上下文支持；
   不能只取同字、同音、第二遍重引或離舊 start 最近的字。
3. **SUTRA 與 COMM 分開記時**：
   - SUTRA 取本段位置上的首次獨立宣讀；
   - COMM 取自己的白話開頭。若 COMM 印字以引文開頭，才可取該重引；
   - SUTRA→COMM 必須分列「經文首次宣讀」與「白話開頭」，不得因前幾字吻合就合併。
4. **R 的存在與所有權分開**：附近聽到這些字，不代表它們屬本段。
   zero→READ 與 READ→zero 都要驗；證據綁 pid/text、首次宣讀位置與前後段語義。
5. **選內容轉場停頓**：dump gap 只提供候選；以「前段尾在左、本段頭在右」選正確實體停頓。
   停頓落在前段句中、詞中或吞掉本段開頭時，淘汰該候選，不是自動退 contact。
6. **取毫秒值**：已選定實體停頓後才用該系列 golden 校準的取位方式。
   contact 僅在「內容已正確切開，且 strict／soft 都沒有可用實體停頓」時採用，
   值取前段最後內容字 END，不用 onset、任意 −0.2s 或插值。
7. **記錄不確定性**：同音、弱拼音、洞中估計、切片時基互斥都要降 conf 並列耳核；
   不可為了全綠灌 conf。

### 2.2 ASR 洞的特別規則

- 段界落在 ≥2.5s 洞區時，必須用切片恢復完整文字與前後段順序，不能「保留舊值＝已判定」。
- 切片文字可用來推翻錯的 own_first；切片時間戳仍須多窗、主 dump 與實體停頓交叉驗證。
- 單窗局部吻合不是 golden；多窗互斥時棄用該時間戳，保留低 conf。
- `clip_probe` 的字元與 timestamp 必須先對齊標點；數量不符時標 invalid，禁止直接 `text[k]→ts[k]`。
- `volumedetect` 顯示有聲時，「ASR 無字」不等於「沒有念」。

### 2.3 每批立即落地

每 3–6 段就將累積裁決寫成有效 JSON 並讀回驗證，不要把全講數值只留在模型 context。
每筆至少含 `i / pid / start / zero / conf / method / note`；`end` 預設由鏈推導。
note 必含：前段尾、own_first、首次宣讀／白話開頭、所選停頓或 contact 證據、
淘汰理由、R 所有權、舊值差及信心限制。

寫正式報告前先盤點既有 rN，使用下一個未用編號；舊報告不可覆寫，只套用自己產生的表。

## 3. 第二階段：高風險獨立覆核

初裁表完成前不得啟動 reviewer。reviewer 必須是未參與初裁的新 agent／新上下文，
任務是**挑錯，不是背書**；不可只讀初裁 note 就接受。

### 3.1 必查集合（取聯集）

- 所有 `abs(新 start − 舊 start) > 2s`；
- 所有 `conf <= 0.65`；
- zero↔READ 雙向翻轉、R 所有權疑問；
- ASR 洞、首次宣讀／重引、SUTRA→COMM、插講／語序前置；
- `preserve_end`、鏈／單調／負長度／極短胖 span、confirmed-zero 衝突；
- 另抽強證據與未改動段，避免只查「看起來危險」的段。

reviewer 也要掃完整表，能加入初裁漏掉的高風險段；前一輪 accept 不具免疫力。

### 3.2 覆核方法與輸出

每筆必須回到原字流、原音停頓與前／本／後段文字，輸出：
- `accept`：時間可保留，附獨立證據；
- `replace`：給新 start，附精確字級／實停依據與換值理由；
- `note_fix`：時間不變但證據、算術、zero 分類或 own_first 記錄有錯，須修 note。

禁止只寫「感覺合理」。replace 需避免再次犯首次宣讀／重引與停頓選錯的錯。
confirmed 保護項若被證實有問題，只能列入 `blocked`／人工試聽清單，
不得解除 confirmed、不得混入實際套用表。

### 3.3 合併

root 將 reviewer 的 replace／note_fix 合併成新的完整表，重新驗證 coverage、算術、
zero 所有權、鏈與單調。不得只套差分而讓 note 與最終值不一致。
合併後若新增 >2s 改動、zero 翻轉或新的洞區疑問，要再覆核該變更，不可無限背書。

## 4. 隔離驗收後才可套 SoT

先在 `/tmp` sandbox 套用，不得直接對 SoT 試錯。至少驗：

1. 表覆蓋全部且僅限可調段；confirmed／reviewed／pid／text 未變；
2. 連續套用 3 次的檔案 SHA-256 完全相同；第 2、3 次均為 0 段變更；
3. 無負長度、非單調、未預期鏈破口；末 READ end=duration；
4. 非目標講次 canonical JSON byte-identical；
5. zero 旗與零寬一致；**短 READ 不可因 <1s 被當 zero**；
6. before／after metric、batch、milli_audit、span、pin 有執行結果與殘餘裁定。

交疊確有音訊依據時，才用 `preserve_end:true`＋明示 end＋note 保留；
不可為修鏈改 golden 或吞段，也不可把例外藏成假綠。

`sandbox_episode.py` 與 `audit_alignment.py` 是《壇經》專用實作；其他系列若無對應腳本，
先建立同等隔離與保護驗收，不可拿不同系列的 baseline／golden 清單硬套。

## 5. 正式套用與發布

1. sandbox 全過後才跑 `milli_refine.py` dry-run→apply；再套用兩次確認 0 變更。
2. 重跑保護稽核；SoT 應與已通過的 sandbox byte-identical。
3. 逐筆解釋 metric／span／pin 殘餘；工具沒有覆蓋＝未判定，不是正確。
4. 產出：SoT、完整裁決表、獨立 review、結構／sandbox 結果、earcheck 與進度檔。
5. 依 repo 流程跑 pid 同步、鎖版 venv ebook rebuild、相關 pytest 與 `check_site.py`。
6. `reviewed=false` 時公開 ebook 不注入新講次是正常閘門，不可代勾。
7. 若只完成文件或使用者叫停，停在文件產出，不繼續校時或重建。

## 完成定義

- [ ] 最新人工版、非目標講次及其他使用者檔案未變。
- [ ] 每個可調邊界都有初裁證據；舊段號未直接沿用。
- [ ] 高風險聯集已由獨立 reviewer 查看原始證據，replace／note_fix 已正確合併。
- [ ] zero 雙向、R 所有權、首次宣讀／白話開頭、ASR 洞均有交代。
- [ ] sandbox／SoT 三次套用冪等、結構與保護稽核全過；殘餘指標逐項裁定。
- [ ] 弱證據與 blocked 保護項如實列出，沒有把 agent 結果宣稱為人工完成。
- [ ] 後續 pid、ebook、測試與交付文件完成，且 agent 未代勾 confirmed／reviewed。
