# L9 merged audio earcheck r2

- mode: root_only_recheck_not_independent_reviewer
- paragraphs: 108/108 initial + 108/108 root review; accept=108, replace=0, note_fix=0
- zero: leading chapter-full-text indices 0–2; COMM never zero
- physical pauses: strict=668, soft=1053; ASR chars/timestamps=8652/8643 finite, nonfinite=9 trailing hallucinated chars
- ASR gaps >=2.5s: 2; trailing clip 1995–2018.5 contains no closing phrase after 九次第定都不能解脫啊

## Residual earcheck

- i107: only 好@2017.950 and 了@2018.050 are audible; trailing 這一期就講到這裡吧 9 chars are timestamp-less hallucination, so start=2017.610 contact, conf=0.65, no invented timing.
- All rows accepted from previous/current/next text and exact pause/contact evidence; see adjudication and review JSON for per-row evidence.

## Span audit residuals

- i19: short 佛言咄 no probe; boundary retained at 265.743.
- i20/33/35/44/46/50/54/66/75: weak ASR or short spans; raw previous/current/next evidence supports retained boundaries.
- i61: low coverage but previous 完 END=1048.620 and 如@1048.800 direct contact.
- i67 span_bad: t_head=1197.36 is previous vernacular false hit; actual SUTRA 有@1203.090, start=1202.865.
- i59 batch early: next repeated 何@1024.440 is not this paragraph start; actual 告@1005.670 supports contact=1004.890.
