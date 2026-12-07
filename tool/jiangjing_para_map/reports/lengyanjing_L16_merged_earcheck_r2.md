# 《楞嚴經》第 16 講 merged r2 — 人工試聽清單

## 狀態

- 初裁：125/125 段，全部逐段耐久 checkpoint 並讀回。
- Root 自我覆核：125/125；`accept=123`、`replace=2`（i9、i10）、`note_fix=0`。
- **未啟用 subagent**；本輪是 `root_only_recheck_not_independent_reviewer`，不宣稱獨立 reviewer。
- Sandbox 與正式套用均為 `105 → 0 → 0`；SoT 與 sandbox byte-identical。
- 結構：zero 7、READ 118；負長度／倒序／斷鏈／短胖 span 均 0；非目標講次、pid/text、confirmed/reviewed 未變。
- `reviewed=false` 保留，agent 未代勾 confirmed/reviewed。

## 優先試聽

1. **i120（1752.290，conf 0.7）**：ASR 洞內邊界。兩切片窗證明「阿難和大眾們說 → 諸善男子…」的內容順序；採前段主 dump「說」END contact，未採切片漂移時間。請確認經首沒有被切。
2. **i121（1757.631，conf 0.7）**：下一個 ASR 洞。切片恢復「善男子們」文字，strict 1756.957729–1758.304854 中點定界。`span_bad` 是命中本段後面重複解說，不是段首錯位。
3. **i51（899.310）**：由 894.039 後移 +5.271 秒。原字流顯示舊值落在前段「阿難說見性現在我前」解說；新值取真正「佛告阿難」前 strict 899.137417–899.481667 中點。
4. **i113（1586.297）**：由 1582.808 後移 +3.489 秒。舊值切在「一時惶悚」之前；新值保留完整「失其所守」，取白話「就」之前最後 strict 1586.084542–1586.510146 中點。
5. **i115（1731.303）**：由 1730.123 後移 +1.180 秒。前段「了進步」完整保留後，才進「下一句」；使用 soft 1731.129875–1731.476167 中點。

## Root 覆核 replace

- **i9：47.557 → 47.876**：有兩個 soft 停頓，依 own_first 佛@47.900 前最後一個 47.764667–47.987917 取中點。
- **i10：56.880 → 57.241**：初裁誤用 contact；原音其實有 soft 57.107875–57.374042，聚焦 strict 短段同區，故改取 soft 中點。

## ASR／工具限制

- 1752.29–1768.11 有多個 ASR 洞；切片只用來恢復文字與歸屬，**時間戳不是 golden**。
- 末四字「繼續講吧」在主 dump 無時間戳，兩個尾部切片 ASR 失敗但有音量；末 READ `end=duration 1873.507`，不捏造尾字時間。
- 文言同音錯字段維持 conf 0.8；ASR 洞段維持 conf 0.7，未灌水。
- metric 的 11 個 `|d|>0.7` 已逐段裁定：停頓 lead-in、前段命中、第二遍重複或未印出的引導句，無未解釋錯位。
- batch 6 筆、milli 12 筆、span 12 筆殘餘均在 `lengyanjing_L16_merged_sandbox_r2.json` 逐項說明；pin 全系列 `bleed 0 → 0`。

## 續接

總進度：`tool/jiangjing_para_map/reports/lengyanjing_audio_boundary_progress.json`。新 session 只需依 `audio-boundary-review` skill 讀取該檔與當講工作表，從第一個未完成項目繼續；不可憑聊天摘要重建段值。
