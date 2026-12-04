# 《楞嚴經》L15 r2 人工耳核清單

- 初裁：104/104；root 覆核：117 筆記錄、104 個唯一索引，91 accept、13 replace、0 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 confirmed/reviewed。
- post-merge 修 4 段（48/49/50/75）；post-validation 再修 9 段（51/56/65/72/77/78/93/96/97），均在 SoT 未改前完成。
- sandbox r2c：三次 apply 為 104/0/0，結構檢查全過（zero=5、READ=99），pid/text 與非目標講次不變。

## 優先耳核

- **i0–i4**：五個章首長文 leading zero@0.0，請確認沒有一次全文宣讀。
- **i41**：下一句過場含未印出的重引與解釋，請試聽 643.135–655.430。
- **i49/i70**：印字長度造成 impossible rate，實念內容較短，請確認不是吞段。
- **i96/i97**：ASR 於1564.305–1596.100有31.795s空窗，邊界依前後實停，請優先試聽。

## 殘餘指標裁定

- metric after：44 段覆蓋，±0.7s 內 27/44（61%）；17 筆 |d|>0.7 已逐項解釋為前段命中、段內重述或實停 lead-in。
- batch suspects：56→10；短句 no-evidence、fat/impossible rate、early、引文瘦與ASR空窗均逐項解釋。
- milli defects：76→13；5 個章首 zero、短句 no-evidence、fat/impossible rate、early、ASR空窗全部逐項解釋。
- span：50.0%→86.5%；span_bad 37→2，i30 為前段命中、i96 為ASR空窗／鄰段命中。
- pin：L15 bleed 0→0，未發現段頭被切。

詳細逐項 residual 裁定見 `lengyanjing_L15_sandbox_r2.json`。
