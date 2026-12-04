# 工具、報告格式與指令參考

所有指令以 repo root 為工作目錄。ASR／DTW 工具統一使用
`tool/sense_voice/.venv/bin/python`；ebook 重建依 repo 指定鎖版 venv。
以下是《六祖壇經》範例；換系列時先讀專用 skill，並確認對應腳本確實存在。

## 1. 快照與證據準備

```bash
SERIES=liuzutanjing
N=21
V=tool/sense_voice/.venv/bin/python

cp "audio_map3/${SERIES}.json" "/tmp/${SERIES}_before_L${N}_r3.json"
shasum -a 256 "audio_map3/${SERIES}.json" "/tmp/${SERIES}_before_L${N}_r3.json"

# 缺字級 dump 才重建；若已有，先核 basename、duration、字數與 nan。
$V tool/jiangjing_para_map/funasr_dump.py --series "$SERIES" --lecture "$N"

# 段號證據：一次只看 3–6 段。
$V audio_map3/skills/milli-align/scripts/boundary_walk.py \
  --series "$SERIES" --lecture "$N" --lo 13 --hi 18

# 秒數原始字流：用精確 onset／END，不用行內插值。
$V audio_map3/skills/milli-align/scripts/boundary_walk.py \
  --series "$SERIES" --lecture "$N" --raw --lo 340 --hi 370
```

全講實體停頓可用 ffmpeg 產生；`-28dB/-22dB` 是本系列常用起點，不是固定真值。
先以 `volumedetect` 量底噪，必要時調整門檻與最短停頓。

```bash
ffmpeg -hide_banner -i "/Users/paul/tai/audio/jiangjing/<audio>.opus" \
  -af silencedetect=noise=-28dB:d=0.20 -f null - 2> /tmp/strict.log
ffmpeg -hide_banner -i "/Users/paul/tai/audio/jiangjing/<audio>.opus" \
  -af silencedetect=noise=-22dB:d=0.20 -f null - 2> /tmp/soft.log
```

掉字洞：

```bash
$V audio_map3/skills/milli-align/scripts/clip_probe.py \
  --series "$SERIES" --lecture "$N" \
  --windows "230-270,250-290" --chars --times > /tmp/clip.txt
```

## 2. 初裁表 schema

完整 JSON list，每個可調段恰好一筆：

```json
{
  "i": 13,
  "pid": "p-sXXXXXXXX",
  "start": 14.262,
  "zero": false,
  "conf": 0.85,
  "method": "dtw-evid",
  "note": "前段尾=…END；own_first=…@…；SUTRA首次=…；COMM白話=…；strict/soft=…；淘汰=…；R所有權=…；舊值差=…；限制=…"
}
```

- `zero:true` 必須零寬；`zero:false` 明確恢復 READ。
- `end` 通常省略，由 refiner 的 READ 鏈重推；末 READ end=duration。
- 只有音訊證實的插講交疊才加：
  `"end": 123.456, "preserve_end": true`，並在 note 解釋。
- 低信心不是免做；仍要給目前最佳證據與耳核原因，不可灌水或假裝無法判定。

## 3. 獨立 reviewer 工作單與輸出

交給 reviewer 的輸入至少包含：SoT、初裁表、原字級 dump、strict/soft、原音、
高風險聯集及抽查清單。不要只給初裁結論。

每筆輸出：

```json
{
  "i": 22,
  "verdict": "replace",
  "start": 246.48,
  "conf": 0.65,
  "note_fix": "原 note 把內部停頓誤當段界；修正 own_first。",
  "reason": "前段…END 246.480；本段何@246.480、名@246.660；原 246.972 已切掉何名。"
}
```

`accept` 可省略 start；`replace` 必須給 start 與可重現證據。
reviewer 可新增初裁漏掉的段。保護項另寫 blocked，不進正式套用表：

```json
{
  "i": 15,
  "status": "blocked_confirmed_preserved",
  "current_start": 0.0,
  "current_zero": true,
  "current_confirmed": true,
  "suggested_start": 124.247,
  "reason": "切片找到本段 R；需使用者試聽後自行解除保護並重裁。"
}
```

後續若人工已解決，**人工現值永遠優先，舊 blocked 不得回套**。

## 4. 《壇經》隔離驗收

```bash
$V audio_map3/skills/liuzutanjing-milli-align/scripts/sandbox_episode.py \
  --lecture "$N" \
  --table "/tmp/${SERIES}_L${N}_adjudication_r3.json" \
  --baseline "/tmp/${SERIES}_before_L${N}_r3.json" \
  --workdir "/tmp/l${N}_final_sandbox" \
  --require-clean

python3 audio_map3/skills/liuzutanjing-milli-align/scripts/audit_alignment.py \
  --baseline "/tmp/${SERIES}_before_L${N}_r3.json" \
  --lectures "$N" --require-clean \
  --out "/tmp/${SERIES}_L${N}_structural_r3.json"
```

