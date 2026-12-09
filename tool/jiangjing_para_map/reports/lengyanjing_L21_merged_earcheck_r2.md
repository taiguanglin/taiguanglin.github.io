# 楞嚴經 L21 merged r2 — 人工試聽與殘餘裁定

## 範圍與限制

- 122/122 段初裁與 122/122 段 root 自我覆核均完成；`review_mode=root_only_recheck_not_independent_reviewer`，未啟用 subagent，不能宣稱獨立 reviewer 已完成。
- review：accept 66／replace 55／note_fix 1；另有完整 post-validation 對帳修訂。agent 未代勾任何 `confirmed`／`reviewed`。
- v2 sandbox 三次套用變更數 `122 / 0 / 0`，非目標講次與人工 confirmed 保護不變；負長度、start inversion、鏈破口皆 0。

## 優先試聽

1. **i29／i30，475–515s**：主 dump 有 30.375s ASR 洞。三窗切片恢復「非自然性…」與「阿難，譬如有人…」；邊界以 strict 實停為主，兩段 conf=0.7。請確認 i29=489.754、i30=504.491。
2. **i83／i84，1308–1332s**：主 dump 大量同音漏字；兩切片只採文字順序，不採時基。i83=1315.720（contact）、i84=1320.671（strict 中點），conf=0.7。
3. **i70／i71，1087–1110s**：初裁自晚與 R 所有權錯誤已修。i69 白話在 1097.720 結束，i70「若於空出」=1098.262；i70「又空自知，何關汝乎」在 1104.290 結束後，才是 i71 白話「如果…」。請重聽確認所有權。
4. **短停貼近首字**：i81=1265.154（距兼 onset 0.056s）、i106=1751.080（距從 onset 0.060s）。均依 <0.5s 停頓末−0.1 規則，請確認沒有吞字。
5. **i7，23.520**：完整事後對帳發現 soft 停頓在前段尾之前，已改 contact；請確認「七大／那麼我們首先」之間沒有吞前段「大」。

## metric 殘餘（after v2，|d|>0.7s）

| i | d(s) | 裁定 |
|---|---:|---|
| 18 | -0.79 | strict 停頓 lead-in；own_first=明@262.220。 |
| 21 | -1.08 | contact 包含「那／下一句」過場；own_first=何@307.120。 |
| 34 | -1.02 | 實停與「下一句」過場 lead-in；own_first=如@571.170。 |
| 47 | -0.81 | 實停後首語是做@722.800；metric 取較晚詞語從@723.440。 |
| 91 | -0.78 | soft<0.3s 的 contact lead-in；own_first=如@1429.610。 |
| 103 | -0.73 | 實停＋然後呢＋集知居中重引 lead-in。 |
| 105 | +2.38 | metric 命中前段 i104 見@1721.130；本段實際見聞怎麼來在 1723.740。 |
| 119 | +1.10 | metric 命中前段 i118 的@1974.050；本段那@1975.640。 |

無覆蓋不等於正確；本講已完成全段走查，不以 metric 覆蓋率代替裁決。

## batch／span 殘餘

- batch suspects `58 → 5`：i8、i61、i67 是 fuzzy 命中同段較晚重述；i29 是 ASR 洞導致 no-evidence；i30 是主 dump 洞中只命中本段後半。五筆均已裁定，無 auto-fix。
- span_ok `9 → 81`，span_bad `54 → 5`：i25/i29 是命中前段文字；i30 是 ASR 洞；i61/i67 是命中本段較晚重述。
- milli_audit defects `98 → 7`：六個章首全文 zero 是刻意保護；i29 no-evidence 已用切片文字補證。鏈破口 0。
- pin：bleed `1 → 1`，無新增；既有 bleed 在 L18，非本講新增。lead-in 增加是停頓轉場制設計，不以 pinned 數下降判定退步。

## 正式套用前檢查

- baseline 為並發 commit `da47d597` 後的新 SoT；pid/text/start/end/zero/conf 對帳一致，僅 method/confirmed metadata 改變。
- v1 sandbox 已被 i70/i71 修訂判為過期；本檔與 v2 sandbox 才是目前有效結果。
- 公開 ebook 在 `reviewed=false` 時不注入本講新時間，屬正常閘門；不可由 agent 代勾。
