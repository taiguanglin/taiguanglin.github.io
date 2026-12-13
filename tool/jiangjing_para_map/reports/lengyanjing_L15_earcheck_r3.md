# 《楞嚴經》L15 r3 人工試聽與殘餘清單

## 狀態與量化結果

- L15[5]–[103] 共 **99/99 個可調段**完成全講 57 個重疊切片、逐段裁決、root 自我覆核與後半[54]–[103] 50 段補強；[0]–[4] confirmed zero 未動。
- **29 個 start 修正**；70 個保留。晚切 <−0.3s **27 段 → 0 段**，實體停頓支持 **56/99 → 72/99**。
- 正式套用第 1 次 99 段變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`77b553c47acf8d66aaa0cc287f6ded51bb4cc486f515a191222955e03a9e6430`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L15 reviewed=false 未代勾**。

## 最重要的反例：[71] 不可前移 16 秒

- 自動映射把本段「所以他又給了這個見吾一個定義」誤指到第一個「所以」@1146.03，形成 −16.18s 假錯位。
- 原音字流另有第二個「所以」@1161.65；現值 1162.210 只晚 0.560s。正確修正是 **1161.532**，採 strict 1161.256562–1161.747562，**不是** 1144.958。
- 這段同時證明：不能只看相同字、相似句或最大 delta；先確定內容所有權，再調時間。

## 其他補強與弱證據

- **[95] 1544.446／[100] 1638.426**：舊 note 沒有可解析 own_first，補採切片後確認真晚切，分別保留「阿難白佛」與「為復此見」完整段頭。
- 25 個只有文字／舊邊界段降為 `interp`、conf≤0.75；7 個 local-offset、3 個手動切片覆核與其他 contact 段共 36 個 `interp`，需耳核。
- 多個負 lead 僅 −0.01 至 −0.29s，未超過 0.3s；沒有為了全零硬改這些邊界。
- 2 組重疊共同文字不足、17 組個別時間離群；合成 END 不作 contact 真值。

## 工具殘餘裁定

- `span_audit`：90 span_ok、5 skip_ok、**1 span_bad、8 unknown**。
  - [96] span_bad 是主 dump 後段／重引錯配；本輪切片 own_first 與現值所有權一致，不據此改時。
  - unknown [30][40][41][72][82][83][97][98] 為短導言、重引或改述；不把 no-hit 當 zero。
- metric [58] 的 clip lead=+0.200s，是重文假陽性；`pin_check` pinned 10、lead-in 23、**bleed 0**。
- batch fuzzy-early [97] 的 clip lead=0，未採用 auto-fix；鏈破口 0。

## 證據文件

- `lengyanjing_L15_adjudication_r3.json`、`lengyanjing_L15_review_r3.json`、`lengyanjing_L15_second_half_audit_r3.json`
- `lengyanjing_L15_structural_r3.json`、`lengyanjing_L15_sandbox_r3.json`
- `span_audit_lengyanjing_L15_r3.json`、`lengyanjing_L15_milli_r3.json`、`lengyanjing_L15_batch_r3.json`、`lengyanjing_L15_metric_r3.json`、`lengyanjing_L15_pin_only_r3.log`
