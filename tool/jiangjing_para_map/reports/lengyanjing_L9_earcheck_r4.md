# 《楞嚴經》L9 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L9[3]–[107] 共 **105/105 個可調段**完成全講 67 個重疊切片時基複核、逐段裁決、root 自我覆核與後半[55]–[107] 53 段補強；[0]–[2] confirmed zero 未動。
- **53 個 start 修正**；52 個保留。自動提案另有多起局部估計／映射錯配，已在正式表逐段推翻，未整批平移。
- 正式套用第 1 次 105 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`7a4b7d2ba6e420695edafb512de4f31b9896d09648323f466aafcee42afd046e`，與 sandbox byte-identical。
- 晚切 <−0.3s **55 段 → 0 段**；lead 中位數 **−0.520 → +0.339s**。實體停頓支持 **57/105 → 93/105**。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L9 reviewed=false 未代勾**。

## 高風險覆核案例

- **[50] 804.550**：自動提案誤吞前段「未悟的人都能開悟」；改為前段悟與本段下 @804.63 的 contact。
- **[56] 933.550**：「阿難若」（ASR 他呢我）自他 @933.70 起；不採會吞前段「下一段」的較早停。
- **[64] 1135.090**：正確段頭「所了知性」@1135.17；局部估計 1130.64 是前段觀察的心，改採 strict 1134.937062–1135.243250。
- **[65] 1167.768／[67] 1195.889**：字元映射／局部估計錯配，切片證明舊值正確，未為晚切統計硬改。
- **[73] 1324.490／[74] 1329.400**：分別保留「若分別性」與「這個分別性」，不吞前段「下一句」或經文「隱士」。
- **[75] 1360.016／[76] 1365.909**：SUTRA「塵非常住」與 COMM「這個塵呢不是」分列，避免把前段「此心則同」錯配給 COMM。
- **[95]/[96]**：短導言「佛接著說」與 SUTRA 不可共用 1790.593；[96] 改為 **1792.480**，於「世間」@1792.68 前接觸。
- 15 個 local-offset 段及 6 個 contact／弱估計段共 21 個 `interp`，需逐段耳核；2 組重疊共同文字不足、20 組個別時間離群，合成 END 不作真值。

## 工具殘餘裁定

- `span_audit`：90 span_ok、3 skip_ok、**3 span_bad、12 unknown**。
  - **[65][66][67] span_bad**：主 dump 1169.860→1200.010 約 30s ASR 洞；切片恢復「如汝今者…」與「縱滅一切見聞覺知…」，不是無音訊，也不能用洞前錯字當段頭。
  - unknown 多為首次宣讀／重引、短導言與局部時基偏差；[107] 收場已用切片與 strict 2014.775625–2015.500625 確認。
- metric 晚切 [26][28] 的 clip lead 為 +1.446／+0.341s，均為主 dump 重文假陽性。
- `milli_audit` 鏈破口 0；`pin_check` verbatim-verifiable 23、pinned 0、lead-in 23、**bleed 0**。

## 證據文件

- `lengyanjing_L9_adjudication_r4.json`、`lengyanjing_L9_review_r4.json`、`lengyanjing_L9_second_half_audit_r4.json`
- `lengyanjing_L9_structural_r4.json`、`lengyanjing_L9_sandbox_r4.json`
- `span_audit_lengyanjing_L9_r4.json`、`lengyanjing_L9_milli_r4.json`、`lengyanjing_L9_batch_r4.json`、`lengyanjing_L9_metric_r4.json`、`lengyanjing_L9_pin_only_r4.log`
