# Sci-Expert (`Qwen3.5-9B-Sci`)

Sci-Expert is the adapted chemistry critic of the Autonomous Research Compiler (ARC). It is a
LoRA adaptation of `Qwen/Qwen3.5-9B` trained on ARC's corpus products. Inside the closed loop it
returns sub-minute terminology, constraint and plausibility critique at a 17.0 s median latency,
firing in parallel with the other fast-triage modules on every iteration. It guides inquiry and
plausibility review; claim authorization stays with OmniPhysVerifier.

This directory holds the evaluation protocol, the grading code (`grade.py`) and the results
reported in the ARC paper (Section 4.4 and Appendix A.20). Model weights are not included.

## Training recipe

| | |
|---|---|
| Base model | `Qwen/Qwen3.5-9B` |
| Adaptation | LoRA (low-rank adaptation) |
| Training mixture | 1,232 M tokens |
| Exposures | four to twelve per layer |
| Adaptation cost | ~$9 K |

The mixture combines five layers of ARC corpus products:

1. paper-level cover cards across the full corpus;
2. the methods and results prose of 100,000 papers;
3. extracted claims;
4. narrativized paper-level graphs;
5. fabrication and conflict records.

The 54 evaluation benchmarks are excluded from training.

## Evaluation protocol

The held-out split contains 2,479 items drawn from 54 source benchmarks. All six models answer
the identical input file at temperature 0 with no output cap, each under a single fixed serving
configuration throughout the sweep. Every accuracy, margin and test below is computed on the
2,364-item intersection where all six models returned a gradeable response.

Every model is graded with the same three-stage ladder:

1. **Normalized exact match.** The parser extracts the final `\boxed{}` span if present, strips
   `$`, `\left` and `\right`, unwraps `\text{}`, removes whitespace, commas and any trailing
   period, lowercases the result, and compares it directly with the normalized gold string.
2. **Tail hit.** A gold string that normalizes to at most 20 characters is accepted when it
   appears within the normalized last 300 characters of the response.
3. **Equivalence judge.** `google/gemma-4-26b-a4b-it` at temperature 0 receives the question
   truncated to 1,200 characters, the reference answer truncated to 600 characters, and the last
   1,200 characters of the candidate response, and outputs a single word indicating equivalence
   regardless of formatting or length.

**Exact match** combines stages 1 and 2, deterministic string logic with no model in the loop.
**Judge-assisted** grading runs all three stages. Unparseable judge verdicts are scored
incorrect: 0.00% of items for the comparison model, 0.13% for `openai/gpt-oss-20b` and
`mistralai/ministral-8b-2512`, 0.25% for `microsoft/phi-4`, 0.68% for Sci-Expert, and 2.62% for
the base model.

## Results

On the 2,364 shared items:

| Model | Judge-assisted | Exact match |
|---|---:|---:|
| **Sci-Expert** (`Qwen3.5-9B-Sci`) | 1,728 (73.1%) | **1,325 (56.0%)** |
| `deepseek-ai/DeepSeek-V4-Flash-0731` (comparison) | **1,796 (76.0%)** | 1,112 (47.0%) |
| `Qwen/Qwen3.5-9B` (base) | 1,504 (63.6%) | 950 (40.2%) |
| `openai/gpt-oss-20b` | 1,567 (66.3%) | 933 (39.5%) |
| `microsoft/phi-4` | 1,446 (61.2%) | 873 (36.9%) |
| `mistralai/ministral-8b-2512` | 1,369 (57.9%) | 829 (35.1%) |

Under judge-assisted grading, the 9 B adapted model attains 96.2% of the frontier comparator's
accuracy. Under exact match, the criterion automated downstream parsing requires, it leads that
comparator by 9.0 points and every other model in the panel by 15.9 to 21.0 points.

