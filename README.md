# Autonomous Research Compiler (ARC)

[![arXiv](https://img.shields.io/badge/arXiv-2612.08604-b31b1b.svg)](https://arxiv.org/abs/2612.08604)

<p align="center">
  <img src="docs/images/arc_closed_loop.png" alt="ARC system topology: the orchestrator dispatches work to Globus, DToR, Sci-Expert, the device twin, SciKGFM and OmniPhysVerifier, with calls and span-hours per module" width="100%">
</p>
<p align="center">
  ARC's closed research loop: the orchestrator dispatches work to six specialist modules and OmniPhysVerifier alone returns verdicts, shown with each module's calls and span-hours (paper, Figure 1).
</p>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/benchmark_scores.png" alt="Mean physics-refereed co-design score on 25 problems: ARC 94.71, gpt-5.6-sol 74.38, claude-fable-5 70.30" width="100%"><br>
      On the same 25 co-design problems refereed by the same physics engines, ARC scores 94.71 against 74.38 for <code>gpt-5.6-sol</code> and 70.30 for <code>claude-fable-5</code>, and neither frontier model abstained once in 50 responses.
    </td>
    <td width="50%" align="center">
      <img src="docs/images/verifier_census.png" alt="OmniPhysVerifier verdict census over 11,574 swept records beside the ordered decision rule" width="100%"><br>
      OmniPhysVerifier's 49 fail-closed engines across nine physics domains return 9,962 <code>supported</code> verdicts over 11,574 swept records, and every <code>out_of_scope</code> and <code>contradicted</code> verdict names the check behind it.
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="docs/images/codesign_new_bests.png" alt="Verified new best designs: 4.04x deliverable methane, 1.825 C sustained battery rate, 33.3x certified PEM electrolyzer turndown" width="100%"><br>
      Widening the declared candidate space yields verified new best designs on 7 of the 25 co-design studies, including a 33.3× jump in certified PEM electrolyzer turndown.
    </td>
  </tr>
</table>

Paper: *The Autonomous Research Compiler for Physics-Verified Device Design*,
[arXiv:2612.08604](https://arxiv.org/abs/2612.08604).

The Autonomous Research Compiler (ARC) compiles 1,388,735 full-text scientific papers into
5,550,692 typed device graphs and runs a physics-verified closed research loop over them.
Before reading any paper, ARC fixes a schema of 13 device families, 93 device architectures,
231 component roles and 22 shared physical relations, and its compiler emits only
schema-admissible graphs. Over those graphs, an orchestrator allocates compute across six
specialist modules, a single universal device twin trained across all 93 architectures ranks
component substitutions, and 49 fail-closed physics engines hold sole authority to certify or
reject scientific claims. No claim stands without executable physics verification. Across 25
computational co-design problems refereed by physics engines, ARC scores 94.71 against 74.38
and 70.30 for two frontier models equipped with web search and code execution, and in all 50
responses neither frontier model abstained once.

This repository releases the scientific components of ARC: the physics verifier and its 38
registered studies, the frozen device schema, the physics-refereed benchmark, the sweep
records behind the verdict census, the figure scripts, the knowledge-graph foundation model,
and the evaluation of the adapted chemistry critic.

## Contents

| Directory | Content |
|---|---|
| [`verifier/`](verifier/) | **OmniPhysVerifier.** The result contract and its fail-closed verdict rule, 49 registered engines across 9 physics domains with one worker each, the PhysLite analytic screen, the router and typed workflow planner, golden cases, the self test, and the 38 registered co-design studies with their decision summaries. |
| [`schema/`](schema/) | **The frozen device schema v5.0.2.** 13 device families, 93 device architectures, 231 component roles, 22 shared relations and 7,716 domain–range rules, as one JSON specification, its machine-readable contract and the 93 expanded architecture templates. `verify_counts.py` recomputes the schema counts reported in the paper. |
| [`benchmark/`](benchmark/) | **The physics-refereed co-design benchmark.** The 25 design briefs, the unedited answers of two frontier models, and the score table behind every reported mean. |
| [`sweeps/`](sweeps/) | **Sweep records.** 18,236 verifier records from the widened parameter sweeps (11,574 local, 6,662 GPU), with `census.py` recomputing the verdict census and the named-check tables. |
| [`figures/`](figures/) | **Figure scripts.** Figures 3 and 4 of the paper, drawn from `sweeps/` and `benchmark/` at run time. |
| [`scikgfm/`](scikgfm/) | **SciKGFM.** The knowledge-graph foundation model: model and inference code, the build scripts for the 149 public panel graphs, the six-fold pretraining recipe, the confidence-gated evaluation, and the fold-F checkpoint. |
| [`sci_expert/`](sci_expert/) | **Sci-Expert.** The training recipe, the three-stage grading code and the results on 54 held-out benchmarks for the LoRA-adapted chemistry critic `Qwen3.5-9B-Sci`. |

The universal device twin (model, weights, and training pipeline) and the literature compiler are not part of this release.

## Quick start

Each directory has its own README. The commands below run from the repository root with
Python 3.9 or later and the standard library only.

```sh
python3 schema/verify_counts.py --failures      # schema counts against the paper
python3 benchmark/score_summary.py              # benchmark means, outcome bands, abstentions
python3 sweeps/census.py                        # verdict census over the 18,236 sweep records
python3 scikgfm/training/scikgfm_folds.py --check   # the six-fold rotation of the 150-graph panel
python3 sci_expert/grade.py --help              # the three-stage grading ladder

cd verifier
python3 src/lane.py engines                     # the 49 registered engines
python3 studies/verify.py --check-index         # the 38-study registry
(cd physlite && python3 test_physlite.py)       # the Tier -1 analytic screen
```

Running the engines themselves needs the solver environments listed in
[`verifier/ENVIRONMENTS.md`](verifier/ENVIRONMENTS.md); an engine whose solver or input is
absent returns `inconclusive` or `out_of_scope` and names what is missing. The figure scripts
need matplotlib, numpy and pandas. SciKGFM inference and pretraining need the ULTRA stack in
[`scikgfm/requirements.txt`](scikgfm/requirements.txt).

```sh
python3 figures/fig3_verifier.py --out build/
python3 figures/fig4_results.py  --out build/

pip install -r scikgfm/requirements.txt
cd scikgfm && python -m scikgfm.predict --tsv path/to/triples.tsv \
    --fold F --head "mof:zif-8" --relation contains_element --topk 20
```

## Related repositories

| Repository | Relation to ARC |
|---|---|
| [RAPIDS](https://github.com/ruiding-uchicago/RAPIDS) | Predecessor of OmniPhysVerifier: guarded, reliability-aware routing for atomistic interaction screening, which OmniPhysVerifier generalizes into one registry contract across 49 physics engines. |
| [DToR](https://github.com/ruiding-uchicago/DToR) | Deep Tree of Research, the hierarchical deep literature retrieval module that ARC's orchestrator calls for evidence expansion in every closed loop. |
| [T3_FET_sensor](https://github.com/ruiding-uchicago/T3_FET_sensor) | Text–Twin–Translation (T³), the single-family field-effect device twin. ARC's schema embeds its FET template as one of the 93 architectures, and the paper compares against it on the field-effect family. |

## Citation

```bibtex
@misc{ding2026arc,
  title         = {The Autonomous Research Compiler for Physics-Verified Device Design},
  author        = {Ding, Rui and Chen, Junhong and Chen, Yuxin},
  year          = {2026},
  eprint        = {2612.08604},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  doi           = {10.48550/arXiv.2612.08604},
  url           = {https://arxiv.org/abs/2612.08604}
}
```

Citation metadata is in [`CITATION.cff`](CITATION.cff).

## License

- Code and documentation: MIT, see [`LICENSE`](LICENSE).
- Data: CC BY 4.0, see [`LICENSE-DATA`](LICENSE-DATA), which lists the data paths (the
  schema, the benchmark briefs, answers and scores, the sweep records, the figure inputs, the
  SciKGFM fold configuration and result tables, and the verifier's study registry, decision
  summaries and candidate tables).
- SciKGFM fold-F checkpoint: CC BY-SA 4.0, because its pretraining mixture includes
  ShareAlike sources (see [`LICENSE-DATA`](LICENSE-DATA)).
- Third-party code and data keep the licenses of their sources, listed in
  [`THIRD_PARTY.md`](THIRD_PARTY.md).
