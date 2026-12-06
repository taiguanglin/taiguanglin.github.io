# L14 merged audio earcheck r2

- mode: root_only_recheck_not_independent_reviewer
- paragraphs: 119/119 initial + 119/119 root review; accept=119, replace=0, note_fix=0
- zero: leading chapter-full-text indices 0–5; COMM never zero
- physical pauses: strict=529, soft=953; ASR chars/timestamps=8292/8281 finite, nonfinite=11 trailing hallucinated chars
- ASR gaps >=2.5s: 0; trailing clip 1853–1879 ends at 把原因都歸還過去 and contains no closing phrase after that

## Residual earcheck

- i118: only 好了今天就講到這裡吧 audible start; trailing 而已好今天就講到這裡吧 11 chars are timestamp-less hallucination, so start=1877.860 contact, conf=0.65, no invented timing.
- All rows accepted from previous/current/next text and exact pause/contact evidence; see adjudication and review JSON for per-row evidence.

## Span audit residuals

- i13/i18/i30/i43/i64/i66/i94/i98/i102: short SUTRA/COMM or previous-vernacular false hits; exact own_first/contact evidence retained.
- i70 span_bad: t_head=1218.84 is previous 常駐 false hit; actual SUTRA 下@1225.750, start=1225.110.
- i77/i101 tiny: single-character 郁 short spans retained.
- i118: trailing 11 timestamp-less hallucinated chars excluded; start=1877.860, conf=0.65.