Benchmark by benchmark, Sci-Expert matches or exceeds the frontier comparator on 29 of 54
benchmarks under judge-assisted grading and on 46 of 54 under exact match, and matches or
exceeds both same-class models (the 9 B base and the 8 B comparator) on 38 of 54. Under
judge-assisted grading it records 27 wins, 15 ties and 12 losses against its base, and 24 wins,
21 ties and 9 losses against `mistralai/ministral-8b-2512`. The largest gains over the base come
on benchmarks with strict answer formats: +53.8 points on `moleculariq`, +46.5 on
`chemcotbench`, +26.8 on `sciassess`, +21.9 on `atmossci-bench`, +19.2 on `genome-bench` and
+17.0 on `biomaze`.

### Answer discipline

The gap between the two calibrations measures answer discipline. Sci-Expert earns 1,325 of its
1,728 judge-assisted points (76.7%) from deterministic string matching alone, compared with
61.9% for the frontier comparison model and 59.5% to 63.2% for the four off-the-shelf
comparators. Among the 1,525 items that both Sci-Expert and the comparison model solve under
judge-assisted grading, 234 are machine-readable from Sci-Expert alone versus 27 from the
comparison model alone. Downstream ARC modules consume Sci-Expert's answers directly, without an
intermediate parsing model.

### Paired item-level comparisons

Exact two-sided binomial test on the discordant items.

| Comparator | Calibration | Both correct | Sci-Expert only | Comparator only | Neither | Margin (pt) | p |
|---|---|---:|---:|---:|---:|---:|---:|
| `deepseek-ai/DeepSeek-V4-Flash-0731` (comparison) | Judge-assisted | 1,525 | 203 | 271 | 365 | −2.9 | 2.1e-03 |
| `deepseek-ai/DeepSeek-V4-Flash-0731` (comparison) | Exact match | 975 | 350 | 137 | 902 | **+9.0** | **1.5e-22** |
| `Qwen/Qwen3.5-9B` (base) | Judge-assisted | 1,348 | 380 | 156 | 480 | +9.5 | 1.4e-22 |
| `Qwen/Qwen3.5-9B` (base) | Exact match | 867 | 458 | 83 | 956 | +15.9 | 8.1e-64 |
| `openai/gpt-oss-20b` | Judge-assisted | 1,398 | 330 | 169 | 467 | +6.8 | 5.0e-13 |
| `openai/gpt-oss-20b` | Exact match | 869 | 456 | 64 | 975 | +16.6 | 6.2e-74 |
| `microsoft/phi-4` | Judge-assisted | 1,305 | 423 | 141 | 495 | +11.9 | 1.1e-33 |
| `microsoft/phi-4` | Exact match | 807 | 518 | 66 | 973 | +19.1 | 5.6e-88 |
| `mistralai/ministral-8b-2512` | Judge-assisted | 1,229 | 499 | 140 | 496 | +15.2 | 3.7e-48 |
| `mistralai/ministral-8b-2512` | Exact match | 766 | 559 | 63 | 976 | +21.0 | 2.6e-100 |

### Generation length and sweep cost

Adaptation removes the runaway tail of the output-length distribution. Across the 2,364 shared
items, the unadapted base model produces 559 responses longer than 100,000 reasoning characters
(maximum 2,544,644) and 721 length-limited terminations; Sci-Expert produces none of either, with
a median of 1,793 reasoning characters and a maximum of 45,679. Under 16-way concurrency the full
2,479-item sweep drops from 17.5 h on the base model to 0.4 h on Sci-Expert, a 44-fold speedup.
At published serverless rates, Sci-Expert costs $0.17 per thousand correct answers, against
$4.55 for the base model and $1.17 for the comparison model.

### Per-benchmark accuracy

Accuracy (%) for all six models across all 54 held-out benchmarks under both calibrations
(Appendix Table A35 of the paper). J: judge-assisted. E: exact match. DeepSeek:
`deepseek-ai/DeepSeek-V4-Flash-0731`. Base: `Qwen/Qwen3.5-9B`.

