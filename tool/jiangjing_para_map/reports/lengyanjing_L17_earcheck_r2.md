# 《楞嚴經》L17 r2 人工耳核清單

- 初裁：156/156；root 自我覆核：156/156，155 accept、1 replace、0 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 `confirmed`／`reviewed`。
- 21 筆較早重述輪次修正在初裁後另記 `post_validation_amendments`；全表 start 已單調。
- 隔離套用：156/0/0 段變更，三次 SHA 均為 `5b80136c61889d06d77f66d8248655acde3f995261e9787179dd3e050ce8e5c6`；結構、保護、非目標講次與 pid/text 檢查全過。

## 最高優先：ASR 洞與語速異常

- **i13–i16**：140–195／145–200 兩個短窗補回「我們接著看→時文殊師利→因為文殊菩薩→他問的是→世尊…」，切片 timestamp 不作全域真值，邊界以 strict 實停為準。i14／i15 的 span_bad 是 ASR 洞與前段命中，請優先試聽。
- **i126＝1688.340**：post-validation 發現舊值 1686.410 使 i125 只剩 0.617s/8 字，已在 i125「明」END 後改為 contact 1688.340，batch 高語速異常消失；修正原因與前後 SHA 已留痕。
- **i0–i7**：八個章首長文 leading zero@0.0，請確認沒有一次全文宣讀。

## 殘餘指標裁定

- metric：32→68 段覆蓋，±0.7s 內 49/68（72%）；19 筆 |d|>0.7 已逐項解釋。i28／i37／i39／i47／i49／i78／i87 的 late 都是前段或前次經文命中，不是本段切晚。
- batch suspects：57→7（i13／i14／i15／i20／i55／i97／i101）；短句 no-evidence 與 fuzzy-early 均已裁定，i126 修正後不再出現 i125 高語速。
- milli defects：12＝八個章首 zero＋i13／i14／i20／i55 四筆 no-evidence。
- span：141/156（90.4%）→142/156（91.0%）；after 只有 i14／i15 為 span_bad，屬 ASR 洞與前段命中，其餘 12 個 unknown 已逐項附原覆核證據。
- pin：全系列 bleed 0→0，未發現新增段頭被切；lead-in 增加是停頓轉場設計。

完整逐項 residual、修正原因與套用 log SHA 見 `lengyanjing_L17_sandbox_r2.json`。
