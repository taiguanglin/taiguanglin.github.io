# 《楞嚴經》L20 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L20[5]–[115] 共 **111/111 個可調段**完成全講 61 個重疊切片、逐段裁決、root 自我覆核與後半[60]–[115] 56 段補強；[0]–[4] confirmed zero 未動。
- **35 個 start 修正**；76 個保留。晚切 <−0.3s **31 段 → 0 段**；實體停頓支持 **70/111 → 93/111**。
- 正式套用第 1 次 111 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`b3ace067db9c51fe18e3b371acf0757c7a94546eec6ac89e2637db544bcecd54`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L20 reviewed=false 未代勾**。

## 試聽重點

- [23] 393.840：[8] 以外較大邊界修正，保留「如果這個人無緣無故不動目睛」完整段頭。
- 舊 note 漏配：[61] 986.100（是故當知）、[104] 1643.602（阿難譬如有人）、[106] 1691.056（識陰當知），均已由切片補出，不把無欄位當正確。
- 22 個只有文字／舊邊界段降為 `interp`、conf≤0.75；其餘 local/contact 段共 32 個 `interp`，需耳核。
- 多個負 lead 僅 −0.01 至 −0.30s，未為全零硬改；2 組重疊共同文字不足、19 組個別時間離群，合成 END 不作真值。

## 工具殘餘裁定

- `span_audit`：91 span_ok、5 skip_ok、**6 span_bad、14 unknown**。
  - [32][33][34][84][88][89] span_bad 均為主 dump 前段／重引錯配；切片 own_first 與現值所有權一致，未 auto-fix。
  - 其餘 unknown 是短經句、重引、交錯或改述；不把 no-hit 當 zero。
- metric [30] lead=+0.149、[47] lead=0，均為重文假陽性；`pin_check` pinned 4、lead-in 39、**bleed 0**。
- `milli_audit` 鏈破口 0；[22][33][34][88][89] 的 no-evidence 為 ASR 失真／交錯，已逐段解釋。

## 證據文件

- `lengyanjing_L20_adjudication_r3.json`、`lengyanjing_L20_review_r3.json`、`lengyanjing_L20_second_half_audit_r3.json`
- `lengyanjing_L20_structural_r3.json`、`lengyanjing_L20_sandbox_r3.json`
- `span_audit_lengyanjing_L20_r3.json`、`lengyanjing_L20_milli_r3.json`、`lengyanjing_L20_batch_r3.json`、`lengyanjing_L20_metric_r3.json`、`lengyanjing_L20_pin_only_r3.log`
