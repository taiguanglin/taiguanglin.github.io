# 《楞嚴經》L8 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L8[6]–[103] 共 **95/95 個可調段**完成全講 59 個重疊切片時基複核、逐段裁決、root 自我覆核與後半[56]–[103] 48 段補強；confirmed [0]–[5]、[36][38][40][104] 全數凍結。
- **4 個 start 修正**：[15] 199.201→198.820、[34] 486.498→485.900、[58] 918.304→917.620、[62] 1049.733→1049.014；其餘 91 個 start 保留。[18] 的局部 offset 為假警報，原 277.490 正確。
- 正式套用第 1 次 95 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`5460d206ade667ce50003015fc66b612c9b7f0a7b39b7fdf1a690ef289c190c1`，與 sandbox byte-identical。
- 晚切 <−0.3s **5 段 → 0 段**；lead 中位數 +0.330→+0.370s。實體停頓支持 79→77，減少的三段是舊停頓吞首字，另有 [62] 改選正確 strict。鏈、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L8 reviewed=false 未代勾**。

## 試聽重點

- [15] 198.820：切片「像」@198.88 早於 strict 199.046，不能切在「像／孔」之間。
- [34] 485.900：保留「無相則無」首個無 @485.95；舊停頓落在首字後。
- [58] 917.620：保留「後來」的後 @917.68；舊停頓同樣晚於段首。
- [62] 1049.014：改選 strict 1048.689167–1049.269687，保留「他說完之後」完整段頭。
- 17 個 local-offset 段及 [15][34][58] contact 共 20 個 `interp` 段，請依裁決表耳核；18 組重疊時基離群只作限制，不用合成 END。

## 工具殘餘裁定

- `span_audit`：90 span_ok、9 skip_ok、**2 span_bad、4 unknown**。
  - [55] span_bad：主 dump 命中後段／重引，切片 own_first 與現值所有權一致，不據此改時。
  - **[104] 是 confirmed zero**，start=end=1766.343；工具標 COMM 零寬但人工已確認，agent 不得解除或重錨。
  - unknown [18][21][30][81]：重引、同音或局部改述，已由切片複核。
- metric 晚切 [9][33][35][56] 的 clip lead 分別 +0.499／+0.220／+0.058／+0.234s，全為主 dump 重文假陽性。
- `milli_audit` 鏈破口 0；`pin_check` pinned 1、lead-in 27、**bleed 0**。

## 證據文件

- `lengyanjing_L8_adjudication_r4.json`、`lengyanjing_L8_review_r4.json`、`lengyanjing_L8_second_half_audit_r4.json`
- `lengyanjing_L8_structural_r4.json`、`lengyanjing_L8_sandbox_r4.json`
- `span_audit_lengyanjing_L8_r4.json`、`lengyanjing_L8_milli_r4.json`、`lengyanjing_L8_batch_r4.md`、`lengyanjing_L8_metric_r4.json`、`lengyanjing_L8_pin_only_r4.log`
