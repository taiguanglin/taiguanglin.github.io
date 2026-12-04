# 《楞嚴經》L14 r2 人工耳核清單

- 初裁：132/132；root 覆核：132 個唯一索引，132 accept、0 replace、0 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 confirmed/reviewed。
- sandbox：三次 apply 為 132/0/0，結構檢查全過（zero=6、READ=126），pid/text 與非目標講次不變。

## 優先耳核

- **i0–i5**：六個章首長文 leading zero@0.0，請確認沒有一次全文宣讀。
- **i36**：過場無逐字命中，依前後內容與實停配置 start=498.792，請試聽手指當月亮→何以故。
- **i131**：末句ASR字流不完整，contact=1877.860、end=duration=1878.385，請人工確認收尾。

## 殘餘指標裁定

- metric after：55 段覆蓋，±0.7s 內 25/55（45%）；30 筆 |d|>0.7 已逐項解釋為實停 lead-in 或段內重述。
- batch suspects：30→10；短句 no-evidence、i43 段內重述、i110/i112 單字 fat、i130 段內重述、i131 末句均逐項解釋。
- milli defects：54→14；6 個章首 zero、短句 no-evidence、2 個單字 fat、末句全部逐項解釋。
- span：82.6%→91.7%；span_bad 16→2，i72 為刻意lead-in、i78 為前段文字命中。
- pin：L14 bleed 0→0，未發現段頭被切。

詳細逐項 residual 裁定見 `lengyanjing_L14_sandbox_r2.json`。
