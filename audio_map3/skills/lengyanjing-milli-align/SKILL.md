---
name: lengyanjing-milli-align
description: >-
  《楞嚴經》專用「段落↔音檔」毫秒級對齊 skill。依 L1–L4 全講人工 confirmed
  golden 校准：逐一重查原音與字級流，全講分段驗 ASR 時基，先合併近鄰實體停頓，
  再判內容轉場；後半段強制比較較早／現選完整段頭，禁止 contact 一律落到前段末字 END、
  長洞或印字詞組硬否決、短收尾一概歸下段，以及整批固定減秒。
  用於 audio_map3/lengyanjing.json 的段落校時、zero/READ 覆核與後續講次對齊。
---

# 楞嚴經專用毫秒級段落對齊

本 skill 優先於 `../milli-align/SKILL.md` 的通用 contact／最後停頓規則；通用工具、ASR 洞與保護流程仍適用。L1–L3 人工差異見 [`GOLDEN_ANALYSIS.md`](GOLDEN_ANALYSIS.md)，**L4 全講人工 diff、局部 ASR 時基漂移與切片複驗見 [`GOLDEN_L4_ANALYSIS.md`](GOLDEN_L4_ANALYSIS.md)**；機器明細見 `tool/jiangjing_para_map/reports/lengyanjing_L4_golden_diff_20261212.json`，跨 session 與逐段 checkpoint 見 `../audio-boundary-review/SKILL.md`。

## 1. 人工 golden 與施工範圍

1. 開始前 `git fetch origin main`，核對本地／遠端與工作樹；不得以舊裁決表覆蓋較新人工版。先快照 SoT 並記 SHA-256。
2. 2026-12-11 對帳基準：SoT SHA-256 `1dd7dde5ea06d9bfa2010e1b9b1c43d9f07f8e31f71e907364809f8fdfc3ffea`；**L1 99/99、L2 80/80、L3 101/101 confirmed 且 reviewed=true**。這些段的 `pid/text/start/end/conf/method/confirmed/zero` 及講層 `reviewed` 全凍結。舊基準 `237c244` 的「L3 僅[0]–[50]人工」已被完整人工版取代；之後若有新版，以新版為準。
   - **2026-12-12 新增 L4 人工基準**：commit `0eb01ea`，**L4 105/105 confirmed、reviewed=false**；人工 diff 為 `b20b957^` 的 r3 → 最新 SoT。L4 全部 confirmed 內容同樣凍結，reviewed 不得代勾。詳見 §4B。
3. **confirmed 段尾也是鐵錨**：調整下一個未確認段 start 會改前一 confirmed 段 end 時，該邊界不可動。此段仍可核 own_first、zero 與右邊界，note 明記左邊界受保護。
4. 只動指定的未確認段；其他講次與非目標段 canonical JSON byte-identical。agent 永不代勾 `confirmed`／`reviewed`。
5. `method=ngram` 可能只是 UI 存回格式，不能据它推斷證據或演算法。
6. **全程不啟用 subagent**：root 逐段初裁＋另一輪原始證據自我覆核，並記 `review_mode=root_only_recheck_not_independent_reviewer`，不得冒充獨立 reviewer。

### 1A. 全系列順序與新 session 接手

1. 依各講 `audio` 檔名解析日期，**日期升冪、同日期再依講次數字升冪**；講內依 `paragraphs[]` 索引逐一處理，不跳講、不跳段、不由最新日期倒做。使用者人工 confirmed 段只保護與對帳，不重裁。
2. 總進度固定為 `tool/jiangjing_para_map/reports/lengyanjing_audio_boundary_progress.json`；當講完整累積工作表為 `lengyanjing_L<N>_adjudication_rN_work.json`。每段 commit 後立即更新 `current_lecture/current_audio/next_i/completed_indices/completed_lectures/pending_lectures/baseline/evidence/work_table/final_table`、兩份 SHA 與 `readback_valid`。
3. 每講依序完成：逐段初裁 → root 高風險覆核 → **後半全量補強稽核與合併檢查** → 正式表 → structural／sandbox／earcheck → SoT 三次冪等套用。全部齊備才把該講列入 `completed_lectures`，再初始化下一個日期的講次；舊 rN 與 `lecture_history` 永不覆寫。後半稽核另存 `<series>_L<N>_second_half_audit_rN_work.json`，並在總進度 `second_half_audit` 逐段記 `completed_indices/next_i/replacement_indices/SHA/readback_valid`。
4. 新 session 先讀本 skill、`../audio-boundary-review/SKILL.md` §0.1、總進度與工作表，再執行：
   ```bash
   python3 audio_map3/skills/audio-boundary-review/scripts/progress_checkpoint.py inspect --series lengyanjing
   # 覆核階段則改用：
   python3 audio_map3/skills/audio-boundary-review/scripts/review_checkpoint.py inspect --series lengyanjing
   ```
   核對目前 SoT SHA、工作表 SHA、連續段序、pid/text、confirmed 保護與實際第一個缺段；不能只信 `status` 或聊天摘要。初裁下一筆用 `progress_checkpoint.py commit --resume`，覆核下一筆用 `review_checkpoint.py commit --resume`。
