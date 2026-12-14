# Figure scripts

The scripts that draw Figure 3 (OmniPhysVerifier) and Figure 4 (the head-to-head
benchmark) of the ARC paper. Every number they draw is read from this repository at run
time.

| script | figure | reads |
|---|---|---|
| `fig3_verifier.py` | Figure 3: verdict census (a), refusals by study and named check (b), engine-study coverage (c), interval-aware acceptance (d) | `../sweeps/records.jsonl.gz` through `../sweeps/census.py`; `data/fig3_inputs.json` |
| `fig4_results.py` | Figure 4: per-brief normalized co-design scores (a) | `../benchmark/scores.csv` |

Supporting modules:

| module | role |
|---|---|
| `arcstyle.py` | shared style: Arial, 7/8/10 pt type, hairline axes, Okabe-Ito colours, and a lint that rejects explanatory text inside a figure |
| `arcsheet.py` | the inch-scaled drawing sheet of Figure 3 and its census and check blocks |
| `radialdata.py` | the Figure 3 data loader, with the cross-checks it asserts before drawing |
| `radialgeom.py` | circular-layout primitives for panel (c) |
| `data/fig3_inputs.json` | the 49 engines in nine physics domains, the 38 studies in nine application families, the 1,230 engine-study coverage records, and the hydrogen-crossover interval case of panel (d) |

## Run

```sh
python fig3_verifier.py --out build/
python fig4_results.py  --out build/
```

Each script writes a vector PDF (TrueType fonts embedded) and a 300 dpi PNG to `--out`,
which defaults to `$ARC_FIGURE_DIR` or the working directory.

`fig4_results.py --as-answered <table.csv>` adds panel (b), the as-answered re-score, from
a table with the same columns as `scores.csv`.

Requirements: Python 3.9 or later, matplotlib, numpy, and pandas (Figure 4), with the
Arial font installed.

## Data

`data/fig3_inputs.json` is compiled by the authors from the verifier's engine registry,
study registry and portfolio report, and ships under the repository's data license. The
sweep records and the score table the figures read are described, with their sources, in
`../sweeps/DATA_SOURCES.md` and `../benchmark/DATA_SOURCES.md`.
