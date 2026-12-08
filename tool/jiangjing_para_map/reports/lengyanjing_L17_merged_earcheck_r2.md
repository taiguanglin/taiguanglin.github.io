# 《楞嚴經》第 17 講 merged r2 — 人工試聽清單

## 狀態

- 初裁：119/119 段，逐段耐久 checkpoint 並讀回。
- Root 自我覆核：119/119，`accept=119`、`replace=0`、`note_fix=0`。
- **未啟用 subagent**；本輪是 `root_only_recheck_not_independent_reviewer`，不宣稱獨立 reviewer。
- Sandbox 與正式套用均為 `19 → 0 → 0`；SoT 與 sandbox byte-identical。
- 結構：zero 8、READ 111；負長度／倒序／斷鏈／短胖 span 均 0；非目標講次、pid/text、confirmed/reviewed 未變。
- `reviewed=false` 保留，agent 未代勾 confirmed/reviewed。

## 優先試聽

1. **i14（151.085，conf 0.7）**：ASR 洞。兩切片窗均恢復「其／時文殊師利法王子…」，strict 150.483021–151.687542 中點定界；切片時間戳不作 golden。
2. **i15（159.575，conf 0.7）**：下一個 ASR 洞。切片恢復「因為文殊菩薩…」，strict 159.206271–159.943292 中點定界。
3. **i16（185.871）**：由 184.754 後移 +1.117 秒。own_first「他問的是」前有兩個 strict，取最後 185.684917–186.057271 中點。
4. **i56（866.910）**：由 867.070 前移 −0.160 秒。前段「舉」END 後接「在這裡」，strict 867.383312–867.751625 已在本段「在」之後，不能取。
5. **i57（880.918）**：由 881.360 前移 −0.442 秒。strict 880.639000–881.197687 中點，保留停頓後重複「妄想」的 lead-in。
6. **i58（900.520）**：由 900.420 後移 +0.100 秒。strict 落在「指不出來」詞中，故等「來」END 後以 contact 接「現在」。
7. **i60（946.162）**：由 946.680 前移 −0.518 秒。strict 945.841396–946.483479 中點，語氣詞「哈」與「那麼實際上…」隨下段。
8. **i65（1016.680）／i66（1026.440）**：分別取前段「句」END 與「呢」END contact，否決詞內 strict。
9. **i83（1325.720）**：由 1325.180 後移 +0.540 秒。前段經文「於彼自然」必須完整保留，詞內 strict 否決，以自然 END contact 接「感覺」。

## 工具殘餘

- `span_audit`：i15 由 `span_bad` 降為 `unknown`；i14 的 `span_bad` 是 ASR 洞／低覆蓋，已由兩個切片窗與實停覆核。
- batch 8 筆、milli 12 筆、span 15 筆殘餘均在 `lengyanjing_L17_merged_sandbox_r2.json` 逐項列出，未造成新的時間修正。canonical seq_align r2：52 段，±0.3s 21、±0.7s 37，15 個 accepted residuals；r3 另行修正 i68。
- i48 的 `impossible rate` 是印字含有本 span 未宣讀的長段經文；本 span 只涵蓋「然我今日非無文殊，於中實無是非二相」。
- pin 全系列 `bleed 0 → 0`；一個 exact pin 轉為合法 lead-in。
- 末二字「吧啊」在主 dump 無時間戳；末 READ `end=duration 1911.959`，不捏造尾字時間。

## 續接

總進度：`tool/jiangjing_para_map/reports/lengyanjing_audio_boundary_progress.json`。新 session 只需依 `audio-boundary-review` skill 讀取該檔與當講工作表，從第一個未完成項目繼續；不可憑聊天摘要重建段值。