先看實際 exit code 與報告，不可只看 agent 自稱 PASS。
`metric` 的 ±0.3／±0.7 只用於比較線索；停頓轉場制下 early 增加可以是設計。
所有 >0.7s 或新出現的離群都要回原字流裁定。

其他系列若無上述專用腳本，可重用通用分析工具，但必須自行提供同等：
sandbox、3 次冪等、保護、非目標不變、鏈／單調／duration 驗證。

## 5. 正式套用與全系列稽核

```bash
$V audio_map3/skills/milli-align/scripts/milli_refine.py \
  --series "$SERIES" --lecture "$N" \
  --table "tool/jiangjing_para_map/reports/${SERIES}_L${N}_adjudication_r3.json" \
  --apply

# 同指令再跑第 2、3 次；兩次都必須顯示 0 段變更。

$V tool/jiangjing_para_map/span_audit.py --series "$SERIES"
$V tool/jiangjing_para_map/pin_check.py "$SERIES"
```

比較 SoT 與 sandbox；再驗所有非目標講次 canonical JSON 完全相同。
不得用 `git checkout` 還原整份 series JSON；需要實驗時只用 `/tmp` 副本。

## 6. 交付文件

每期建議：

- `<series>_L<N>_adjudication_rN_work.json`：**每段裁決後立即原子落盤並讀回**的完整累積工作表；
  3–6 段僅是證據顯示與 `batch_history` 彙總批次；中斷時以此接手，不可只留 `/tmp`；
- `<series>_L<N>_adjudication_rN.json`：合併 reviewer 後的完整最終表；
- `<series>_L<N>_review_rN.json`：accept／replace／note_fix 原始覆核；禁用 subagent 時
  明記 `root_only_recheck_not_independent_reviewer`；
- `<series>_L<N>_earcheck_rN.md`：大改動、弱證據、ASR 洞、殘餘與人工順序；
- `<series>_L<N>_structural_rN.json`：保護與結構結果；
- `<series>_L<N>_sandbox_rN.json`：3 次 hash、before/after metric、batch 等；
- 必要時 `<series>_L<N>_confirmed_zero_blocked_rN.json`；
- `<series>_audio_boundary_progress.json`：跨 session 總進度，必填欄位、每段讀回與
  接手對帳程序見 `SKILL.md` §0.1。

接手時最少列印：目前 SoT SHA、工作表 SHA、連續且 pid 相符的段數、第一個缺段索引及其
`pid/text/start/end`。這四項對得上才從該段繼續；不可只憑 `status` 或 `next_i`。

通用逐段工具（不呼叫 ASR、不代裁時間，只負責安全保存）：

```bash
P=audio_map3/skills/audio-boundary-review/scripts/progress_checkpoint.py
python3 "$P" inspect --series lengyanjing
# record.json 只含本段完整裁決；--high-risk 會列入本批高風險聯集。
python3 "$P" commit --series lengyanjing --record /tmp/lengyanjing_row.json --high-risk
```

`inspect` 驗證 gapless 段序、pid、confirmed 保護、finite 數值與進度指標；`commit` 每段先寫工作表、
讀回，再寫總進度並再次讀回，輸出兩份 SHA。兩次寫入間若中斷，依 `SKILL.md` §0.1 以工作表修復進度。
僅在確認頂層殘留的是前一講覆核欄位時，才對第一個新段加 `--reset-stale-review`；新 session 第一段
加 `--resume` 以記錄接手對帳。進入覆核後改用同目錄 `review_checkpoint.py`：

```bash
R=audio_map3/skills/audio-boundary-review/scripts/review_checkpoint.py
python3 "$R" inspect --series lengyanjing
# 新 session 的第一筆覆核額外加 --resume，記錄對帳與實際接手段。
python3 "$R" commit --series lengyanjing --record /tmp/lengyanjing_review_row.json --resume
# 同 session 後續每一筆：
python3 "$R" commit --series lengyanjing --record /tmp/lengyanjing_review_row.json
# 若新證據只推翻「最後一筆已存 review」，用 amend 修正並保留 amended_at／原因／雙 SHA；
# 不允許藉此跳改較早段，較早段須另走完整對帳與重驗流程。
python3 "$R" amend --series lengyanjing --record /tmp/lengyanjing_review_amend.json
```

`inspect` 會驗證 review 是聯集的連續前綴、pending/next 指標、下一段 pid 與目前 SoT SHA，
並列出下一段 `pid/text/start/end`；任何一項不符都先修復對帳，不可直接 commit。
每筆 review 要有 `i / verdict / reason / raw_context_rechecked:true`。`replace` 另須 `start` 與完整
`adjudication_note`；`note_fix` 只修證據文字、不改秒數。工具逐筆同步 review 工作表、adjudication
工作表與總進度 SHA，完成 60 筆等全部聯集後才進正式表與 sandbox，不得只憑聊天摘要宣稱覆核完成。

完成所有目標講次後，才依 `audio_map3/AGENTS.md` 跑：
`sync_para_pids.py` → 鎖版 venv `gen_all.py` → books2ebook／word2ebook pytest →
`check_site.py`。人工未標 reviewed 前，不注入新講次是正常現象。