5. `/tmp` 的 ASR、停頓與切片只是可重建證據，不是進度本體。遺失時依原音重建；工作表存在就不得重做已保存段，工作表也遺失則如實記資料缺口，從該講第一個無耐久裁決段重建。

## 2. 必備證據

- SoT：`audio_map3/lengyanjing.json`；目標音檔：`audio/jiangjing/<lecture.audio>`。
- 字級流：`/tmp/funasr_cache/lengyanjing/<N>.json`；缺則用鎖版 ASR venv 跑 `funasr_dump.py`。重建後記 SHA、字數、duration；舊 note 只作線索。
- 原音：先 `volumedetect`，再產生全講 strict/soft `silencedetect`。L3 可用 **−28dB/0.30s** 與 **−22dB/0.20s** 起點；不可因壓縮音檔有聲而誤用 −38dB 後宣稱無停頓。
- 每個目標邊界都要有：前段尾字級 END、本段 own_first、前／本／後段文字、附近全部 strict/soft 停頓、舊值與淘汰理由。
- ASR 洞 ≥2.5s 先用切片恢復文字並以 `volumedetect` 分辨有聲掉字；主 dump 有同字就回主 dump 時間，切片時間不得直接當人工真值。
- 本 skill 輔助腳本（`scripts/`，皆唯讀取證、不改 SoT）：`physical_pauses.py`（ffmpeg silencedetect 產生 strict/soft 停頓事件）、
  `boundary_evidence.py`（重建單一邊界的原音與字級證據窗）、`boundary_adjudicate.py`（逐段產出 prev_tail／own_first／停止候選等裁決證據）、
  `boundary_basis_audit.py`（稽核每個邊界實際依據是停頓中點或接觸）、`audit_alignment.py`（保護 golden 與驗收候選 SoT）、
  `windowed_clip_stream.py`（40s 重疊窗字級流與時基報告）。

## 3. 每段逐一音頻對齊（不可跳段或整批套公式）

依段落索引順序，對每個未確認段執行：

1. **前段尾**：找前段主句與短收尾句的實際字流，記最後內容字精確 END；同時標出短收尾句的開頭，不能只記整段最後一字。
2. **本段 own_first**：以本段語義開頭第一次實際宣讀為準，需 6–12 字上下文。SUTRA 首次獨立宣讀與 COMM 白話／行內重引分列；不得取前段同字、第二遍重引或離舊值最近的字。
3. **R／zero 雙向驗**：本段位置有實念 R 才 READ；無 R 才 `zero:true`。短念、殘頭、下段重引都須判所有權，不能只沿舊旗。
4. **建立完整停頓候選**：至少掃 `own_first−12s … own_first+0.3s`，並涵蓋前段短收尾句之前及舊 start 前後。列出 strict/soft 全部候選，不得只列「own_first 前最後一個」。
5. **先合併停頓碎片**：同門檻相鄰事件間隔 **≤0.10s** 先合併，再量長度與取位。strict/soft 可互補證明，但不得把不同門檻的事件無條件疊成超長停頓。
6. **選內容轉場**：前段主體在左、本段話題在右才是轉場。前段短收尾句可以作下段聽覺 lead-in；不能只因收尾句印字屬前段就否決它前面的停頓。
7. **否決錯候選，而非自動退 contact**：切在經文主句、長篇前段材料續講或 ASR 假隙者淘汰，繼續比較其他較早／較晚實停；若被吞文字其實是本段開頭，先修 own_first。**但印字詞組不是絕對邊界**：完整人工版 L3[75]=1352.633 採用「途｜中獨歸」短收尾前實停，[92]=1760.318 採用「一個｜人出去了」之間的實停；因此短收尾可作 lead-in 時不能僅憑「切詞」硬否決。仍須證明沒有吞掉前段長篇主句、沒有破壞本段完整首詞；[91]=1745.820 也不是舊 contact 1746.620，顯示每例都要回到原音，不能拿案例當固定 offset。
8. **取位**：已選停頓後才比較候選位置。通用 `.374/.560/.650/.780 × gap` 只作起點；長停另看 .65–.85，短停看停頓末−0.1s。人工值離散，禁止固定係數或全域 ±0.1／−1.3s。
9. **contact 是最後退路**：只有完整候選掃完、strict/soft 都沒有可用實停，才取前段末內容字精確 END。若停頓邊緣與自然語句起點略有偏移，須記實停與字級證據，不得為遷就公式腰斬詞語。
10. **打結逐例判**：第一遍若已開啟本段話題，邊界取第一遍前的轉場停頓；若只是前段口吃，才取完整後遍。不得一律丟棄不完整第一遍（L3[26]），也不能一律取第一遍：L3[88] 人工 1662.900 比 r3 的 1661.744 後移 1.156s，落在兩次「精舍」之間的停頓，證明重複專名也要判內容所有權與實際轉場。
11. **立即 checkpoint**：每段寫 `i/pid/start/zero/conf/method/note/old_start`，note 必含前段主尾與短收尾、own_first、合併後停頓、其他候選淘汰、R 所有權、舊值差與限制。原子寫工作表＋總進度並讀回後才做下一段。

