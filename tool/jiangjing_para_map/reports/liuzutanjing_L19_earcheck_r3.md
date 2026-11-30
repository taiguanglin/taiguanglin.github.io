# 《六祖壇經》第 19 期 r3 初裁與驗證耳核清單

> 本檔由 root 依已落地的初裁表與實際驗證輸出整理；初裁 agent 兩次在寫 earcheck 前中止，因此不再等待其回覆。
> **尚未經獨立 reviewer，未套 SoT，未代勾 confirmed/reviewed；本檔不是人耳完成證明。**

## 1. 覆蓋與保護

- SoT 108 段：[0]–[9] 共 10 個 confirmed zero 完全未觸碰；[10]–[107] **98/98** 未 confirmed 段全部有裁決與證據 note。
- start 改動 **95 段**；未改 [10][41][71]。`zero` 類別翻轉 **1 段：[40] READ→zero@486.860**。
- confirmed/reviewed 未改；pid/text 全 108 段不變；L17 未提交成果、L18 及所有其他講次 canonical JSON 均與 baseline 相同。
- baseline [19].end=217.350 → [20].start=218.476 的 **1.126s 留縫**已重裁；最終 [20]=219.230，鏈無破口。

## 2. 改動分布與高風險

- Δ 中位 **+0.857s**；前移 17／後移 78（未計 3 個未改）。
- abs(Δ)>0.3s 77、>1s 39、>2s 18、>5s 12、>10s 4。
- 最大後移：[18] **+59.076s**；其次 [17] +50.029s、[16] +34.953s、[19] +30.010s。最大前移：[29] **−8.644s**。
- >2s 段：**[11][12][16][17][18][19][27][29][34][44][52][59][61][62][80][90][91][95]**。
- conf≤0.65 共 7 段：**[11][12][13][14][18][19][65]**；其餘 0.70／0.75 段也不能視為人工 confirmed。
- 全部 98 筆 note 都有前段尾、own_first、strict/soft、淘汰理由、舊值差及 zero 雙向證據；不是僅改 conf 或 method。

## 3. zero 與重引

- [40] 無獨立首次宣讀；「西天般若多羅讖」由 [41] COMM 以同句開頭並立即解釋，R 所有權屬 [41]，故 [40] READ→zero，不可因短念／高字率搶配給前段。
- 其餘 97 個 READ 段均逐段核對本段 pid/text、首次宣讀位置與前後段語義；不得只憑附近存在同句就配給本段。
- SUTRA 首次宣讀與 COMM 白話開頭分列；最新 L6[48]、L7[76] 人工反例是本輪必查規則。

## 4. ASR 洞與切片

- **13.965–46.000s**：0–40／14–54 等窗恢復導言尾與行思禪師首次宣讀；[11][12][13] 仍保持低 conf。
- **179.745–206.250s**：多窗恢復「當然不同／其他大家隨意／這裡在問」順序；[18][19] 不以單窗字尾冒充精確值。
- **1059.590–1080.880s**：雙窗恢復公案尾與「我們接著往下看」；[65] 選與白話頭相連的實停，保持低 conf。
- 切片文字與邊界取位分開；片窗字時互斥時不混用，strict/soft 以實際音檔為準。

## 5. 隔離與結構驗證

- `VERDICT: PASS — L19 sandbox entries=98 changed=95 idempotent=3/3 structural=PASS`。
- 最終 READ **97**／zero flag **11**；負長度 0、start 倒序 0、READ 鏈破口 0。
- 末 READ [107].end=**1703.033=duration**；三次 apply 雜湊完全相同。
- 表 SHA-256：`68649270534633e0ce97d4d9fbd8abbf1edf54f8f3c6066c16adcf31c9af35a3`（初裁原表，尚未併入 reviewer）。

## 6. metric／span／pin 殘餘

- metric 覆蓋由 44→48；±0.3s **12/44→31/48**，±0.7s **19/44→37/48**。覆蓋增加不代表未覆蓋段正確。
- span_audit：合格 **86/108**；`span_bad` **[11][12][13][106]**，另有 18 個 unknown。這些是 reviewer 必查，不得為比例改點。
- pin：verbatim-verifiable 23，pinned 13、lead-in 9、**bleed=1**：**[24]**（start=267.460，d=−0.16s）。須判定是真吞字還是重引／工具誤命中。
- [40] 的 zero 使 skip_ok=11；不得為追求舊 zero 數而改回 READ。

## 7. 獨立 reviewer 必查順序

1. [40] zero 所有權、[24] pin bleed、[11][12][13][106] span_bad。
2. 7 個低 conf 段與三組 ASR 洞，特別是 [18][19][65] 的多窗時基。
3. 全部 18 個 >2s 改動，先查 [16][17][18][19] 的整組前 200 秒重錨，再查 [29][90][91] 的大前移。
4. 其餘段做公式、單調、極短胖 span、SUTRA 首次宣讀 vs COMM 白話開頭掃描；不可只背書現有 start。

主要輸入：`/tmp/liuzutanjing_L19_adjudication_r3.json`、`/tmp/l19_r3_sandbox/summary.json`、`/tmp/liuzutanjing_L19_span_r3.txt`、`/tmp/liuzutanjing_L19_pin_r3.txt`、`/tmp/liuzutanjing_L19_clip_probe_holes_r3.txt`。

## 8. 獨立 reviewer 合併結果（最終版）

- 共 **34 筆：28 accept／6 replace／4 note_fix**；6 個 replace 全為未 confirmed 段，沒有 confirmed 保護例外。
- 最終替換：[20]=**217.990**、[21]=**220.056**、[22]=**232.308**、[23]=**265.590**、[24]=**266.960**、[30]=**366.910**。這些修正補回被主 dump 漂移吞掉的「師曰汝曾／你以前／聖諦在／落何階級／有不少」。
- [40] zero 所有權維持；span_bad [11][12][13][106] 均證明是長洞或鄰段假命中，沒有為指標改界。
- note_fix [26][46][68][71] 已合併：分別修正漏列「令」、前段「高／了」字數與字時、「惑」的雙重錯配，以及「啊／策」重複錯配；start 不變。
- 30 條實停公式全數重算相符；[25] 的 1.440 秒／23 字是交錯半讀，非錯位。

### 最終驗證

- 合併後 sandbox：**98/98、95 改動、3/3 冪等、結構 PASS**。
- metric ±0.3s **12/44→28/48**、±0.7s **19/44→34/48**。相較初裁 31/48、37/48略降，但 reviewer 的多窗字級證據優先，不能為指標回退吞字修正。
- span 維持 **86/108**；pin 由初裁 bleed=1 修正為 **bleed=0**，pinned 12、lead-in 11、no-hit 85。
- 最終 14 個 |d|>0.7s 殘餘逐筆裁定：[14][19][21][30][61][65][66][91] 是實停 lead-in 或接觸型設計；[22][35][59][80][105] 是前段／鄰段同字或首次宣讀誤命中；[31] 是本段後字誤命中。沒有未解釋離群。

## 9. SoT 正式套用

- 已依最終表正式套用 L19；連續三次 SoT SHA-256 皆為 `7f2570f1204b1eea7ba77bc4c7dd61c1a11232169e97eb3dbd5a273f80a486dd`，第 2、3 次 **0 段變更**。
- `audit_alignment --require-clean`：**defects=0、protection_errors=0、new_defects=0**；L1–L18 與 L20–L27 canonical 全部保持，confirmed/reviewed 未改。SoT 與最終 sandbox byte-identical。
- 全系列 pin_check 的 bleed 仍為 0；L19 初裁的 [24] bleed 已消除。
