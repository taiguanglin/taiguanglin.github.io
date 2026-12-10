# 《六祖壇經》L23 r4 人工試聽清單

- 建立：2026-12-10T18:25:55.745116+08:00
- 範圍：110 個未 confirmed 段；agent 未代勾任何 `confirmed`／`reviewed`。
- 覆核：`root_only_recheck_not_independent_reviewer`（未啟用 sub-agent；這不是獨立 reviewer）。
- 初裁：110/110；r4 root 覆核 110 accept，無需另開修訂輪。
- 保護：r3 的 111 筆中排除目前已 confirmed＋zero 的 [95]；[53]–[62] 與 [95] 均不覆蓋，工作表恰好 110 筆。
- 併段檢查：39 個可調 SUTRA 段，連續可調 SUTRA=0、倒序=0、`no_merge_required`；未改 parser／pid／文字。
- Sandbox r4：PASS；110 段、0 段改動、3 次 SHA 相同、apply2/3=0、structural PASS。

## 高風險殘餘裁定

- [41] 的 13.11 字／秒由 818–832 原切片確認是完整快速宣讀，非漏切；[42] 白話從 827.23 起。
- 9 筆 metric 離群均為前段命中或合理引子；4 筆 batch 嫌疑均保留原值，無需改時間。
- `span_bad` 段：[25] [32] [101] [103] [117] [118]，請配合裁決表優先聽。

## 低信心段

| 段 | start | conf | 必聽原因 |
|---:|---:|---:|---|
| [15] | 209.535 | 0.75 | 長洞切片只用文字，跨窗時間戳不單獨作真值，conf=0.75，列最高優先耳核與高風險覆核。；r4以目前pid/text、原字流與strict/soft實停重核，維持。 |
| [117] | 2249.940 | 0.75 | own_first只能靠切片文字，時間由實體停頓決定，conf=0.75，>2s改動及長洞列最高優先耳核與高風險覆核。；r4以目前pid/text、原字流與strict/soft實停重核，維持。 |

## 指標殘餘（已逐項裁定）

- `liuzutanjing_L23_metric_residuals_r4.json`：9 筆 metric 離群＋4 筆 batch 嫌疑。
- `liuzutanjing_L23_span_residuals_r4.json`：6 `span_bad`、30 `unknown`；全部保存原始命中與駁回理由。
- `liuzutanjing_L23_pin_residuals_r4.json`：18 筆 lead-in，`bleed=0`。

## 結構與保護結果

- `READ=110`、head-zero=18；負長度=0、start 倒序=0、鏈破口=0、未標零寬=0、末 READ `end=2536.692=duration`。
- `confirmed/reviewed` 未改；L1–L22、L26–L27 最新人工／agent 完成狀態與所有非目標講次保持不變。
- 無 zero↔READ 翻轉、無 `preserve_end`。
- `span` 本講：`span_ok 74`、`span_bad 6`、`unknown 30`、`skip_ok 18`。
- `pin` 本講：verbatim 18、pinned 0、lead-in 18、`bleed 0`。

## 人工操作提醒

完成試聽後，請由使用者在 `/audio_map3/` UI 自行確認段落及本講 `reviewed`；agent 不代勾。未標 reviewed 前，公開 ebook 不注入本講屬正常閘門。