## 4. 楞嚴經專用判讀重點

- **長篇文言與人名**：同音錯字可用拼音與後續語義，但 conf 降至 .70–.85；不得因 ASR 無字就 zero。
- **經文→講解**：SUTRA 取首次宣讀，COMM 取自己的白話或印字行內重引。兩者時間必須在 note 分開。
- **短導言**：如「下一句」只有約 1s，仍是 READ；不能因短就 zero。其右邊界常需與後段經文一起裁。
- **語序／插講**：依原音順序切，不能製造負 span；短收尾可作 lead-in 不等於可吞前段長篇主句。
- **長咒／ASR 失效**：以原音、切片文字、實停與語速為限，弱證據 conf≤.65 並列耳核；不灌高 conf。
- **結尾**：末 READ `end=duration`，最後收場也要逐字核，不得只沿用舊 start。

## 4A. 後半段全量補強稽核（L4 起強制）

完整人工版證明後半段是高風險區，而不是只需抽查工具旗標：L1[51]–末段有 45/48 段被人工改動、39 段前移，31 段差 0.3–1.5s；L3 r2 後半 50/50 段全改，median −1.447s；即使 r3 後仍有 41/50 段與人工不同。L2 後半則多為微調，證明不得跨講次套固定 offset。

1. **每個後半段都要三欄取捨**：note 必含「較早完整段頭／現選完整段頭／兩者取捨」，搜尋至少涵蓋舊 start 前 10s、前段主尾與短收尾；不可只掃舊值後方或拿最近同字充數。初裁完成後另跑 64/64 式的後半全量補強表，不能只抽高風險。
2. **長 ASR 洞不等於無效停頓**：L3[70] r3 淘汰長洞並取 1300.561，人工卻為 1298.887，落在 1296.874–1299.312 長實停內。洞內要以原音音量、strict/soft 與內容順序判斷；不可因「後方仍有短收尾字」就整段否決。
3. **短收尾／結果句沒有固定所有權**：L3[75][92] 可成下段 lead-in；但 [97] r3 把「會死掉，所以禁止遠游」提前歸下段而得 1864.815，人工卻後移至 1866.989。必須區分短語氣收尾與前段結果主句，不能一概提前或一概 contact。
4. **無近鄰實停也不自動等於 contact**：L3 後半人工有 12/50 無近鄰 strict 停；[100] 人工 1919.574 不是 r3 的前段末字 END 1920.730。先核完整首詞、語義轉場及可聽預留，證據不足才退 contact，並降 conf／列耳核。
5. **confirmed 左界只保護當次施工**：L3[51] r3 因人工[50]段尾而保留 1009.330，完整人工版後為 1008.347。agent 當下絕不可改 confirmed；但不得把保護值當成永久真值或用舊表覆蓋後續人工版。
6. **補強表也逐段 checkpoint**：記 `i/pid/start/earlier_complete_head/current_complete_head/decision/verdict/new_start/raw_context_rechecked`；replace 先寫補強工作表，全部後半掃完才合併正式表、重跑 sandbox。原 review 不改寫，另記 `post_validation_amendments` 與 `pre_apply_old_start`。

