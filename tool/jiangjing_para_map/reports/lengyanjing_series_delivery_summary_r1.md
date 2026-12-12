# 楞嚴經 音檔段落對齊 — 系列級交付摘要（agent 逐段音檔對齊候選完成）

- 產出時間：2026-12-12T09:07:20.876093+08:00
- SoT：`audio_map3/lengyanjing.json`（sha256 `76ba8292593880945ff87d88cbc33d930a3db1c205f26384ea80f57722befeec`）
- 總進度：`tool/jiangjing_para_map/reports/lengyanjing_audio_boundary_progress.json`（sha256 `465c8d6106b8c5d8505e0742d1d1ae8311c29238500980b6a8a75541cf23ac9a`）
- review_mode：`root_only_recheck_not_independent_reviewer`（全部複核由 root agent 自行完成，無獨立第二審查者）
- `confirmed`／`reviewed` 全程未代勾：SoT 中 `reviewed=true` 為 0 筆；369 個 confirmed 鐵錨段原樣保留。
- 宣稱範圍：僅「agent 逐段音檔對齊候選完成」；不等同使用者人耳校準完成。

## 一、全系列逐講狀態

| 講次 | 段數 | 本輪變更段數 | 第二半段稽核列數 | 合併檢查 | 結構檢查 | artifact verdict |
|---|---|---|---|---|---|---|
| L1 | 99 | — | — | — | 有 | — |
| L2 | 80 | — | — | — | 有 | — |
| L3 | 101 | — | — | — | 有 | — |
| L4 | 105 | — | — | — | 有 | — |
| L5 | 95 | — | — | — | 有 | — |
| L6 | 130 | — | — | pass | 有 | — |
| L7 | 118 | — | — | pass | 有 | VERDICT: PASS |
| L8 | 105 | — | — | pass | 有 | VERDICT: PASS |
| L9 | 108 | — | — | pass | 有 | VERDICT: PASS |
| L10 | 115 | — | — | pass | 有 | VERDICT: PASS |
| L11 | 120 | — | — | pass | 有 | VERDICT: PASS |
| L12 | 105 | 29 | — | pass | 有 | VERDICT: PASS |
| L13 | 97 | 57 | — | pass | 有 | VERDICT: PASS |
| L14 | 119 | 50 | — | pass | 有 | VERDICT: PASS |
| L15 | 104 | 61 | — | pass | 有 | VERDICT: PASS |
| L16 | 125 | 19 | — | pass | 有 | VERDICT: PASS |
| L17 | 119 | 29 | — | pass | 有 | VERDICT: PASS |
| L18 | 122 | 43 | — | pass | 有 | VERDICT: PASS |
| L19 | 115 | 56 | — | pass | 有 | VERDICT: PASS |
| L20 | 116 | 22 | — | pass | 有 | VERDICT: PASS |
| L21 | 122 | 12 | — | pass | 有 | VERDICT: PASS |

- 21 講合計段落 2320 段；本輪（L12–L21）逐段裁決變更合計 378 段。

## 二、本輪（L18–L21）逐講指標與重點裁決

### L18
- 段落 122；變更 43 段。
- seq_align metric：|d|>0.7s 套用前 內 54/69（median -0.23s）→ 套用後 內 64/69（median -0.05s）。
- span_audit：ok 109/122；span_bad [45]；unknown 12。
- batch_verify：疑點 3 筆 [85, 105, 111]。
- 重點：i83–i88 整塊偏移（i83 早切 21.59s、i84 早切 17.95s、i86 早切 5.82s）已依實起修正；i85 經文未獨立朗讀，置 0.05s 佔位。

### L19
- 段落 115；變更 56 段。
- seq_align metric：|d|>0.7s 套用前 內 23/66（median -0.8s）→ 套用後 內 56/66（median -0.05s）。
- span_audit：ok 93/115；span_bad [10, 11, 49, 50]；unknown 18。
- batch_verify：疑點 7 筆 [10, 11, 28, 49, 50, 57, 108]。
- 重點：i21 晚切 3.42s（切在經文句中）已回退至實起；i35／i36／i48 為 tool own_first 誤配，經原值或原位修正。

### L20
- 段落 116；變更 22 段。
- seq_align metric：|d|>0.7s 套用前 內 50/66（median -0.22s）→ 套用後 內 55/66（median -0.15s）。
- span_audit：ok 97/116；span_bad [32, 33, 34, 88]；unknown 15。
- batch_verify：疑點 4 筆 [33, 34, 88, 89]。
- 重點：i27 晚切 1.07s（own_first 落在朗讀句末）已回退至實起；i28／i57／i85 維持舊值；i33／i34／i88 為 ASR 無字級輸出區。

### L21
- 段落 122；變更 12 段。
- seq_align metric：|d|>0.7s 套用前 內 55/63（median -0.26s）→ 套用後 內 57/63（median -0.21s）。
- span_audit：ok 87/122；span_bad [25, 29, 30, 61, 67]；unknown 30。
- batch_verify：疑點 3 筆 [29, 30, 67]。
- 重點：i60／i61 為「教師先解說後引經」——經文首讀 938.86 保留、白話取朗讀後第一個自有內容 941.18；i67 早切 4.97s（切在經文句中）已修正。

## 三、後段（後半段）加強稽核

- 每一講的後半段均另產 `_second_half_audit_r1.json`：三欄（較早完整頭／目前完整頭／裁決）逐列比對，非批次套公式。
- 舊輪次檔案一律保留不覆寫（L11–L21 各輪 `_r1/_r2/...` 表與 audit 檔共存於 `tool/jiangjing_para_map/reports/`）。

## 四、驗證

- 每講：sandbox apply 3 次（首輪變更、其餘 0 變更）＋正式 apply 3 次，sandbox 與正式 SoT byte-identical。
- `audit_alignment.py --require-clean` 全講 14/14 檢查通過；`merge_check` 全講 pass（chain_issues=0、start_monotonic=true、pid/text 未變）。
- 進度檔記錄每講 SoT sha256、work table、review、second-half audit、structural、merge check、earcheck 及其 sha256，session 中斷可自 `next_lecture` 接續。

## 五、交付界線

- `reviewed=false` 時公開 ebook 不注入跟播為預期閘門；本次已完成 pid 檢查（5 系列全 OK）、鎖版 venv ebook rebuild、books2ebook 117 項與 word2ebook 688 項 pytest 全通過、`check_site.py` SITE CHECK OK。
- 本摘要不宣稱任何段落已由人耳確認；若需公開跟播，需由使用者在 `audio_map3` 校稿 UI 勾選 `reviewed` 後再重建 ebook。
