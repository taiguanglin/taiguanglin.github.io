# 《六祖壇經》L24 r5 人工試聽清單

- 建立：2026-12-10T21:12:19.943167+08:00
- 範圍：103 個未 confirmed 段；agent 未代勾任何 `confirmed`／`reviewed`。
- 覆核：`root_only_recheck_not_independent_reviewer`（未啟用 sub-agent；這不是獨立 reviewer）。
- 初裁：103/103；r5 root 覆核 103 accept，無需另開修訂輪。
- 保護：r4 的 113 筆中排除章首 confirmed＋zero [0]–[9]；[0]–[9] 與 [44] 均不覆蓋，工作表恰好 103 筆。
- 併段檢查：36 個可調 SUTRA 段，連續可調 SUTRA=0、倒序=0、`no_merge_required`；未改 parser／pid／文字。
- Sandbox r5：PASS；103 段、0 段改動、3 次 SHA 相同、apply2/3=0、structural PASS。

## 高風險殘餘裁定

- [76] 的 50.22 字／秒由 1105–1135 與 1108–1140 雙窗確認是「生與滅對→這也是你們知道的→法身與色身對」的分散宣讀，不是漏切。
- [46] [64] [66] [74] 同樣是整段長文字速率假象，後續對法由白話與重引攜帶；7 筆 metric 離群均為前段命中或合理引子。
- `span_bad` 段：[23] [54] [72] [73] [74] [75] [76] [77]，請配合裁決表優先聽。

## 低信心段

| 段 | start | conf | 必聽原因 |
|---:|---:|---:|---|
| [45] | 537.720 | 0.65 | 最高優先人工試聽confirmed[44]與[45]，使用者解除/修正保護後再以534.549重裁，root自我覆核不代勾。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [71] | 1027.751 | 0.72 | 段首ASR失真很重，主要依位置、後續語義與實停，conf≤0.75及SUTRA→COMM插講列高風險覆核與耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [74] | 1091.430 | 0.72 | 開頭ASR掉字／誤轉，conf≤0.75、contact及未標零寬→READ列高風險覆核與耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [76] | 1122.344 | 0.60 | 切片多窗字級時間互差約0.1–0.3s，只信其文字與順序，邊界以實停為準；conf≤0.65、>2s、未標零寬→READ與插講列高風險覆核及耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [77] | 1123.260 | 0.50 | 主dump掉字且切片兩窗接點互差0.20s，contact僅為目前最佳估計，conf≤0.65、>2s及SUTRA→COMM插講列高風險覆核與最高優先耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [86] | 1376.951 | 0.72 | 若／惡、全／群、相／項、即／繼、邪見／實踐同音，conf≤0.75、>2s改動與SUTRA首次宣讀列高風險覆核及耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [90] | 1440.580 | 0.75 | 執空之人有謗經ASR失真重，依位置、上下文與contact，conf≤0.75、>2s改動列高風險覆核及耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [93] | 1486.356 | 0.72 | 又云／六五、道／到、文字／完資同音，conf≤0.75、>2s改動與SUTRA首次宣讀列高風險覆核及耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [100] | 1631.199 | 0.72 | 若著相於外ASR失真重，conf≤0.75與SUTRA首次宣讀列高風險覆核及耳核。；r5以目前pid/text、原字流與strict/soft實停重核，維持。 |

## 指標殘餘（已逐項裁定）

- `liuzutanjing_L24_metric_residuals_r5.json`：7 筆 metric 離群＋10 筆 batch 嫌疑。
- `liuzutanjing_L24_span_residuals_r5.json`：8 `span_bad`、10 `unknown`；全部保存原始命中與駁回理由。
- `liuzutanjing_L24_pin_residuals_r5.json`：3 pinned、26 lead-in，`bleed=0`。

## 結構與保護結果

- `READ=103`、head-zero=11；負長度=0、start 倒序=0、鏈破口=0、未標零寬=0、末 READ `end=1871.610=duration`。
- `confirmed/reviewed` 未改；L1–L23、L26–L27 最新人工／agent 完成狀態與所有非目標講次保持不變。
- 無 zero↔READ 翻轉、無 `preserve_end`。
- `span` 本講：`span_ok 85`、`span_bad 8`、`unknown 10`、`skip_ok 11`。
- `pin` 本講：verbatim 29、pinned 3、lead-in 26、`bleed 0`。

## 人工操作提醒

完成試聽後，請由使用者在 `/audio_map3/` UI 自行確認段落及本講 `reviewed`；agent 不代勾。未標 reviewed 前，公開 ebook 不注入本講屬正常閘門。
