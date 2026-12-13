# 《楞嚴經》L11 r5 人工試聽與殘餘清單

## 狀態與量化結果

- L11 可調 **117/117 段**完成全講 56 個重疊切片、逐段裁決、root 自我覆核與後半 59 段補強；confirmed [0][111][114] 全數凍結。
- **117 個 start 全部保留、0 個改變**；只更新時基證據與信心 metadata。29 個 local-offset 段降為 `interp`。
- 自動旗標的 5 個晚切全部證明是**前段重複文字假陽性**；人工重定 own_first 後，晚切 <−0.3s 為 **0 段**。實體停頓支持 95/117 不變。
- 正式套用第 1 次 117 段 metadata 變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`d6f95308777b88c04854fca6faa6b1ab99d1d48838e73d12664dc96f0c9843e7`，與 sandbox byte-identical。
- 鏈、單調、負長度、短胖 span、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L11 reviewed=false 未代勾**。

## 五個不可誤改的案例

- **[5] 92.721**：下@91.82 是前段「了一下」；本段「下一段」自第二個下@93.58 起。
- **[36] 686.260**：結@685.43 是前段「叫解本際」；本段重引自第二個結@686.27 起。
- **[46] 814.094**：既@812.28 是前段「虛空寂然」；本段霽（ASR 季）@814.30。
- **[62] 1062.593**：复@1061.80 是前段「反復開合」；本段佛告自佛@1063.04 起。
- **[81] 1275.200**：阿@1272.54 是前段「佛問阿難」；本段「阿難言」自第二個阿@1275.42 起。

## 工具殘餘裁定

- `span_audit`：110 span_ok、2 skip_ok、2 tiny、**1 span_bad、5 unknown**。[96] span_bad 是主 dump 前段重文；unknown [51][57][74][79][89] 為短經句或重引，未 auto-fix。
- metric 晚切 [2][36][43][46][62] 的 clip lead 全為正值；不能據主 dump 重文改值。
- `milli_audit` 鏈破口 0；[30][33][44][51][58][83][93][106] no-evidence 為短導言／短經句，[106] 是短 READ，不是 zero。
- **[114] confirmed zero** 與 [106] 短 READ 不同，已分開保護。
- `pin_check`：verbatim-verifiable 26、pinned 0、lead-in 26、**bleed 0**。
- 20 組重疊個別時間離群只作限制；合成 END 不作 contact 真值。

## 證據文件

- `lengyanjing_L11_adjudication_r5.json`、`lengyanjing_L11_review_r5.json`、`lengyanjing_L11_second_half_audit_r5.json`
- `lengyanjing_L11_structural_r5.json`、`lengyanjing_L11_sandbox_r5.json`
- `span_audit_lengyanjing_L11_r5.json`、`lengyanjing_L11_milli_r5.json`、`lengyanjing_L11_batch_r5.json`、`lengyanjing_L11_metric_r5.json`、`lengyanjing_L11_pin_only_r5.log`
