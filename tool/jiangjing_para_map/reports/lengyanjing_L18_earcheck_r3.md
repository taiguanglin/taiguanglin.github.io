# 《楞嚴經》L18 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L18[8]–[121] 共 **114/114 個可調段**完成全講 62 個重疊切片、逐段裁決、root 自我覆核與後半[65]–[121] 57 段補強；[0]–[7] confirmed zero 未動。
- **49 個 start 修正**；65 個保留。自動提案的 5 組倒序／共用邊界與 2 個隱藏晚切均已聯合重裁。
- 晚切 <−0.3s **44 段 → 0 段**；lead 中位數 −0.010→+0.200s；實體停頓支持 **30/114 → 59/114**。
- 正式套用第 1 次 114 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`50145c459551b21d09faab3ca65681099da1a604d09aff4ee5106138479ed126`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L18 reviewed=false 未代勾**。

## 聯合邊界案例

- [87]/[88]：SUTRA 而此圓影 1178.400，COMM 這個圓影 1180.800。
- [96]/[97]：SUTRA 如第二月 1371.360，COMM 這個第二月 1373.920。
- [98]/[99]：SUTRA 何以故 1389.092，COMM 為什麼 1392.068；自動提案的 1389.092 屬 [98]，不是 [99]。
- [103]/[104]：SUTRA 云何名為 1478.300，COMM 從這裡開始 1479.920。
- [105]/[106]：SUTRA 云何名為 1515.100，COMM 閻浮提一般解釋 1517.650。
- 舊 note 漏配：[71] 975.296、[111] 1618.500，已由切片補出，不把無欄位當正確。

## 短段與弱證據

- [85] 0.05s、[86] 3.72s 是經文／白話交錯與快速總結，首字和所有權已核，未為指標硬拉長。
- 19 個只有文字／舊邊界段降為 `interp`、conf≤0.75；其餘 local/contact 段共 40 個 `interp`，需耳核。
- 多個負 lead 僅 −0.01 至 −0.24s，未超過 0.3s，沒有為全零硬改。
- 3 組重疊共同文字不足、13 組個別時間離群；合成 END 不作 contact 真值。

## 工具殘餘裁定

- `span_audit`：96 span_ok、8 skip_ok、**3 span_bad、15 unknown**。
  - [45][87][119] span_bad 均為主 dump 前段／重引錯配；切片 own_first 與現值所有權一致，未 auto-fix。
  - 其餘 unknown 是短經句、重引、交錯或改述；不把 no-hit 當 zero。
- metric [25] lead=+0.548s、[46] 僅 −0.030s，均非真晚切；`pin_check` pinned 1、lead-in 31、**bleed 0**。
- batch [106] fuzzy-early 的 clip lead=+0.130s，[121] early 是收場後句 echo，均未採用 auto-fix；鏈破口 0。

## 證據文件

- `lengyanjing_L18_adjudication_r3.json`、`lengyanjing_L18_review_r3.json`、`lengyanjing_L18_second_half_audit_r3.json`
- `lengyanjing_L18_structural_r3.json`、`lengyanjing_L18_sandbox_r3.json`
- `span_audit_lengyanjing_L18_r3.json`、`lengyanjing_L18_milli_r3.json`、`lengyanjing_L18_batch_r3.json`、`lengyanjing_L18_metric_r3.json`、`lengyanjing_L18_pin_only_r3.log`
