# 《楞嚴經》L10 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L10[2]–[114] 共 **113/113 個可調段**完成全講 60 個重疊切片時基複核、逐段裁決、root 自我覆核與後半[58]–[114] 57 段補強；[0]–[1] confirmed zero 未動。
- **9 個 start 修正**：[12][70][81][86][87][90][92][113][114]；其餘 104 個 start 保留。
- 正式套用第 1 次 113 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`0e46bce6701ac8dd1b54506dc0fcf699b1a766952ec1d88a9533cbdb6f63292c`，與 sandbox byte-identical。
- 晚切 <−0.3s **9 段 → 0 段**；lead 中位數 +0.483→+0.530s；實體停頓支持 **76/113 → 82/113**。
- 鏈、單調、負長度、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L10 reviewed=false 未代勾**。

## 試聽重點

- **[86] 1273.450（interp）**：「如」@1273.60 前無可用實停，取前段嗯與如的接觸估計。
- **[113] 1744.874／[114] 1790.459**：分別保留「那麼在第一段」與收場「那麼好了」，不再切掉首字「那」。
- **[111]/[112]（各 conf 0.75）**：補充 1695–1735、1710–1750 兩切片確認 WiFi 比喻與展示心的功用文字，但均回報 `timestamp/text count mismatch`，字級時間全部 `nan`；故保留 r3 contact 1711.340／1727.540，**不以 nan 重錨**。
- 29 個 local-offset 段、[86] contact 及 [111]/[112] 共 32 個 `interp` 段需耳核；3 組重疊共同文字不足、20 組個別時間離群，合成 END 不作真值。
- **[55] 短胖 span**：只涵蓋「我實眼觀」開頭，後續經文與 [56] 白話交錯；不是吞段，請試聽但不為指標硬拉長。

## 工具殘餘裁定

- `span_audit`：104 span_ok、2 skip_ok、**1 span_bad、8 unknown**。
  - [39] span_bad：主 dump 命中前段重文；本輪 clip 錨點與現值所有權一致，不據此改時。
  - unknown [3][8][11][32][55][88][89][114]：首次宣讀、交錯、短導言或收場改述，均有切片或實停證據。
- metric 晚切 [18][29][37][52][110] 的 clip lead 全為正值（+0.213 至 +1.190s），判定主 dump 重文假陽性。
- **batch [56] auto-fix 987.19 與 pin bleed 不採用**：clip own_first=987.590，現值 987.410 的 lead=+0.180，未切字。
- `milli_audit` 鏈破口 0；短導言／交錯 no-evidence 已逐段解釋。
- `pin_check`：verbatim-verifiable 21、pinned 2、lead-in 18、bleed 1（即上述 [56] 假象）。

## 證據文件

- `lengyanjing_L10_adjudication_r4.json`、`lengyanjing_L10_review_r4.json`、`lengyanjing_L10_second_half_audit_r4.json`
- `lengyanjing_L10_structural_r4.json`、`lengyanjing_L10_sandbox_r4.json`
- `span_audit_lengyanjing_L10_r4.json`、`lengyanjing_L10_milli_r4.json`、`lengyanjing_L10_batch_r4.json`、`lengyanjing_L10_metric_r4.json`、`lengyanjing_L10_pin_only_r4.log`
- `/tmp/lengyanjing_L10_r4_clip_111_112.txt`（可重建的 nan 時間限制證據）
