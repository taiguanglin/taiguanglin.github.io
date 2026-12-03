# 《楞嚴經》L13 r2 人工耳核清單

- 初裁：97/97；root 覆核：97 個唯一索引，95 accept、2 replace、0 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 confirmed/reviewed。
- sandbox：三次 apply 為 97/0/0，結構檢查全過（zero=2、READ=95），pid/text 與非目標講次不變。

## 優先耳核

- **i0/i1**：兩個章首長文 leading zero@0.0，請確認沒有一次全文宣讀。
- **i80/i81（post-validation replace）**：i80=1579.220、i81=1582.412、i82=1606.086，修正三段的共享邊界與 zero-width flag conflict；請試聽以為心性→語音補充→一迷為心。

## 殘餘指標裁定

- metric after：55 段覆蓋，±0.7s 內 34/55（62%）；21 筆 |d|>0.7 已逐項解釋為實停 lead-in 或前段命中。
- batch suspects：53→6；短過場 no-evidence、i34/i35 段內重述、i44 停頓與 i76 短文字 fat 均逐項解釋。
- milli defects：71→5；2 個章首 zero、2 個短過場 no-evidence、i76 短文字 fat 全部逐項解釋。
- span：1.0%→99.0%；span_bad 41→1，i96 為前段文字命中。
- pin：L13 bleed 0→0，未發現段頭被切。

詳細逐項 residual 裁定見 `lengyanjing_L13_sandbox_r2.json`。
