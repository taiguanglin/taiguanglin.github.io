# 《楞嚴經》L21 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L21[6]–[121] 共 **116/116 個可調段**完成全講 68 個重疊切片、逐段裁決、root 自我覆核與後半[64]–[121] 58 段補強；[0]–[5] confirmed zero 未動。
- **7 個 start 修正**：[66][71][91][113][118][120][121]；109 個保留。
- 晚切 <−0.3s **8 段 → 0 段**；lead 中位數 +0.1205→+0.1935s；實體停頓支持 **87/116 → 91/116**。
- 正式套用第 1 次 116 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`08177a48f9c535adb1609929d4b3e239dd99adc53cc9e8ea005ec018328fc034`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L21 reviewed=false 未代勾**。

## 最重要的反例：[8] 不可前移 11 秒

- 自動映射把段頭誤指到重複字 @33.47，形成 −11.45s 假錯位；實際段頭注 @44.70，舊值 44.92 只晚 0.22s，因此 **保留 44.92**，不前移到 31.618。
- 這再次證明：大 delta 必須先查重複內容與所有權，不能先看秒數就改。

## 試聽與殘餘裁定

- [66] 1030.780／[71] 1103.217／[91] 1427.769／[113] 1899.617／[118] 1948.310／[120] 2001.523／[121] 2004.559：皆由切片段頭與實停覆核。
- 21 個只有文字／舊邊界段降為 `interp`、conf≤0.75；其餘 local/contact 段共 34 個 `interp`，需耳核。
- 負 lead 只剩 −0.004 至 −0.27s，未為全零硬改；12 組重疊時間離群只作限制，合成 END 不作真值。
- `span_audit`：81 span_ok、6 skip_ok、**5 span_bad、30 unknown**。
  - [25][29][30][61][67] span_bad 均為主 dump 前段／重引錯配；切片 own_first 與現值所有權一致，未 auto-fix。
  - unknown 是短經句、重引、交錯或改述；不把 no-hit 當 zero。
- metric [105] lead=+0.093、[119] lead=+0.142，均為重文假陽性；`pin_check` pinned 1、lead-in 29、**bleed 0**。
- batch fuzzy-early [30][67] 的 clip lead=0，未採用 auto-fix；鏈破口 0。

## 證據文件

- `lengyanjing_L21_adjudication_r3.json`、`lengyanjing_L21_review_r3.json`、`lengyanjing_L21_second_half_audit_r3.json`
- `lengyanjing_L21_structural_r3.json`、`lengyanjing_L21_sandbox_r3.json`
- `span_audit_lengyanjing_L21_r3.json`、`lengyanjing_L21_milli_r3.json`、`lengyanjing_L21_batch_r3.json`、`lengyanjing_L21_metric_r3.json`、`lengyanjing_L21_pin_only_r3.log`
