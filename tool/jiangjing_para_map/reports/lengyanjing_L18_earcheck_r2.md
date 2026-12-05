# 《楞嚴經》L18 r2 人工耳核清單

- 初裁：186/186；root 自我覆核：186/186，176 accept、10 replace、0 note_fix。
- **無獨立 reviewer**（使用者禁止 subagent）；agent 未代勾 `confirmed`／`reviewed`。
- 11 筆修正另記 `post_validation_amendments`：i60、i150，以及 i106／i116／i135／i173／i175／i180／i181／i184／i185 九筆首字誤當前段尾。
- 隔離套用：173/0/0 段變更，三次 SHA 均為 `4f55d3e5657cfcbbeadb5fff2e666a6e28c599916ce4bbc7ceff53ec8801e0ff`；結構、保護、非目標講次與 pid/text 檢查全過。

## 最高優先：語速與首字切分

- **i150＝1479.980**：舊 1480.240 與 i151 同點，造成 `zero=false` 零寬衝突；依「下一句」實際字流回正，保留 COMM 短過場。
- **i106／i116／i135／i173／i175／i180／i181／i184／i185**：原先把本段首字 END 誤當前段尾，已改為前段內容 END 的接觸點，pin bleed 由 9 回復為 0。
- **i60＝591.620**：由 596.790 回正，避免把 i61「見塞」段尾誤納入本段。
- **i0–i7**：八個章首長文 leading zero@0.0，請確認沒有一次全文宣讀。

## 殘餘指標裁定

- metric：82→85 段覆蓋，±0.7s 內 71/85（84%）；14 筆 |d|>0.7 已逐項解釋。i21／i109／i134／i155／i161 的 late 都是前段命中，不是本段切晚。
- batch suspects：5→4（i39／i42／i140／i150），均為短句 no-evidence，已附原覆核證據。
- milli defects：17→12＝八個章首 zero＋i39／i42／i140／i150 四筆 no-evidence。
- span：180/186（96.8%）→183/186（98.4%）；after 只有 i53／i150／i153 三個 unknown，已附原覆核證據。
- pin：全系列 bleed 0→0，未發現新增段頭被切；lead-in 增加是停頓轉場設計。

完整逐項 residual、修正原因與套用 log SHA 見 `lengyanjing_L18_sandbox_r2.json`。
