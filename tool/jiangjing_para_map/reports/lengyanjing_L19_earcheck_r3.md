# 《楞嚴經》L19 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L19[7]–[113] 共 **107/107 個可調段**完成全講 65 個重疊切片、逐段裁決、root 自我覆核與後半[60]–[113] 54 段補強；[0]–[6]、[114] confirmed 全數凍結。
- **50 個 start 修正**；57 個保留。沒有倒序，也沒有舊 note 缺欄位造成的額外晚切。
- 晚切 <−0.3s **50 段 → 0 段**；lead 中位數 0→+0.200s；實體停頓支持 **55/107 → 91/107**。
- 正式套用第 1 次 107 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`c1776358cc4caea2ff7c1d1748cc28e9a8ec81e5884ea8135a647e129040082d`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L19 reviewed=false 未代勾**。

## 試聽與殘餘裁定

- 19 個只有文字／舊邊界段降為 `interp`、conf≤0.75；其餘 local/contact 段共 33 個 `interp`，需耳核。
- 負 lead 只剩 [21] −0.020、[22] −0.010、[42] −0.060s，未為全零硬改。
- `span_audit`：84 span_ok、8 skip_ok、**7 span_bad、16 unknown**。
  - [10][11][49][50][52][91][108] span_bad 均為主 dump 前段／重引錯配；切片 own_first 與現值所有權一致，未 auto-fix。
  - unknown 是短經句、重引、交錯或改述；不把 no-hit 當 zero。
- metric [54] lead=0、[102] lead=+0.378s，均為重文假陽性；`pin_check` pinned 1、lead-in 26、**bleed 0**。
- batch fuzzy-early [11][28][50][57] 的 clip lead 均為 0 或正值，未採用 auto-fix；鏈破口 0。

## 證據文件

- `lengyanjing_L19_adjudication_r3.json`、`lengyanjing_L19_review_r3.json`、`lengyanjing_L19_second_half_audit_r3.json`
- `lengyanjing_L19_structural_r3.json`、`lengyanjing_L19_sandbox_r3.json`
- `span_audit_lengyanjing_L19_r3.json`、`lengyanjing_L19_milli_r3.json`、`lengyanjing_L19_batch_r3.json`、`lengyanjing_L19_metric_r3.json`、`lengyanjing_L19_pin_only_r3.log`