| Benchmark | n | Sci-Expert J | Sci-Expert E | DeepSeek J | DeepSeek E | Base J | Base E | gpt-oss-20b J | gpt-oss-20b E | phi-4 J | phi-4 E | ministral-8b J | ministral-8b E |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sciknoweval` | 539 | 89.6 | 81.1 | 90.0 | 79.8 | 86.3 | 78.3 | 88.7 | 78.3 | 80.1 | 64.4 | 65.9 | 56.2 |
| `supergpqa` | 425 | 73.4 | 66.6 | 76.9 | 47.5 | 65.9 | 37.2 | 53.4 | 24.0 | 53.4 | 27.3 | 51.5 | 27.3 |
| `mmclima` | 148 | 59.5 | 48.6 | 77.7 | 55.4 | 54.7 | 40.5 | 58.8 | 46.6 | 65.5 | 50.0 | 60.1 | 45.3 |
| `hydrollm` | 114 | 64.0 | 17.5 | 71.1 | 16.7 | 66.7 | 18.4 | 55.3 | 7.9 | 53.5 | 8.8 | 55.3 | 7.0 |
| `suprabench` | 114 | 57.9 | 55.3 | 57.0 | 55.3 | 54.4 | 53.5 | 56.1 | 55.3 | 55.3 | 55.3 | 57.0 | 55.3 |
| `biomaze` | 100 | 82.0 | 55.0 | 85.0 | 30.0 | 65.0 | 33.0 | 80.0 | 29.0 | 81.0 | 53.0 | 74.0 | 36.0 |
| `sciassess` | 97 | 71.1 | 68.0 | 70.1 | 60.8 | 44.3 | 18.6 | 72.2 | 45.4 | 62.9 | 23.7 | 49.5 | 38.1 |
| `matqna` | 90 | 70.0 | 37.8 | 76.7 | 36.7 | 65.6 | 36.7 | 71.1 | 37.8 | 62.2 | 37.8 | 67.8 | 37.8 |
| `moleculariq` | 78 | 66.7 | 57.7 | 61.5 | 38.5 | 12.8 | 2.6 | 38.5 | 20.5 | 21.8 | 9.0 | 20.5 | 7.7 |
| `chemcotbench` | 71 | 76.1 | 67.6 | 47.9 | 15.5 | 29.6 | 12.7 | 50.7 | 12.7 | 33.8 | 12.7 | 35.2 | 12.7 |
| `eve` | 60 | 85.0 | 45.0 | 73.3 | 41.7 | 75.0 | 41.7 | 65.0 | 43.3 | 66.7 | 43.3 | 75.0 | 41.7 |
| `genome-bench` | 52 | 80.8 | 3.8 | 55.8 | 0.0 | 61.5 | 0.0 | 59.6 | 0.0 | 61.5 | 0.0 | 51.9 | 0.0 |
| `hle-verified` | 35 | 31.4 | 28.6 | 51.4 | 42.9 | 40.0 | 37.1 | 31.4 | 28.6 | 25.7 | 25.7 | 25.7 | 25.7 |
| `atmossci-bench` | 32 | 96.9 | 90.6 | 93.8 | 50.0 | 75.0 | 46.9 | 87.5 | 34.4 | 62.5 | 21.9 | 75.0 | 59.4 |
| `chembench` | 31 | 58.1 | 25.8 | 71.0 | 19.4 | 51.6 | 22.6 | 54.8 | 16.1 | 51.6 | 25.8 | 67.7 | 25.8 |
| `msqa` | 31 | 77.4 | 0.0 | 93.5 | 0.0 | 61.3 | 0.0 | 67.7 | 0.0 | 74.2 | 0.0 | 58.1 | 0.0 |
| `ugphysics` | 26 | 46.2 | 3.8 | 69.2 | 0.0 | 46.2 | 0.0 | 80.8 | 0.0 | 34.6 | 0.0 | 38.5 | 0.0 |
| `engtrace` | 25 | 96.0 | 28.0 | 100.0 | 0.0 | 84.0 | 0.0 | 100.0 | 0.0 | 88.0 | 0.0 | 96.0 | 0.0 |
| `scieval` | 25 | 64.0 | 64.0 | 60.0 | 52.0 | 80.0 | 40.0 | 84.0 | 84.0 | 84.0 | 84.0 | 84.0 | 84.0 |
| `scireas-pro` | 23 | 78.3 | 78.3 | 100.0 | 82.6 | 82.6 | 82.6 | 82.6 | 73.9 | 73.9 | 73.9 | 91.3 | 82.6 |
| `lab-bench` | 21 | 19.0 | 9.5 | 4.8 | 4.8 | 9.5 | 9.5 | 4.8 | 0.0 | 0.0 | 0.0 | 9.5 | 4.8 |
| `oneatmos-bench` | 18 | 61.1 | 11.1 | 61.1 | 11.1 | 50.0 | 11.1 | 44.4 | 11.1 | 33.3 | 11.1 | 55.6 | 0.0 |
| `astabench` | 17 | 64.7 | 23.5 | 64.7 | 0.0 | 58.8 | 0.0 | 64.7 | 0.0 | 64.7 | 0.0 | 64.7 | 0.0 |
| `hydro-se-bench` | 15 | 80.0 | 73.3 | 93.3 | 46.7 | 73.3 | 6.7 | 73.3 | 40.0 | 60.0 | 40.0 | 86.7 | 26.7 |
| `matscibench` | 15 | 60.0 | 13.3 | 93.3 | 13.3 | 66.7 | 20.0 | 80.0 | 0.0 | 66.7 | 6.7 | 46.7 | 0.0 |
| `physics-yale` | 15 | 13.3 | 0.0 | 73.3 | 0.0 | 46.7 | 0.0 | 53.3 | 0.0 | 26.7 | 0.0 | 53.3 | 0.0 |
| `scivqr` | 15 | 33.3 | 26.7 | 60.0 | 13.3 | 46.7 | 20.0 | 40.0 | 6.7 | 40.0 | 6.7 | 53.3 | 26.7 |
| `proteinlmbench` | 14 | 78.6 | 71.4 | 85.7 | 78.6 | 35.7 | 35.7 | 71.4 | 50.0 | 71.4 | 71.4 | 78.6 | 78.6 |
| `mascqa` | 12 | 100.0 | 66.7 | 100.0 | 58.3 | 100.0 | 58.3 | 91.7 | 58.3 | 91.7 | 58.3 | 100.0 | 58.3 |
| `scida` | 12 | 83.3 | 41.7 | 66.7 | 0.0 | 16.7 | 0.0 | 58.3 | 0.0 | 41.7 | 0.0 | 50.0 | 0.0 |
| `climaqa` | 11 | 72.7 | 54.5 | 81.8 | 63.6 | 72.7 | 54.5 | 81.8 | 54.5 | 90.9 | 54.5 | 81.8 | 54.5 |
| `chemiq` | 10 | 50.0 | 40.0 | 70.0 | 50.0 | 20.0 | 20.0 | 50.0 | 40.0 | 10.0 | 10.0 | 10.0 | 10.0 |
| `physreason` | 9 | 22.2 | 0.0 | 66.7 | 0.0 | 44.4 | 0.0 | 44.4 | 0.0 | 55.6 | 0.0 | 55.6 | 0.0 |
| `gpqa` | 8 | 37.5 | 0.0 | 75.0 | 0.0 | 37.5 | 0.0 | 50.0 | 0.0 | 12.5 | 0.0 | 12.5 | 0.0 |
| `cmphysbench` | 7 | 85.7 | 71.4 | 85.7 | 0.0 | 42.9 | 0.0 | 85.7 | 14.3 | 85.7 | 14.3 | 85.7 | 14.3 |
| `superchem-mm` | 6 | 100.0 | 100.0 | 83.3 | 83.3 | 83.3 | 83.3 | 100.0 | 83.3 | 100.0 | 100.0 | 100.0 | 100.0 |
| `moltextqa` | 5 | 80.0 | 60.0 | 60.0 | 40.0 | 40.0 | 20.0 | 60.0 | 20.0 | 40.0 | 40.0 | 40.0 | 40.0 |
| `superchem` | 5 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 60.0 | 60.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| `bioprobench` | 4 | 100.0 | 100.0 | 50.0 | 0.0 | 25.0 | 0.0 | 0.0 | 0.0 | 25.0 | 0.0 | 75.0 | 0.0 |
| `cfe-bench` | 4 | 50.0 | 0.0 | 75.0 | 0.0 | 25.0 | 0.0 | 50.0 | 0.0 | 25.0 | 0.0 | 25.0 | 0.0 |
| `qcbench` | 4 | 75.0 | 0.0 | 75.0 | 0.0 | 75.0 | 25.0 | 75.0 | 25.0 | 75.0 | 25.0 | 75.0 | 25.0 |
| `raw-hle` | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `atlas` | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 50.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `frontierscience` | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 50.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `hle-verified-visual` | 2 | 0.0 | 0.0 | 100.0 | 50.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `isosci` | 2 | 100.0 | 100.0 | 100.0 | 0.0 | 100.0 | 0.0 | 100.0 | 0.0 | 100.0 | 0.0 | 100.0 | 0.0 |
| `prl-bench` | 2 | 0.0 | 0.0 | 50.0 | 0.0 | 50.0 | 0.0 | 50.0 | 0.0 | 50.0 | 0.0 | 0.0 | 0.0 |
| `scibench` | 2 | 100.0 | 50.0 | 100.0 | 50.0 | 100.0 | 0.0 | 100.0 | 100.0 | 100.0 | 0.0 | 100.0 | 0.0 |
| `cellvoyager` | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `cfe-bench-mm` | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `frontierscience-research` | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `hipho` | 1 | 0.0 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `phybench` | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `xbench-deepsearch` | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| **All 54** | **2,364** | **73.1** | **56.0** | **76.0** | **47.0** | **63.6** | **40.2** | **66.3** | **39.5** | **61.2** | **36.9** | **57.9** | **35.1** |

## Grading code

`grade.py` implements the three-stage ladder and the aggregation above. It uses the Python
standard library only.

```sh
# Grade one model. Stage 3 calls an OpenAI-compatible endpoint.
export ARC_JUDGE_API_KEY=...                         # key for the judge endpoint
export ARC_JUDGE_BASE_URL=https://openrouter.ai/api/v1  # default
python grade.py grade --items items.jsonl --responses model_a.jsonl --out graded_a.jsonl

