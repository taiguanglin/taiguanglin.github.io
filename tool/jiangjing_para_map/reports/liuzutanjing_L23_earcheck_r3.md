# 六祖壇經 L23 音頻邊界校準 — 人工耳核清單（r3）

## 目前狀態
- 111/111 可調段已完成初裁，89/89 高風險項目已由 root 逐項覆核；沒有使用 subagent，也沒有獨立 reviewer。此為 `root_only_recheck_not_independent_reviewer`。
- 已三次套用 SoT：第一次 111 段變更，第二、三次均 0 變更。SoT 與 sandbox byte-identical，SHA-256 `2d79c08a73cf789cb4954d54b223847aaddcc6083cf9420b075bd3f5f9c247b0`。
- `reviewed` 保持 `false`；沒有代勾 `confirmed`/`reviewed`，尚未重建 ebook。全部目標講次完成前不做全站重建。
- confirmed 保護段 [0]–[6]、[53]–[62] 完全未動；非目標講次 byte-identical；`confirmed:false` 的 111 個欄位由 refiner 正規化移除，沒有刪除或新增 `confirmed:true`。

## 最高優先耳核
1. **[63] confirmed-zero 擋路（不可前移）**：原證據可給 1093.354，但 [53]–[62] 全是 confirmed zero，start=end=1093.490。前移 0.136 秒會新增 start 倒序，refiner abort，最終保留 1093.490。請人工確認這些 confirmed-zero 錨是否本來就正確；不可由 agent 擅改。
2. **[15] 長 ASR 洞，conf=0.75，start=209.535**：主 dump 179.475→209.740 無字 30.265 秒。三窗切片恢復主謂賓、我相人相、虛幻假的、見到性是本體；volumedetect mean −11.6 dB，證明有聲。切片只補文字，邊界由 strict 209.244937–209.769104 決定。
3. **[117] 第二個長 ASR 洞，conf=0.75，start=2249.940**：主 dump 2249.205→2280.180 無字 30.975 秒。三窗切片恢復「簡蒙指教，豁然大悟」與後段白話；volumedetect mean −11.6 dB。own_first 只能靠切片文字，時間由 strict 2249.718437–2250.201375 決定。
4. **[95] READ→zero，start=end=1773.791**：兩個切片都沒有獨立「師曰」，實際是「惠能回答說啊，煩惱即是菩提，無二無別」，由 [96] 白話攜帶。[96] 從同一邊界 READ，未製造重疊。
5. **[25] 插講，start=475.200（舊 454.572，+20.628s）**：白話導言 455.480 先開始，[24]「吾之所見」468.080 才宣讀。若照導言切會 start 倒序；最終取經文後「你看在這裡…」的 contact=475.200。

## 零寬／READ 所有權修復
- [24] start=467.924（+13.444s）：吾之所見確有實念，由未標零寬恢復 READ。
- [30] start=600.572：自性且不見敢爾弄人確有實念，由未標零寬恢復 READ。
- [64] start=1105.107：神龍元年上元日確有實念，由未標零寬恢復 READ。
- [101] start=1884.230：無二之性即是實性確有實念，由未標零寬恢復 READ。

## 大改動（均已完成 root 覆核）
- [8] 19.589→24.401（+4.812s）；[9] 54.790→60.164（+5.374s），切片證明「看原文啊→嗯→有一童子」，主 dump 有@58.250 屬前段原文。
- [23] +3.235s；[26] −7.067s；[37] +3.915s；[41] +3.953s；[45] +5.152s；[66] −17.506s；[69] +6.527s；[70] +9.118s；[71] +25.250s；[75] +5.249s；[77] +5.196s；[112] +2.100s；[117] +7.770s；[118] −6.298s；[126] +13.068s；[127] +20.209s。
- [69]–[72] 的切片證明順序為「今遣內侍薛簡」→「所以就今天請內侍」→「到長安來」→「師上表辭疾，願終林麓」→「然後呢就上表辭疾」。切片只補文字，不用其時間戳當全域真值。

## 殘餘稽核裁決
- metric：38 個強首字 READ 段；晚 >0.7s = 0。早 >0.7s 的 10 段都為刻意落在 own_first 前的實體停頓／contact；另有 [24]、[76] 是前段或重引的 metric 假象。逐筆見 `liuzutanjing_L23_metric_batch_rulings_r3.json`。
- span_audit：75 ok／18 skip／7 bad／28 unknown。7 個 span_bad 與 28 個 unknown 已逐筆裁決，主要是前段、重引、同音與 ASR 覆蓋錯配，沒有新的時間修改。見 `liuzutanjing_L23_span_rulings_r3.json`。
- pin_check：baseline 與套用後完全相同（verbatim 172、pinned 84、lead-in 87、bleed 1、no-hit 773），新增 bleed = 0；現有 1 筆不是 L23。見 `liuzutanjing_L23_span_pin_rulings_r3.json`。

## 低信心項目
- [15] start=209.535，conf=0.75
- [117] start=2249.940，conf=0.75

## 主要證據檔與 SHA-256
- 裁決表：`tool/jiangjing_para_map/reports/liuzutanjing_L23_adjudication_r3.json` — `2fdd4b26c04ccd5699fcb2b81446ad26b3fca0f47e46f8d448475ebaf7742685`
- 覆核表：`tool/jiangjing_para_map/reports/liuzutanjing_L23_review_r3.json` — `58ab43d870e2b963f116b9c292b203674e6981754de154ac6ed6a1534c538dd2`
- 驗證報告：`tool/jiangjing_para_map/reports/liuzutanjing_L23_verification_r3.json` — `37a97ade00834b4dcd74189338f8fe387312aa5bef7cb388a20eace6e27893c9`
- 結構報告：`tool/jiangjing_para_map/reports/liuzutanjing_L23_structural_r3.json` — `b142e7e27cebeff28a7e60c964b0065f3f421b87004059ccf14f5f61b86f2d79`
- 長洞切片：`/tmp/liuzutanjing_L23_clip_175_215_r3.log`、`/tmp/liuzutanjing_L23_clip_2238_2290_r3.log`
- 長洞音量：`/tmp/liuzutanjing_L23_gap_179_210_volume.log`、`/tmp/liuzutanjing_L23_gap_2249_2280_volume.log`

## 後續
- 僅在全部 L21–L27 完成後，才依鎖版 venv 做 pid sync/check、ebook rebuild、books2ebook/word2ebook tests 與 `check_site.py`。
- 在人工耳核並由使用者在 UI 確認前，**不得**把 L23 設為 reviewed。
