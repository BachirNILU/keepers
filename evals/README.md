# Evaluations

`python evals/run.py` (add `--visual` for search) builds the generated demo shoot, imports it,
and checks culling, the injection guard and visual search against fixed thresholds. It exits
non-zero if any check fails; CI runs the core set on every push.

Each run writes `results/eval_<kind>_<time>.json` with the commit, the prompt version and every
number. The images are drawn by code: these results show the logic works as designed, not how
well Keepers matches a photographer's taste. That is measured in the app, under Quality, on the
photographer's own decisions.
