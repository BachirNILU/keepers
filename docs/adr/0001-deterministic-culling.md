# 1. Culling is decided by measurable rules, not a model

**Context.** A culling tool must say why a frame is flagged, give the same answer twice, and run
on a laptop at hundreds of photos a minute. Aesthetic models can't explain themselves and vary by
version and prompt.

**Decision.** Focus (tiled Laplacian variance), clipping, burst grouping (time + perceptual hash)
and duplicates decide the suggestion. Every threshold is a setting. Models are used for language
only.

**Consequences.** Suggestions are explainable, reproducible and fast, and the tests can assert
exact results. The rules don't judge composition or expression; that stays with the photographer,
and the Quality screen measures how well the rules agree with them.
