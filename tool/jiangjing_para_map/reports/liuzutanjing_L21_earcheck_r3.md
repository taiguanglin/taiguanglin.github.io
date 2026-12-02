# 六祖壇經 L21 r3 人工試聽清單

## 狀態與範圍

- 本講 122 段；[0]–[12] 共 13 個 confirmed head-zero 保護段未動，[13]–[121] 共 109 個可調段逐段重裁。
- 本表是 agent 依主 dump、實體停頓與切片文字產生的候選校準；**沒有代勾 confirmed／reviewed**。
- 使用者禁止 subagent，因此覆核為 `root_only_recheck_not_independent_reviewer`，不得宣稱完成獨立 reviewer。
- 高風險覆核 37 筆：34 accept、3 replace（[38] 423.810、[40] 456.020、[42] 538.740；均修正 onset 誤作 END）。
- zero 雙向翻轉 0；無 preserve_end；正式表 109 筆的 start 單調。

## 最高優先

1. **[92] 1229.882–1230.650（0.768s）**：batch 報 `no-evidence`、rate 33.85。實際只宣讀「師然之」（1230.070–1230.650），後面經文由 [93] 白話攜帶；請優先試聽，勿為降低字率直接拉長。
2. **[28] 227.800–228.760（0.960s）**：只宣讀「秀曰」（228.340–228.760），[29] 接「這個時候就秀就說啊…」；短 READ 是有 R 即 READ，不是漏段。
3. **[33] 357.739**：ASR 空窗 355.375–358.040（2.665s），volumedetect mean −22.3dB／max −0.4dB；取區內最後 strict 357.559542–357.950917 的實體轉場，未套長洞公式。
4. **[38] 423.810、[40] 456.020、[42] 538.740**：root 覆核修正初裁 onset／END 錯取；請覆聽前段末字是否完整。

## 低信心與特殊內容（conf ≤ 0.75）

- conf 0.70：[38]、[42]、[50]、[70]、[109]。
- conf 0.75：[21]、[22]、[40]、[45]、[47]、[49]、[64]、[74]、[80]、[84]、[88]、[105]、[121]。
- 插講／重說：[21] 完整第二遍「判斷一個義理…」；[50]/[51]「對，不是」→「我不是啊」→「何得不是啊」；[76]/[77]「汝聽吾說」→「你聽我說」；[86]「不增不減、自金剛」語序前置。
- 短收尾歸下段：[87]「狀態里」3 字；[113]「侍奉」2 字。

## 大改動（|新−舊| > 2s，均已 root 覆核）

[21] +2.366；[22] −7.825；[23] −5.740；[24] +3.721；[25] +2.892；[28] +3.697；[41] +3.119；[42] +4.090；[44] +4.160；[45] +4.148；[66] +2.652；[71] +3.239；[75] +2.055；[101] +3.988；[103] +3.273；[105] −3.178；[112] +2.807；[115] +4.641；[117] +3.430；[120] +2.357。

## sandbox 與殘餘裁定

- `VERDICT: PASS — entries=109 changed=109 idempotent=3/3 structural=PASS`。
- 三次套用 SHA 均為 `a762a42b3f4b36ed0f269bc6a5b50fda5a7c57ce8acff274a605440d644851d5`。
- L21：negative／inversions／chain_defects／wide_zero／unflagged_zero／duplicate_pids 皆空；last READ end=duration。
- metric ±0.3s：7/38 → 26/38；±0.7s：13/38 → 30/38。工具覆蓋僅 38/109，未覆蓋段不是自動正確，已逐段走查。
- 殘餘 8 個 metric 離群已逐項裁定：[21] 打結完整遍；[53] 停頓 lead-in；[65] 前段定慧同字；[86] 語序前置；[98] 前段若解此意；[102] 前段應用隨作；[103] 前段這就叫見性；[113] 停頓與侍奉短尾。詳見 `liuzutanjing_L21_sandbox_r3.json`。
- [92] 的 no-evidence／短 READ 警示未隱藏，列本清單最高優先。
- 正式套用後完整 `span_audit`：L21 `skip_ok 13 / span_ok 86 / span_bad 5 / unknown 18`。23 筆殘餘全部逐段回到原裁決證據覆核並保留現值，明細與原始 note 見 `liuzutanjing_L21_span_pin_rulings_r3.json`；不是將 unknown 當成正確。
- 正式套用後 `pin_check`：`bleed=1`，輸出的殘餘全屬既有 L14，L21 bleed=0；未為轉綠修改非目標講次。

## 交付檔

- `liuzutanjing_L21_adjudication_r3.json`：109 筆正式表。
- `liuzutanjing_L21_review_r3.json`：37 筆 root 自我覆核。
- `liuzutanjing_L21_structural_r3.json`、`liuzutanjing_L21_sandbox_r3.json`：隔離驗收與殘餘裁定。
- `liuzutanjing_audio_boundary_progress.json`：跨 session 總進度；中斷後依此與工作表接手，不從聊天摘要重建段值。
