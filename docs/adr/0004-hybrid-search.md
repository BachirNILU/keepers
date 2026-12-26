# 4. Search filters first, then fuses words and looks with RRF

**Context.** Photographers search by gear and dates ("85mm 2025 picks") as much as by content
("fog over water"). Pure vector search ignores the first; pure keyword search needs captions.

**Decision.** Parse filters out of the query and apply them in SQL before ranking. Rank the rest
with BM25 over text fields and, optionally, CLIP image-text similarity. Fuse the two rankings
with Reciprocal Rank Fusion (k = 60). A visual match must fit the query better than the neutral
caption "a photo" (margin 0.01) and stay within 0.04 of the best match.

**Consequences.** Filters are exact, ranking never wastes effort on excluded photos, and RRF needs
no calibration between BM25 and cosine scores. A first version used a fixed similarity floor
(0.25) set on the generated shoot; on real photos it hid true matches (which score 0.23-0.29), so
the cut now compares each photo with a neutral caption instead. `evals/run.py --visual` checks it.
