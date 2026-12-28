# PDF Audio Map

Align PDF ebook Q&A sections to `audio/*.opus` time ranges, then inject `.qa-play` buttons at build time.

## Commands

```bash
cd tool/pdf_audio_map

# Align all months (write JSON); fail if any segment still missing
python3 align.py --fresh --apply --require-complete

# Fill misses: align → sense_voice retranscribe hard-miss sessions → realign
python3 fill_misses.py --fresh

# Single month
python3 align.py --month 2025-08 --fresh --apply --require-complete
```

SRT / MP3 root (default):

`~/Documents/backup_on_2026-07-16_13inch_macbook/{year}答疑音頻`

Opus playback files: `~/tai/audio/` (linked from the site as `../audio/`).

## Script map

| 腳本 | 用途 |
|------|------|
| `align.py` | 主對齊器：PDF 月份條目 ↔ SRT → `audio_map/*.json`（`--fresh --apply --require-complete`） |
| `fill_misses.py` | 補漏：對缺 SRT 的場次呼叫 `tool/sense_voice/` 重新轉寫後再對齊 |
| `common.py` | 共用工具：載入 SRT／PDF 條目、正規化、媒體解析、時間插值 |
| `extract_sessions.py` | 從 PDF 電子書抽 session（opening＋questions＋closing）建 `audio_map` 骨架 |
| `closing.py` | 從 PDF 文字＋SRT 偵測並附加 session 收場（closing）範圍 |
| `backfill_closing.py` | 為既有 `audio_map` JSON 回填 `closing` 欄位 |
| `fix_boundaries.py` | 以 SRT「下一個問題」錨點＋內容吻合重切段邊界（DP 配對，改動大者標 manual） |
| `realign_content_aware.py` | 內容感知重對齊（下一個問題＋段落內容檢查，防止漂移） |
| `realign_half_second.py` | 以自適應 lead-in（依停頓 0.1–0.5s）重對齊 2025-06-12 起的場次 |

## Media resolution

`resolve_media()` picks files for each PDF source (`官网` / `微信公众号` / `贴吧`).

If **官网** has no mp3/srt/opus for that day, it falls back to the same day's **贴吧** files (Aug–Sep transition used interchangeable names). The mapping's `audio_file` points at the resolved opus so play buttons work.

## Alignment rules

**Segment identity** (what is a new play range) is decided from the **spoken
answer opening** — floor (`第N楼` / `N楼`), `下一个问题` + new name/floor, or a
same-person follow-up (`第二个问题` / `下面的问题` / `最后问` / …). Full taxonomy:
[`audio_map/AGENTS.md`](../../audio_map/AGENTS.md). Split PDF-merged cards when
the speaker starts a new numbered unit; do not invent a global time offset.
The answerer's self-answered continuation「昨天还有人问…？」stays in the answer
(never a new segment).

- **2025-11 … 2026-03**: prefer times from `qa/*.txt`, fill gaps via SRT.
- **2025-06 … 2025-09**: SRT ordered fuzzy match against PDF question/answer text.
- Match order per question: **questioner name** (digits → 五七幺/五七一) → question body
  (honorifics stripped) → answer opening → global re-anchor.
- `match_start` returns the cue that *owns* the matched text (not the sliding-window
  start). This avoids ~20s-early starts when the window reaches into later speech
  (e.g. 2025-08-04 贴吧 Q1).
- Unmatched gaps are filled by monotonic interpolation (`notes: interpolated`) so the map has **zero missing** ranges.
- Re-runs skip segments with `locked: true` or `status: "manual"` (unless `--fresh`).
- Hard misses (no SRT at all): `fill_misses.py` retranscribes the session mp3 with [`tool/sense_voice`](../sense_voice/).
- If a session’s SRT is badly out of sync with the opus, force-retranscribe that mp3
  then `align.py --month YYYY-MM --fresh --apply --require-complete`.

## Browser editor

Open [`/audio_map/`](../../audio_map/). Load a month JSON, play ranges, tweak start/end, download or save via GitHub PAT.

## Build integration

**Do not edit `wenda2_ebook/*.html` by hand for play buttons.**

This package only writes the site-root [`audio_map/*.json`](../../audio_map/)
(single SoT since 2026-10-26 — the same files the `/audio_map/` browser editor
reads and writes; the old `tool/word2ebook/data/audio_map/` copy is gone).  
At ebook build time, [`main.py`](../word2ebook/main.py) loads those maps via
`inject_chapters()` on in-memory `Chapter` objects, then
`HTMLGenerator` writes `wenda2_ebook/`. Use:

```bash
cd tool/word2ebook && python3 gen_all.py
# or partial: python3 main.py ... --only-pdf --pdf-start-index 12
```

Segments without a range get no play button; with `--require-complete` maps, every question/opening has a button.
