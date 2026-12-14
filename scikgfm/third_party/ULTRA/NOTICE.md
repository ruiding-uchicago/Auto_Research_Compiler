# ULTRA (vendored)

SciKGFM uses the unmodified ULTRA architecture. This directory vendors the ULTRA source so the
SciKGFM code runs without a separate checkout.

- Upstream: https://github.com/DeepGraphLearning/ULTRA
- Commit: `427966ad8ed60420eef034063d44f3153addff90` (2025-02-02)
- License: MIT, Copyright (c) 2023 MilaGraph. The full text is in [`LICENSE`](LICENSE) and applies
  to every file in this directory.
- Paper: M. Galkin, X. Yuan, H. Mostafa, J. Tang, Z. Zhu. *Towards Foundation Models for Knowledge
  Graph Reasoning.* ICLR 2024. arXiv:2310.04562.

## Files included

| Path | Origin |
|---|---|
| `ultra/` | upstream `ultra/` package, with one additive change to `datasets.py` and a comment-only character fix in `models.py` and `base_nbfnet.py` |
| `script/run.py` | upstream `script/run.py`, with additive changes listed below |
| `LICENSE` | upstream license, verbatim |

Upstream configs, checkpoints, assets and the other `script/` entry points are not vendored. The
released ULTRA checkpoints (`ultra_3g.pth`, `ultra_4g.pth`, `ultra_50g.pth`) used as comparators
are available from the upstream repository.

## Changes made for SciKGFM

The diff of changes 1 to 4 against the upstream commit is in [`SCIKGFM_CHANGES.patch`](SCIKGFM_CHANGES.patch).
Changes 1 to 4 are additive and change 5 touches comments only; the model, the layers, the loss and
the ranking code are untouched.

1. `ultra/datasets.py`: `SCIKGFM_REGISTRY` and `register_scikgfm_dataset()` register scientific
   graphs at runtime, and `JointDataset` resolves graph names through that registry. Benchmark graph
   names resolve exactly as upstream.
2. `script/run.py`, `train_and_validate()`: when no validation epoch produces a finite metric, the
   most recent checkpoint is loaded instead of a missing file.
3. `script/run.py`, `test()`: an empty evaluation split returns NaN metrics instead of failing.
4. `script/run.py`, `test()`: when `cfg.task.export_ranks_to` is set, the per-query ranks, the query
   identity `(h, r, t, direction)` and a range-restricted rank are written to that JSON path. The
   option is off by default and does not change any reported metric.
5. `ultra/models.py` (lines 100, 200, 273) and `ultra/base_nbfnet.py` (line 145): in four end-of-line
   shape comments, the full-width closing parenthesis (U+FF09) is replaced by an ASCII `)`. Comments
   only; no code changes.
