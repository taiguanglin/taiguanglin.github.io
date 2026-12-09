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
2. 《楞嚴經》另讀 [`../lengyanjing-milli-align/SKILL.md`](../lengyanjing-milli-align/SKILL.md)；
   《六祖壇經》另讀 [`../liuzutanjing-milli-align/SKILL.md`](../liuzutanjing-milli-align/SKILL.md)；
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

## 0.1 跨 session 逐段進度（強制）

長流程必須假設「任何一批後都可能中斷，並由完全沒有前文的 agent 接手」。進度與裁決本體
不得以聊天內容、`todo` 或 `/tmp` 為唯一保存位置。

### 固定順序與耐久檔

1. 依各講 `audio` 檔名解析日期，**日期升冪、同日期再依講次數字升冪**；講內依 `paragraphs[]`
   索引逐一處理。不可跳講、跳段、只處理工具旗標或從最新日期倒做。
2. 總進度固定寫在
   `tool/jiangjing_para_map/reports/<series>_audio_boundary_progress.json`。
3. 當講工作表固定寫在
   `tool/jiangjing_para_map/reports/<series>_L<N>_adjudication_rN_work.json`；
   完成後另存去 `_work` 的正式表。舊 rN 一律不覆寫。
4. `/tmp` 只放可重建的 baseline、ASR、停頓、metric 與 sandbox。**工作表或進度只在 `/tmp`
   即視為尚未保存**；接手時應先把仍存在的舊 `/tmp` 工作表驗證後遷入上述 repo 路徑。

### 每段即時 checkpoint（3–6 段僅為證據顯示／彙總批次）

**每完成一段裁決，必須先完成該段的耐久 checkpoint 並讀回，才能處理下一段。** 不得把 3–6 段
只留在聊天或記憶體再一次寫入；3–6 段只用於 `boundary_walk` 輸出與 `batch_history` 彙總，
不是允許遺失進度的保存週期。任何一次寫入或讀回驗證失敗就停止前進，先修復落盤問題。

每段完成後，立即做完以下事項：

1. 將該段追加到完整累積工作表，更新總進度，兩者都原子寫入（先寫同目錄暫存檔、`flush`＋
   `os.fsync`，再 `os.replace`），並分別重新讀回 JSON、核對剛完成段與 SHA 後才繼續。
2. 工作表必須是完整累積表，不是只含本批；段索引無重複、無缺口，`pid` 與目前 SoT 同索引
   完全一致，所有數值 finite。每一筆仍須符合 §2.3 的證據欄位。
3. 總進度至少記：`schema_version / series / workflow / status / lecture_order /
   current_lecture / current_audio / current_paragraph_count / next_i / completed_indices /
   completed_lectures / pending_lectures / batch_history / work_table / final_table /
   baseline（含 SoT SHA-256）/ evidence（含可重建來源與 SHA-256）/ updated_at /
   lecture_history / review_mode / 各種 limitation`。
4. `next_i` 必須等於工作表第一個未完成索引；`completed_indices` 必須與工作表一致。
   每段另記 `last_completed_i`、`last_checkpoint_at`、`work_table_sha256` 與 `readback_valid:true`；
   `batch_history` 在 3–6 段彙總時記 `lo / hi / count / readback_valid`，修改前一批時另記 amended 項。
   若中斷時只有工作表寫成功、總進度尚未更新，接手者以工作表為準重建總進度並記修復原因。
5. 每講完成初裁、覆核、sandbox、正式套用時都更新 `status`；只有正式表、review、structural、
   sandbox、earcheck 與 SoT 套用後 SHA 均齊備，才可把該講列入 `completed_lectures`。
   agent 不得為了推進度代勾 `confirmed`／`reviewed`。
6. **覆核階段也逐筆即時 checkpoint**：高風險聯集先固定成有序 `review_pending_indices`；
   每裁完一筆就把完整累積結果原子寫入 `<series>_L<N>_review_rN_work.json` 並讀回，同步更新
   `review_completed_indices / review_pending_indices / review_next_i / review_work` 與 SHA。
   `replace` 必須同步修訂 adjudication 工作表、記 amended 原因並重驗 pid／索引／鏈；未完成覆核
   不得只靠 `status` 推測完成度。新 session 以 review 工作表第一個未裁索引續做，完成後才另存
   去 `_work` 的正式 review。若新證據只推翻最後一筆已存 review，用
   `review_checkpoint.py amend` 同步修兩表並記 `post_validation_amendments`，不得悄悄改歷史；
   較早段不得用此捷徑。後續合併、sandbox、正式套用若分批，也沿用同樣的耐久索引欄位。

### 新 session 接手程序

1. 先讀本 skill、repo／目錄規則與總進度，再讀工作表；不要憑聊天摘要重建任何段值。
2. 檢查工作樹與其他 session 變更。目前 SoT SHA 必須符合進度中的 baseline 或最近已完成狀態；
   不符時先停止套用，依 `pid + text` 對帳，不可讓舊表覆蓋較新人工版。
3. 驗證工作表索引、`pid`、必要的 `text`、舊值與 SoT；以「完整累積表的第一個缺段」決定下一段，
   不可只信 `next_i`。已完成講次也須有上述交付物及 SoT SHA 佐證才可跳過。
4. `/tmp` evidence 遺失時，可依原音與既有工具重建；repo 工作表存在時不得重做自己完成的段落。
   若工作表也遺失，標記資料缺口並從該講第一個無耐久裁決的段落重建，不得假稱無縫接手。
5. 接手後的第一個 checkpoint 要記 `resumed_at` 與 `resume_check`，列出 SoT SHA、工作表 SHA、
   已驗證段數與實際接手索引。初裁用 `progress_checkpoint.py commit --resume`，覆核用
   `review_checkpoint.py commit --resume`；review 工具同樣會驗證聯集前綴、pending/next、pid 與 SoT SHA。
   使用者只須要求「依 audio-boundary-review skill 從 `<series>_audio_boundary_progress.json`
   繼續未完成部分」。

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

**使用者明確禁止 subagent 時，不得啟用 reviewer agent。** root 須在完整初裁表落地後，
另做一輪從原始字流、原音停頓與前／本／後段文字出發的高風險覆核，並在進度、review、
sandbox 與交付說明統一記 `review_mode=root_only_recheck_not_independent_reviewer`。
這只能稱「root 自我覆核」，不得宣稱完成獨立 reviewer 項目；覆核範圍與證據要求不變。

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
