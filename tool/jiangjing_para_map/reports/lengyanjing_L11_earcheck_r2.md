# 《楞嚴經》L11 r2 人工耳核清單

- 初裁：120/120；root 覆核：120 個唯一索引，118 accept、1 replace、1 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 confirmed/reviewed。
- sandbox：三次 apply 為 118/0/0，結構檢查全過（zero=2、READ=118），pid/text 與非目標講次不變。

## 優先耳核

- **i0**：章首長文 leading zero@0.0，請確認沒有一次全文宣讀。
- **i48（conf 0.80）**：「如是思惟」與後續經句已在 i47 完整宣讀，COMM 不重複計時；start=867.491，請試聽共享經文與白話分界。
- **i114**：雙窗確認沒有独立「然后」，zero=true；i115 從「念无始来」起，兩段同鏈位置 1619.723。
- **i119（post-validation replace）**：1673.588→1673.050，修正「下一句開始」段頭被切掉；pin bleed −0.298 已降回 0。
- **i69（note_fix）**：只修原 note 時間區間筆誤，start=1109.493 不變。

## 殘餘指標裁定

- metric after：54 段覆蓋，±0.7s 內 41/54（76%）；13 筆 |d|>0.7 已逐項解釋為實停 lead-in 或前段／重引命中。
- batch suspects：19→9；i30/i33/i44/i58/i83/i86/i93/i106 為短句 no-evidence，i114 為已證實 zero。
- milli defects：19→10；1 個章首 zero、1 個未念過場 zero、8 個短句 no-evidence，全部逐項解釋。
- span：81.7%→94.2%；span_bad 7→1，i96 為前段文字命中；unknown 6 筆均已裁定。
- pin：L11 bleed 0→0；i119 曾發現 −0.298 bleed，已修復並重新驗證。

詳細逐項 residual 裁定見 `lengyanjing_L11_sandbox_r2.json`。
