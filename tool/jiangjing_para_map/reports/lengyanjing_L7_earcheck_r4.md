# 《楞嚴經》L7 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L7[3]–[117] 共 **115/115 個可調段**完成全講 69 個重疊切片時基複核、逐段裁決、root 自我覆核與後半[60]–[117] 58 段補強；[0]–[2] confirmed zero 未動。
- **4 個 start 修正**：[31] 518.091→517.165、[45] 693.479→692.590、[51] 796.822→796.055、[60] 953.589→952.650；其餘 111 個 start 保留。
- 正式套用第 1 次 115 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`c92b26b474037024f2c5366fbdc25c05fb52b626f18e6ce28aac0717aea6ab88`，與 sandbox byte-identical。
- `lead=clip_own_first−start`：晚切 <−0.3s **4 段 → 0 段**；lead 中位數 **+0.339s**。
- 實體停頓支持 104→102，減少的 [45][60] 都是舊停頓落在本段首字之後；不能為支持率吞字。鏈、單調、負長度、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L7 reviewed=false 未代勾**。

## 四個修正與交錯段

- **[31] 517.165**：切片「那」@517.49 早於 strict 517.798；改採前段「現象」與本段「那」之間的較早 soft 516.919875–517.358396。
- **[45] 692.590（interp）**：切片「在」@692.64 早於 strict 692.719；取前段啊與本段在的接觸估計。
- **[51] 796.055**：切片「因為」@796.18/796.36；舊值已過「因」，改取 strict 795.863167–796.206250。
- **[60] 952.650（interp）**：舊值吞「若多體者」的多 @952.75；前段短導言「如果說」與「多」接觸，不能切到後面。
- **[24] 405.740–406.820 短胖 span**：只涵蓋「若有體者」開頭，後續經文與 [25] 白話交錯；首字與內容所有權正確，屬半讀／交錯，不是吞段，請試聽確認但不為指標硬拉長。

## 工具殘餘裁定

- `span_audit`：109 span_ok、3 skip_ok、**1 span_bad、5 unknown**。
  - [4] span_bad：主 dump 把段頭往前配到講首導言附近的 27.08；本段經文首次獨立宣讀與現值 31.835 不因此改動。
  - unknown [18][24][26][40][41]：重引、同音或交錯段；切片內容所有權已核，不以 unknown 自動改時。
- `milli_audit`：鏈破口 0；no-evidence 只有短導言 [59][62]。其中 [59]「如果說多體的話」與 [60] 經文交錯，已分列，不設 zero。
- batch [94]「引文瘦」是長經句慢讀，不是錯位；無 auto-fix。
- **metric 晚切 0 段**；`pin_check`：verbatim-verifiable 28、pinned 1、lead-in 27、**bleed 0**。
- 29 個 local-offset 段及 [45][60] 接觸估計共 31 個 `interp` 段，需按裁決表耳核；重疊報告有 17 組個別字時間離群 >0.3s，合成 END 不作 contact 真值。

## 證據文件

- `lengyanjing_L7_adjudication_r4.json`、`lengyanjing_L7_review_r4.json`、`lengyanjing_L7_second_half_audit_r4.json`
- `lengyanjing_L7_structural_r4.json`、`lengyanjing_L7_sandbox_r4.json`
- `span_audit_lengyanjing_L7_r4.json`、`lengyanjing_L7_milli_r4.json`、`lengyanjing_L7_batch_r4.json`、`lengyanjing_L7_metric_r4.json`、`lengyanjing_L7_pin_only_r4.log`
