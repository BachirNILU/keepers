# 4. Search filters first, then fuses words and looks with RRF

**Context.** Photographers search by gear and dates ("85mm 2025 picks") as much as by content
("fog over water"). Pure vector search ignores the first; pure keyword search needs captions.

**Decision.** Parse filters out of the query and apply them in SQL before ranking. Rank the rest
with BM25 over text fields and, optionally, CLIP image-text similarity. Fuse the two rankings
with Reciprocal Rank Fusion (k = 60). Visual matches must reach 0.25 similarity and stay within
0.04 of the best.

**Consequences.** Filters are exact, ranking never wastes effort on excluded photos, and RRF needs
no calibration between BM25 and cosine scores. The similarity cut-offs were set on the generated
shoot and `evals/run.py --visual` checks them; they may need tuning on real libraries.