## 4B. L4 全講人工校准：全講時基分段驗（L5 起強制）

L4 人工共改 94/102 個 start；後半 52/52 全改，[88]–[101] delta 中位數 −6.632s，但尾段又出現後移。原音切片證明這是**局部、非等比的主 dump 晚漂**：例如 [88] 主 dump「我們」1576.900，實際切片 1568.990，人工 1568.601 落在 strict 1567.839–1569.136；[89] 主 dump 1579.600，切片 1571.100，人工 1570.480。詳細數據與反例見 [`GOLDEN_L4_ANALYSIS.md`](GOLDEN_L4_ANALYSIS.md)。

1. **不得只驗講首／尾或單一窗**：用 40s 窗、30s step 重疊掃全講，保存原輸出；以 `scripts/windowed_clip_stream.py` 保留距窗中心最近的字並產生重疊時基報告。重疊無共同文字或時基互斥的區域不得灌高 conf。
2. **內容錨點與時基分開**：沿用舊表已核過的 own_first 所有權，將其映射到切片字流；不可因重新全文匹配而跳到前段同字、第二遍重引或另一段短導言。切片合併檔的合成 END 不是 contact 真值。
3. **時基衝突時，實體停頓優先於主 dump contact END**：L4 人工有實體停頓支持 88/102，agent 僅 48/102；其中 44 段由「agent 無停頓」改成人工有停頓。主 dump 的前段末字 END 在漂移區不可再用來否決實停。
4. **仍不得機械取最後停頓**：L4 回測「切片 own_first 前最後實停」只命中 43/78 個人工停頓。必須逐段比較前段主尾／短收尾、較早完整段頭、現選完整段頭、SUTRA 首次宣讀與 COMM 白話；短導言與後段經文不可共用同一停頓。
5. **用共享內容錨點驗晚切**：L4 可比 81 段的 `own_first−start` 由 agent 中位 −1.499s、64 段 <−0.3s，改善為人工中位 +0.360s、僅 6 段 <−0.3s。L5 起每段記 main/clip own_first、lead 與負值裁定；不可把此處統計變成固定 +0.36s offset。
6. **無實停／無映射是獨立類別**：L4 人工仍有 14 段無近鄰實停、4 段後移，且 zero 無翻轉。不可為全綠假造停頓、整批減秒或強翻 zero；估計接觸型降 conf、列 earcheck。
7. **每段 note 追加時基證據**：`main_own_first／clip_own_first／mapping(exact/local-estimate/none)／selected_pause／old_contact_rejected／lead／limitation`。後半全量三欄稽核仍須執行，時基檢查不是替代品。

## 5. 自我覆核與隔離驗收

1. 初裁全部落盤後，固定高風險聯集：`abs(新舊)>2s`、conf≤.65、zero 翻轉、ASR 洞、首次／重引、打結、短導言、非停頓落點、所有未改動段抽樣；另掃全表加入漏項。**此高風險聯集不能取代 §4A 的後半全量補強稽核。**
2. root 自我覆核必須重看原字流、原音停頓及前／本／後段，不接受初裁 note 作結論。每筆 `accept/replace/note_fix` 逐段 checkpoint；replace 同步修完整工作表並重驗鏈。
3. 先在 `/tmp` sandbox 套用，驗：範圍恰好、confirmed/reviewed/pid/text 不變、其他講次不變、start 單調、無負長度、零寬一致、末段 duration、三次套用第 2/3 次 0 變更。
4. 人工 golden 擋住鏈修復時保留人工值並記例外，不為全綠改 golden。
5. sandbox 全過才對 SoT dry-run→apply，再跑兩次冪等與同一套保護稽核；SoT 必須與已驗 sandbox 一致。

## 6. 交付與完成定義

- 每個指定段都有獨立原音／字級／停頓證據，無「整批同規則所以跳过」的段落。
- 工作表、正式表、review、structural、sandbox、earcheck 與總進度齊備；所有弱證據與殘餘指標逐段解釋。
- `confirmed`／`reviewed` 未代勾；最新人工版及其他使用者檔案未變。
- 依 repo 流程跑 pid 檢查、鎖版 venv ebook rebuild 與相關測試；`reviewed=false` 時不注入公開 ebook 是正常閘門。
- 只宣稱「agent 逐段音頻對齊候選完成」，不宣稱使用者人耳校準完成。
