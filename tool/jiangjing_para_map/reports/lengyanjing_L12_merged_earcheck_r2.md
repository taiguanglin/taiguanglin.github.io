# L12 merged audio earcheck r2

- mode: root_only_recheck_not_independent_reviewer
- paragraphs: 105/105 initial + 105/105 root review; accept=105, replace=0, note_fix=0
- zero: leading chapter-full-text indices 0–1; COMM never zero
- physical pauses: strict=475, soft=903; ASR chars/timestamps=8344/8335 finite, nonfinite=9 trailing hallucinated chars
- ASR gaps >=2.5s: 0; trailing clip 1898–1924 ends at 我們肉身還有我們 and contains no closing phrase after that

## Residual earcheck

- i104: only 好了這一期就講到這裡後面的內 audible; trailing 容就下一期接著講吧 9 chars are timestamp-less hallucination, so start=1920.680 contact, conf=0.65, no invented timing.
- All rows accepted from previous/current/next text and exact pause/contact evidence; see adjudication and review JSON for per-row evidence.

## Span audit residuals

- i13/i23/i36/i40/i42/i46/i59/i65/i67/i73/i77/i79/i85/i88/i94/i96: short SUTRA or previous-vernacular false hits; exact own_first/contact evidence retained.
- i90 span_bad: t_head=1525.47 is previous 聽過 false hit; actual SUTRA 既@1531.970, start=1530.728.
- i100: short 那麼和前面的比較 contact=1795.340 retained.
- i104: trailing 9 timestamp-less hallucinated chars excluded; start=1920.680, conf=0.65.
- i101 amendment: previous 較@1810.900–1811.190, current 然@1811.730, strict 1811.134417–1811.528479 midpoint=1811.331448; corrected from erroneous 1796.180.
