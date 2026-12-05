# L7 merged audio earcheck r2

- mode: root_only_recheck_not_independent_reviewer
- paragraphs: 118/118 initial + 118/118 root review; accept=118, replace=0, note_fix=0
- zero: leading chapter-full-text indices 0–2; COMM never zero
- physical pauses: strict=716, soft=1127; ASR chars/timestamps=8839/8839, nonfinite=0
- ASR gaps >=2.5s: 4; no paragraph start depends on an unverified clip timestamp

## Residual earcheck

- i66 and i71: contact boundaries at previous content END, no physical pause between previous END and current own_first.
- All rows accepted from previous/current/next text and exact pause/contact evidence; see adjudication and review JSON for per-row evidence.

## Span audit residuals

- i4 span_bad: t_head=27.12 is previous “這本書的” false hit; actual SUTRA 阿@32.340, start=31.835 accepted.
- i24 unknown: short “若有體者” weak coverage; previous 看 END=405.710 and own 所@405.890 support start=405.869.
- i41 unknown: ASR garbles SUTRA; previous 下一句 END=637.370 and own 他@638.180 support start=637.997.
