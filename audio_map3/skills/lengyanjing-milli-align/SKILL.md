---
name: lengyanjing-milli-align
description: >-
  《楞嚴經》專用「段落↔音檔」毫秒級對齊 skill。依 L1、L2 全講及 L3 前半人工
  confirmed golden 校准：逐一重查原音與字級流，先合併近鄰實體停頓，再判內容轉場；
  禁止把 contact 一律落到前段末字 END、只看 own_first 前最後停頓或整批固定減秒。
  用於 audio_map3/lengyanjing.json 的段落校時、zero/READ 覆核與後續講次對齊。
---

# 楞嚴經專用毫秒級段落對齊

本 skill 優先於 `../milli-align/SKILL.md` 的通用 contact／最後停頓規則；通用工具、ASR 洞與保護流程仍適用。人工差異數據與案例見 [`GOLDEN_ANALYSIS.md`](GOLDEN_ANALYSIS.md)，跨 session 與逐段 checkpoint 見 `../audio-boundary-review/SKILL.md`。

## 1. 人工 golden 與施工範圍

1. 開始前 `git fetch origin main`，核對本地／遠端與工作樹；不得以舊裁決表覆蓋較新人工版。先快照 SoT 並記 SHA-256。
2. 2026-12-09 基準 `237c244`：L1 99/99、L2 80/80 confirmed 且 reviewed=true；L3[0]–[50] confirmed。這些段的 `pid/text/start/end/conf/method/confirmed/zero` 及講層 `reviewed` 全凍結。之後若有新版，以新版為準。
3. **confirmed 段尾也是鐵錨**：調整下一個未確認段 start 會改前一 confirmed 段 end 時，該邊界不可動。此段仍可核 own_first、zero 與右邊界，note 明記左邊界受保護。
4. 只動指定的未確認段；其他講次與非目標段 canonical JSON byte-identical。agent 永不代勾 `confirmed`／`reviewed`。
5. `method=ngram` 可能只是 UI 存回格式，不能据它推斷證據或演算法。
6. **全程不啟用 subagent**：root 逐段初裁＋另一輪原始證據自我覆核，並記 `review_mode=root_only_recheck_not_independent_reviewer`，不得冒充獨立 reviewer。

### 1A. 全系列順序與新 session 接手

1. 依各講 `audio` 檔名解析日期，**日期升冪、同日期再依講次數字升冪**；講內依 `paragraphs[]` 索引逐一處理，不跳講、不跳段、不由最新日期倒做。使用者人工 confirmed 段只保護與對帳，不重裁。
2. 總進度固定為 `tool/jiangjing_para_map/reports/lengyanjing_audio_boundary_progress.json`；當講完整累積工作表為 `lengyanjing_L<N>_adjudication_rN_work.json`。每段 commit 後立即更新 `current_lecture/current_audio/next_i/completed_indices/completed_lectures/pending_lectures/baseline/evidence/work_table/final_table`、兩份 SHA 與 `readback_valid`。
3. 每講依序完成：逐段初裁 → root 高風險覆核 → 正式表 → structural／sandbox／earcheck → SoT 三次冪等套用。全部齊備才把該講列入 `completed_lectures`，再初始化下一個日期的講次；舊 rN 與 `lecture_history` 永不覆寫。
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

## 3. 每段逐一音頻對齊（不可跳段或整批套公式）

依段落索引順序，對每個未確認段執行：

1. **前段尾**：找前段主句與短收尾句的實際字流，記最後內容字精確 END；同時標出短收尾句的開頭，不能只記整段最後一字。
2. **本段 own_first**：以本段語義開頭第一次實際宣讀為準，需 6–12 字上下文。SUTRA 首次獨立宣讀與 COMM 白話／行內重引分列；不得取前段同字、第二遍重引或離舊值最近的字。
3. **R／zero 雙向驗**：本段位置有實念 R 才 READ；無 R 才 `zero:true`。短念、殘頭、下段重引都須判所有權，不能只沿舊旗。
4. **建立完整停頓候選**：至少掃 `own_first−12s … own_first+0.3s`，並涵蓋前段短收尾句之前及舊 start 前後。列出 strict/soft 全部候選，不得只列「own_first 前最後一個」。
5. **先合併停頓碎片**：同門檻相鄰事件間隔 **≤0.10s** 先合併，再量長度與取位。strict/soft 可互補證明，但不得把不同門檻的事件無條件疊成超長停頓。
6. **選內容轉場**：前段主體在左、本段話題在右才是轉場。前段短收尾句可以作下段聽覺 lead-in；不能只因收尾句印字屬前段就否決它前面的停頓。
7. **否決錯候選，而非自動退 contact**：切在詞中、經文主句中、長篇前段材料續講或 ASR 假隙者淘汰，繼續比較其他較早／較晚實停。若被吞文字其實是本段開頭，先修 own_first。**L3 r3 覆核反例：[75] 早停切「途｜中」、[91] 切「出｜去」、[92] 拆「一個人出去了」，三者都必須撤回前移並取前段末字 END；「有更早實停」絕不等於「可以切詞組」。**
8. **取位**：已選停頓後才比較候選位置。通用 `.374/.560/.650/.780 × gap` 只作起點；長停另看 .65–.85，短停看停頓末−0.1s。人工值離散，禁止固定係數或全域 ±0.1／−1.3s。
9. **contact 是最後退路**：只有完整候選掃完、strict/soft 都沒有可用實停，才取前段末內容字精確 END。若停頓邊緣與自然語句起點略有偏移，須記實停與字級證據，不得為遷就公式腰斬詞語。
10. **打結逐例判**：第一遍若已開啟本段話題，邊界取第一遍前的轉場停頓；若只是前段口吃，才取完整後遍。不得一律丟棄不完整第一遍（L3[26] 人工反例）。
11. **立即 checkpoint**：每段寫 `i/pid/start/zero/conf/method/note/old_start`，note 必含前段主尾與短收尾、own_first、合併後停頓、其他候選淘汰、R 所有權、舊值差與限制。原子寫工作表＋總進度並讀回後才做下一段。

## 4. 楞嚴經專用判讀重點

- **長篇文言與人名**：同音錯字可用拼音與後續語義，但 conf 降至 .70–.85；不得因 ASR 無字就 zero。
- **經文→講解**：SUTRA 取首次宣讀，COMM 取自己的白話或印字行內重引。兩者時間必須在 note 分開。
- **短導言**：如「下一句」只有約 1s，仍是 READ；不能因短就 zero。其右邊界常需與後段經文一起裁。
- **語序／插講**：依原音順序切，不能製造負 span；短收尾可作 lead-in 不等於可吞前段長篇主句。
- **長咒／ASR 失效**：以原音、切片文字、實停與語速為限，弱證據 conf≤.65 並列耳核；不灌高 conf。
- **結尾**：末 READ `end=duration`，最後收場也要逐字核，不得只沿用舊 start。

## 5. 自我覆核與隔離驗收

1. 初裁全部落盤後，固定高風險聯集：`abs(新舊)>2s`、conf≤.65、zero 翻轉、ASR 洞、首次／重引、打結、短導言、非停頓落點、所有未改動段抽樣；另掃全表加入漏項。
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
