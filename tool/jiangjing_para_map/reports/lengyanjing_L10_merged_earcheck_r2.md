# L10 merged audio earcheck r2

- mode: root_only_recheck_not_independent_reviewer
- paragraphs: 115/115 initial + 115/115 root review; accept=115, replace=0, note_fix=0
- zero: leading chapter-full-text indices 0–1; COMM never zero
- physical pauses: strict=620, soft=904; ASR chars/timestamps=7884/7871 finite, nonfinite=13 trailing hallucinated chars
- ASR gaps >=2.5s: 2; trailing clip 1775–1800.5 ends at 真正能看見的是你 and contains no closing phrase after that

## Residual earcheck

- i114: only 那@1793.540 and 好@1793.820 begin the audible closing statement; trailing 吧啊那咱們今天就講到這裡吧 13 chars are timestamp-less hallucination, so start=1793.540 contact, conf=0.65, no invented timing.
- All rows accepted from previous/current/next text and exact pause/contact evidence; see adjudication and review JSON for per-row evidence.

## Span audit residuals

- i3: long source SUTRA paragraph with interleaved vernacular and later repeated quote at 27.21–36.45; impossible-rate flag is structural, start=12.809 retained.
- i8/i11: early hits are previous vernacular tails, not current SUTRA starts.
- i32/i88: 下一句 transition exact raw evidence retained.
- i39 span_bad: t_head=665.63 is previous vernacular false hit; actual SUTRA 發@671.030, start=670.850.
- i41 fuzzy-early: actual 讓@687.510 supports contact=687.270; later repeated SUTRA not current start.
- i55: short 我實眼觀 retained at 986.513.
- i114: trailing 13 timestamp-less hallucinated chars excluded; start=1793.540, conf=0.65.
