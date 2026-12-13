# 《楞嚴經》L12 r4 人工試聽與殘餘清單

## 狀態與量化結果

- L12[2]–[104] 共 **103/103 個可調段**完成全講 64 個重疊切片、逐段裁決、root 自我覆核與後半[53]–[104] 52 段補強；[0]–[1] confirmed zero 未動。
- **103 個 start 全部保留、0 個改變**；晚切 <−0.3s 本來就是 0，實體停頓支持 84/103 不變。
- 12 個舊 note 無 `@` 的段已用切片補核；[51][52][89] 只有文字／舊錨點者降為 `interp`、conf≤0.75，未補造映射。
- 正式套用第 1 次 103 段 metadata 變更，第 2／3 次皆 **0 段變更**。SoT SHA-256：`384ae955a31e6a5535d42af332b1c285913682010616402606e9e9ba6f0c9148`，與 sandbox byte-identical。
- 鏈、單調、負長度、zero、duration、pid/text、confirmed、reviewed、非目標講次全項通過。**L12 reviewed=false 未代勾**。

## 試聽與殘餘裁定

- **[96] 短胖 span**：經文「佛即豎臂」與 [97] 白話交錯，首字與所有權正確；不是吞段，請試聽但不為指標硬拉長。
- `span_audit`：84 span_ok、2 skip_ok、**3 span_bad、16 unknown**。
  - [79][88][90] span_bad 均為主 dump 前段／重引錯配；本輪切片 own_first 與現值所有權一致，不據此改時。
  - unknown 多為短經句、重引、插講與改述；[51][52][89] 已明確列弱證據，不把 no-hit 當 zero。
- metric 晚切 [9][27] 的 clip lead 為 0.000／+0.162s，均為主 dump 重文假陽性。
- batch [88][91] fuzzy-early 是前段文字／經文插講造成，未 auto-fix。
- `milli_audit` 鏈破口 0、沒有 READ no-evidence；`pin_check` pinned 2、lead-in 18、**bleed 0**。
- 3 組重疊共同文字不足、20 組個別時間離群；合成 END 不作 contact 真值。

## 證據文件

- `lengyanjing_L12_adjudication_r4.json`、`lengyanjing_L12_review_r4.json`、`lengyanjing_L12_second_half_audit_r4.json`
- `lengyanjing_L12_structural_r4.json`、`lengyanjing_L12_sandbox_r4.json`
- `span_audit_lengyanjing_L12_r4.json`、`lengyanjing_L12_milli_r4.json`、`lengyanjing_L12_batch_r4.json`、`lengyanjing_L12_metric_r4.json`、`lengyanjing_L12_pin_only_r4.log`
