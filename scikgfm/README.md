# SciKGFM

SciKGFM is the knowledge-graph foundation model of the Autonomous Research Compiler (ARC). It
completes relations and suggests mechanism paths over a compiled state, and returns ranked relations
and explanation paths above its own label-free confidence gate. It is not a device oracle: physical
verdicts come from the verification stage, not from SciKGFM.

The model is 168,705 parameters, hidden dimension 64, six layers per sub-model, and uses the
[ULTRA](https://github.com/DeepGraphLearning/ULTRA) architecture unmodified, which isolates the
pretraining corpus as the sole experimental variable. Six fold checkpoints ship here, one per fold of
the rotation; any newly compiled graph is scored by a single forward pass with zero retraining,
completing in 0.8 s.

This directory holds the model code, the public data pipeline, the six-fold pretraining recipe, the
confidence-gated evaluation protocol and the six checkpoints. It distributes no graph data.

## Pretraining panel

| | |
|---|---:|
| Graphs | 150 |
| Triples | 121,674,080 |
| Graph size range | 1,794 to 10,360,892 triples |
| Topology layers | 73 near / 36 bridge / 40 far / 1 target |
| Domain tags | 129 |
| Folds | 6, each holding out 25 graphs |
| Per-fold mixture | 118 to 121 graphs |
| Target edges loaded per fold | 8.03M to 8.47M |
| Entities loaded per fold | 5.67M to 6.21M |
| Relation types per fold | 1,926 to 3,511 |

**149 of the 150 graphs are buildable with the scripts in `data_pipeline/`.** The 150th, the
field-effect sensor device graph of the `target` layer (46,454 triples, held out by fold F), is not
public and has no build script here. Folds A through E carry it in their training mixture; fold F
does not. Every source URL, license and build script is listed in
[`DATA_SOURCES.md`](DATA_SOURCES.md), and the full per-graph panel with its evaluation columns is in
[`results/panel_150_graphs.csv`](results/panel_150_graphs.csv).

Pretraining hyperparameters are frozen in [`configs/folds.json`](configs/folds.json): graph-uniform
multigraph collator, 300,000 steps, batch 8, 32 negatives, AdamW at learning rate 5e-4, adversarial
temperature 1, a 100,000-edge cap per graph, seed 1. Near-twin graph groups are kept out of the
mixture of any fold that holds one of them out, so a near-duplicate cannot leak a held-out graph back
into training.

## Results

All evaluation cells are zero-shot: each graph is scored by the one fold checkpoint that never saw it
during training, at full context with no inference-time edge cap, under a protocol locked before the
sweep and applied identically to SciKGFM and to every comparator. Cross-boundary overlap between each
fold's training mixture and each graph's evaluation split is measured directly: 6,431 overlapping
triples out of 5,811,715 (0.1107%) per graph, stripped identically from SciKGFM and every comparator
before scoring.

**Zero-shot ranking across 150 graphs.** Median MRR 0.322 (0.3224) and Hits@10 0.4614, against a
median candidate pool of 38,310 entities per graph.

| Pretraining corpus | Median MRR | Median Hits@10 |
|---|---:|---:|
| SciKGFM (150 graphs) | 0.3224 | 0.4614 |
| ULTRA 50-graph comparator | 0.3069 | 0.4595 |
| ULTRA 3-graph comparator | 0.3135 | 0.4629 |

**Confidence gate.** Over 36,560 held-out queries spanning all 150 graphs, pooled MRR is 0.364
(0.3643). Ranking those same predictions by the softmax entropy of the top-twenty score distribution,
a label-free signal available at inference, lifts MRR on the retained subset to 0.951 at 10% coverage
and 0.995 at 5% coverage. The top-1-minus-top-2 margin tracks closely at 0.928 and 0.991. Two nulls
bound the gain: random ordering stays flat at 0.362 to 0.367, and ordering strictly by candidate-set
size, a pure difficulty proxy, reaches only 0.675 at 10% coverage, leaving a +0.276 margin that model
confidence captures. Full curve: [`results/risk_coverage.csv`](results/risk_coverage.csv).

**Frontier reranking and the agreement gate.** Three frontier-model vendors rerank SciKGFM's
top-20 candidates on all 150 graphs at 300 queries per graph, with the retriever's ranking as the
paired control. Across the full panel the unconditional median shifts are near zero: +0.0014, +0.0097
and +0.0100, improving 78, 89 and 86 of 150 graphs. In the high-accuracy band where SciKGFM is
strongest (base MRR 0.68 to 0.84, eleven graphs covering nanomaterials, electrocatalysis,
electrolyzers, fuel cells and process design), unconditional reranking is destructive in **all 33 of
33 graph-vendor cells**, with per-vendor medians of -0.208, -0.189 and -0.182 and a worst case of
-0.382 ([`results/rerank_strong_band.csv`](results/rerank_strong_band.csv)).

A label-free per-query agreement gate reverses this. Each vendor scores every query twice, once with
candidates in retriever order and once reversed, and the reranking is accepted only when both
presentations select the identical top candidate; otherwise the system falls back to SciKGFM's
ordering. The rule consults neither ground-truth labels nor SciKGFM's internal scores. Over 19,710 to
19,725 comparable query pairs per vendor, the two passes agree on 65.1%, 66.6% and 70.1% of queries,
and the gate moves every vendor's mean per-graph delta-MRR into positive territory
([`results/agreement_gate.csv`](results/agreement_gate.csv)).

| Reranker | Agreement | Mean delta, always accept | Mean delta, gated | Graphs improved |
|---|---:|---:|---:|---:|
| deepseek-v4-flash | 65.1% | -0.01105 | +0.02054 | 80 to 98 |
| gpt-5.6-terra | 66.6% | +0.00057 | +0.02462 | 91 to 108 |
| gemini-3.5-flash | 70.1% | -0.00265 | +0.02123 | 84 to 102 |

A frontier model placed behind a per-query acceptance gate gains consistently where unconditional
ensembling degrades the strongest domains, at the scale of a single ranked list.

Numbers above follow the paper, Section 4.4 and Appendix A.21. The CSVs in `results/` carry the same
tables cell by cell.

## Layout

```
scikgfm/            model, inference and the prediction CLI
training/           fold definitions, split builder, overlap filter, pretraining driver
evaluation/         zero-shot panel, query panel, top-m dump, confidence gate, agreement gate
data_pipeline/      download and build scripts for the 149 public panel graphs
third_party/ULTRA/  vendored ULTRA (MIT) with the changes recorded in NOTICE.md
checkpoints/        the six fold checkpoints and SHA256SUMS
configs/folds.json  fold membership and frozen pretraining hyperparameters
results/            the result tables of Section 4.4 and Appendix A.21 as CSV
DATA_SOURCES.md     source URL, license and build script for every panel graph
```

Paths come from environment variables, with repo-relative defaults:

| Variable | Default | Holds |
|---|---|---|
| `SCIKGFM_DATA` | `./data` | raw downloads, processed graphs, splits, ULTRA-format datasets |
| `SCIKGFM_CKPT_DIR` | `./checkpoints` | fold checkpoints |
| `SCIKGFM_RESULTS` | `$SCIKGFM_DATA/results` | evaluation output (the paper tables in `./results` are never overwritten) |
| `SCIKGFM_REBUILD_DIR` | `./checkpoints_rebuild` | checkpoints written by `training/` (the released checkpoints are never overwritten) |
| `SCIKGFM_CONTACT_EMAIL` | empty | polite-pool contact sent to Crossref and similar APIs |

## Install

```bash
pip install -r requirements.txt
```

The stack is ULTRA's: `torch`, `torch-geometric`, `torch-scatter`, `easydict`, `pyyaml`, `jinja2`,
plus `numpy`, `pandas`, `pyarrow` and `requests` for the data pipeline. ULTRA's `rspmm` message-passing
kernel is JIT-compiled on first use, so a C++ toolchain and `ninja` are required; a CUDA build is
compiled when a GPU is present. Per-source extras for individual harvest scripts are listed in
[`data_pipeline/README.md`](data_pipeline/README.md).

## Quickstart

Score one query against a graph in ULTRA format or a plain triples TSV:

```bash
export SCIKGFM_CKPT_DIR=$PWD/checkpoints

python -m scikgfm.predict --tsv path/to/triples.tsv \
    --fold A --head "mof:zif-8" --relation contains_element --topk 20

python -m scikgfm.predict --dataset $SCIKGFM_DATA/ultra/zif_orr__tgt \
    --fold B --head "zif_orr:2" --relation has_half_wave_potential --topk 20

python -m scikgfm.predict --tsv path/to/triples.tsv \
    --fold A --head "mof:zif-8" --relation contains_element --explain "elem:zn"
```

`--fold` takes `A` through `F` or a checkpoint path. Pick the fold that holds your graph out when the
graph is in the panel (`zif_orr` is held out by fold B); `configs/folds.json` and
`results/panel_150_graphs.csv` both record which fold that is. Every ranking carries
`top_k_entropy`, the softmax entropy of the top-k score distribution that the confidence gate
thresholds. `--explain CANDIDATE` returns the weighted relation paths that drive the score of one
candidate instead of a ranking. From Python:

```python
from scikgfm.model import load_model
from scikgfm.inference import load_tsv, predict

model = load_model("A")
graph = load_tsv("path/to/triples.tsv")
out = predict(model, graph, head=graph.ent_text.index("mof:zif-8"),
              rel=graph.rel_text.index("contains_element"), topk=20)
```

## Reproducing the panel

```bash
# 1. Build graphs (per graph; see data_pipeline/README.md)
python -m data_pipeline.run --list
python -m data_pipeline.harvest_zeosyn
python -m data_pipeline.validate_kg zeosyn

# 2. Relation-stratified, id-disjoint 80/10/10 splits, seed 20260609,
#    graphs capped at 250k edges before splitting, then converted to ULTRA's input format
python training/build_splits.py --all
python training/to_ultra.py --all-targets

# 3. Cross-boundary overlap filter, per fold
python training/crossboundary_dedup.py --fold A

# 4. Six-fold pretraining with the frozen mixtures and hyperparameters
bash training/pretrain_all_folds.sh

# 5. Zero-shot full-context panel, fold-isolated, plus comparators
python evaluation/run_zero_shot_panel.py --device cuda \
    --comparator ultra_50g=path/to/ultra_50g.pth --comparator ultra_3g=path/to/ultra_3g.pth
python evaluation/collect_zero_shot.py

# 6. Confidence gate: query panel (seed 20260726, 150 test triples x 2 directions
#    per graph = 36,560 queries), top-20 dump, risk-coverage curve
python evaluation/build_queries.py
python evaluation/dump_topm.py --all
python evaluation/confidence_gate.py
```

Steps 1 and 2 reproduce 149 of the 150 graphs. A fold checkpoint trained on the public 149 is not
bit-identical to the one shipped here, because folds A through E of the published checkpoints include
the non-public target graph; `training/scikgfm_pretrain.py` drops it from the mixture automatically
and reports the reduced graph count.

The reranking study (Appendix A.21.3, Tables A41 and A42) needs reranked candidate lists from a
frontier vendor. The vendor drivers are not part of this repository. `evaluation/agreement_gate.py`
documents the per-graph JSON that it and `evaluation/rerank_effect.py` consume, so any reranker can be
evaluated under the same gate:

```bash
python evaluation/rerank_effect.py --run vendorA=DIR_A --run vendorB=DIR_B
python evaluation/agreement_gate.py --forward-dir DIR_FWD --reversed-dir DIR_REV --name vendorA
```

## Checkpoints

Each checkpoint is a full training state (model weights plus optimizer state) of about 2.1 MB and
holds the same 168,705 model parameters. The `.manifest.json` beside each one records its training
mixture and signature.

| Fold | File | Held out | SHA-256 |
|---|---|---:|---|
| A | `scikgfm_A_full.pth` | 25 | `7e23e7e10fbd6dd178efa9317fbcfa45ba496c3b35528e5445d1e10a9b625de5` |
| B | `scikgfm_B_full.pth` | 25 | `c09760f911c64755ed488efaea3426fa1d8579f4468a1a0afd55d1b77c5e0f2e` |
| C | `scikgfm_C_full.pth` | 25 | `9fefae1320d79d60a524d5f8ca64d4857233613a39667eac56a8114058124d96` |
| D | `scikgfm_D_full.pth` | 25 | `5c28e028a21d86d1a24eb210b993ff94973bae4b4d690724f7db52eee24c8ef9` |
| E | `scikgfm_E_full.pth` | 25 | `e0811da663adb9603f024be00f37e6fb6abec2f26e1d334daf7c9316610b4455` |
| F | `scikgfm_F_full.pth` | 25 | `a38ddcc0c18551207784ecad23d7e211141506da7518a869f55ac51a209c4421` |

```bash
cd checkpoints && shasum -a 256 -c SHA256SUMS
```

## Attribution

The architecture, the training loop and the filtered ranking protocol are ULTRA's, vendored under its
[MIT license](third_party/ULTRA/LICENSE) in `third_party/ULTRA/`, with the upstream commit, the citation and the complete list of
local changes in [`third_party/ULTRA/NOTICE.md`](third_party/ULTRA/NOTICE.md) and
[`SCIKGFM_CHANGES.patch`](third_party/ULTRA/SCIKGFM_CHANGES.patch). The changes are additive: a graph
registry, fallbacks for degenerate evaluation splits, and a rank-export hook.

> Mikhail Galkin, Xinyu Yuan, Hesham Mostafa, Jian Tang, Zhaocheng Zhu.
> *Towards Foundation Models for Knowledge Graph Reasoning.* ICLR 2024.
> [arXiv:2310.04562](https://arxiv.org/abs/2310.04562)

Each panel graph is the work of its upstream source. `DATA_SOURCES.md` credits every one and records
its license; 20 sources are marked **check terms before use**, and ShareAlike sources are marked as
such. Read the upstream terms before redistributing data derived from them.

## Citation

> Rui Ding, Junhong Chen, Yuxin Chen.
> *The Autonomous Research Compiler for Physics-Verified Device Design.*
