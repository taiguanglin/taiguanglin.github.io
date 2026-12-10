# 《六祖壇經》L25 r4 人工試聽與殘餘清單

## 狀態與完成範圍

- review_mode：`root_only_recheck_not_independent_reviewer`；全程未啟用 sub-agent，不能宣稱獨立 reviewer。
- 可調段為 [8]–[127] 共 **120/120**；[0]–[7] confirmed head-zero 全凍結，**未代勾 confirmed／reviewed，L25 仍 reviewed=false**。
- 初裁工作表與正式表已完成；原 root 覆核 120 筆均 accept。之後另做 **後半 [64]–[127] 共 64/64 段補強稽核**，每筆都記「較早完整段頭／現選完整段頭／取捨」：62 accept、**2 replace（107、109）**。
- 合併後 sandbox：120 entries、2 changed、zero flips=0、三次套用 SHA 相同、structural=PASS。正式 apply 1 改 2 段，apply 2／3 均 0 段；SoT 與 sandbox SHA-256 同為 `8cf4fd3f03e172cbed44df82f2dc265ac9c0b221bf6185bab56ecd3281b0368e`。

## 後半段兩筆優先試聽修正

- **[107] 1278.990 → 1280.380（+1.390s）**：1279.320–1280.380 五音節屬前段「傳法救迷情」，不是本段白話；本段完整「我來到中土世界」從 1280.720 起。情 END 至我 onset 無實體停頓，取前段情 END contact。舊值會把前段經文吞入 COMM。
- **[109] 1292.719 → 1291.530（−1.189s）**：前段「結果自然成」在 1291.530 結束；本段印字開頭的白話重引「一花開五葉」從 1291.630 已開始，1292.920 才是「這個有兩種解釋」。無實體停頓，取前段稱 END contact，補回完整首詞。
- 兩段修正後均不再是 metric 離群；原始證據見 `liuzutanjing_L25_second_half_audit_r4.json` 與 `liuzutanjing_L25_second_half_amendments_r4.json`。

## 其他最高優先耳核

- **[15] conf=0.65**：「如一問一對」ASR 音節誤轉，start=102.450 由 strict 102.089–102.741 支持，不能只取後半而切掉如／一。
- **[54] conf=0.65**：與 [52] 同文但在白話之間有自己的短念，contact=562.860；不可因重複文字判 zero。
- **[22] ASR 長洞**：179.565–210.520 主 dump 無字但有聲，三窗恢復文字，start=180.004 由實停定界。
- **[26]/[27] 書音語序交錯**：七月一日、次年夏末落成、第二年由雙窗互證，start=260.329／264.600。
- **[93]–[96] ASR 失真**：師曰大梵寺、白話解說、汝等守護與後續白話分列，start=1138.452／1141.600／1156.898／1159.878。

## 合併檢查

- `liuzutanjing_L25_recitation_order_r4.json`：46 個可調 SUTRA 逐段檢查，無連續經文先念、講解後講的 S1S2E1E2 反序，**no_merge_required**。
- [103]/[104] 歷史易對調段另核：[103] 在「堪任大事」後接白話「因為你們…」，[104] 在下一實停接「然據先祖達磨…」，順序正確。
- pid/text 未改；未改產生器或段落切分，因此無需併段或重配 pid。

## 工具殘餘裁定

- metric 覆蓋 40 段：±0.3s **15→16**，±0.7s **32→34**。剩 6 個離群（16、49、69、81、84、125）已逐段解釋；107、109 為 corrected。未覆蓋段不當成正確，後半 64 段另有全量補強稽核。詳見 `liuzutanjing_L25_metric_residuals_r4.json`。
- batch 6 筆（12、17、19、22、23、37）均回原證據裁定，未 auto-fix。詳見 `liuzutanjing_L25_batch_residuals_r4.json`。
- span：**102 span_ok、8 skip_ok、16 unknown、2 span_bad**；18 筆 bad／unknown 全部逐段裁定，未把 unknown 當正確。詳見 `liuzutanjing_L25_span_residuals_r4.json`。
- pin：20 個可逐字驗證段全部 lead-in、**bleed=0**；20/20 已裁定，lead-in 是段前預留，不當漏字。詳見 `liuzutanjing_L25_pin_residuals_r4.json`。

## 交付與限制

- `liuzutanjing_L25_adjudication_r4.json`：120 段正式裁決表，含兩筆後半修正。
- `liuzutanjing_L25_review_r4.json`：原 120 筆 root 覆核歷史；後續兩筆 replace 不冒寫成原 review 的結論。
- `liuzutanjing_L25_second_half_audit_r4.json`：64 段後半補強稽核與取捨證據。
- `liuzutanjing_L25_sandbox_r4.json`、`liuzutanjing_L25_structural_applied_r4.json`：隔離與正式套用驗收。
- `liuzutanjing_audio_boundary_progress.json`：跨 session 總進度與補強稽核 checkpoint。
- 以上為 agent 逐段音頻對齊候選，不是使用者人耳校準完成版；弱證據、ASR 洞與兩筆新修正仍應在 UI 優先試聽。