# Stages 1 and 2 only (exact match), no judge calls
python grade.py grade --items items.jsonl --responses model_a.jsonl --out graded_a.jsonl --no-judge

# Totals, per-benchmark table and paired comparisons on the shared items
python grade.py summarize Sci-Expert=graded_a.jsonl DeepSeek=graded_b.jsonl Base=graded_c.jsonl --markdown
```

| File | One JSON object per line |
|---|---|
| `items.jsonl` | `id`, `benchmark`, `question`, `answer` (the gold string) |
| responses | `id`, `content` (the answer channel), `reasoning` (the reasoning channel, when the model exposes one); a request that failed carries `error` |
| graded | `id`, `benchmark`, `how` (`exact`, `tail`, `judge`, `judge_fail` or `error`), `correct` |

Stage 1 compares the answer channel. Stage 2 and the judge read the full response, the reasoning
channel followed by the answer channel. `summarize` keeps the items every model graded without
an `error`, counts `correct` for judge-assisted accuracy and `correct` with `how` in
{`exact`, `tail`} for exact-match accuracy, and tests each pair with the exact two-sided binomial
test on the discordant items. Run over the six graded panels of the paper, it reproduces every
total, every per-benchmark cell and every paired comparison above.

Benchmark items come from each benchmark's own release.

## Citation

See [`CITATION.cff`](../CITATION.cff) at the repository root.
