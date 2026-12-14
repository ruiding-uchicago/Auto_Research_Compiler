# Sweep records: data card

`records.jsonl.gz` holds every record of the widened parameter sweeps behind the ARC
verifier portfolio (paper Section 4.1, Figure 3, Appendix A.15.2, Tables A8 to A11):
one JSON object per line, 18,236 records in total.

| store | records | scope |
|---|---:|---|
| `local` | 11,574 | 26 cataloged sweeps over 13 studies (`S00` to `S25`, the index of Appendix Table A9) |
| `gpu` | 6,662 | three GPU batches, eight jobs, over 9 studies (Appendix Table A11) |

Every record names its study, engine, sweep, design parameters, primary observable,
uncertainty interval where the engine published one, verdict, and the named checks that
fired.

## Verdicts

OmniPhysVerifier returns one of five verdicts, decided by an ordered, fail-closed rule over
the checks an engine declares:

| exit | condition | verdict |
|---|---|---|
| 1 | an envelope check failed | `out_of_scope` (the solver is never invoked) |
| 2 | the wall-clock budget ran out | `budget_exceeded` |
| 3 | the engine produced no usable result | `inconclusive` |
| 4 | a physical check failed | `contradicted` |
| 5 | a numerical check failed | `inconclusive` |
| 6 | no check passed at all | `inconclusive` |
| 7 | otherwise | `supported` |

Two kinds of local record never reach the rule. The two CO2/CH4 gas-separation screens
(`S24`, `S25`) keep their own screen vocabulary (`screened`, `gas_b_excluded`,
`refused_gas_a`, `refused_gas_b`), and 28 records of the PEMFC transport grid (`S05`) are
`not_dispatched`.

### Staged chains

Four local sweeps record engine stages per record, and the verdict of a staged record is
the verdict of its first stage that did not return `supported`:

- `S15`, `S16` (`electrochemical_sensor_codesign`): `uma_complex` -> `xtb_complex` ->
  `pyscf_complex` -> `binding_delta`.
- `S22` (`pfas_water_treatment_codesign`): `uma_complex` -> `xtb_complex`, three poses per
  receptor. The candidate is the receptor: it is `supported` when at least one of its three
  poses is, and each pose record carries that candidate verdict in `verdict`. The pose's own
  outcome is kept in `record_verdict`.
- `S23` (`pfas_water_treatment_codesign`): the `pygaps_isotherm` IAST stage on the 48 in-band
  receptors.

The per-stage verdicts and checks are in `stage_verdicts`.

### GPU records

GPU records store the full list of evaluated checks (`checks`, with name, kind, status and
detail). Their `verdict` is the decision rule above applied to those checks and to
`engine_ok`.

## Fields

| field | meaning |
|---|---|
| `record_id` | stable identifier, `local/S<nn>/<row>` or `gpu/<job>/<subset>/<case>` |
| `store` | `local` or `gpu` |
| `study` | registered study id |
| `sweep`, `sweep_label` | local sweep index and the axis it widened (Table A9) |
| `gpu_batch`, `gpu_job`, `subset` | GPU batch, job (Table A11) and record subset |
| `gpu_chain_parent` | for the deciding chain (`pack2/chain`), the job whose candidates it carries |
| `engine` | engine id in the verifier registry |
| `engine_version` | solver build string (GPU records) |
| `candidate` | candidate label |
| `params` | design inputs of the record; `params.conditions` holds a screen's fixed conditions |
| `observable` | `{name, unit, value}` of the primary observable |
| `uncertainty` | the interval the engine published (`kind`, `low`, `high`, and for GPU records the basis and ladder); `null` where none was published |
| `verdict` | the census verdict (candidate level) |
| `record_verdict` | the record's own outcome (local records) |
| `stage_verdicts` | per-stage verdict and failed checks for chain records |
| `failed_checks`, `warned_checks` | names of the checks that failed or warned |
| `checks` | every evaluated check (GPU records) |
| `verdict_reason` | the engine's own sentence, where the sweep kept it |
| `outputs` | every other quantity the sweep row recorded |
| `diagnostics`, `artifacts`, `note` | engine diagnostics and typed artifacts (GPU records) |
| `wall_s` | engine wall-clock time in seconds |

Machine-specific fields (absolute paths, host names, machine load at dispatch) are removed.
Library fixtures are named by their relative library identifier. Zeolite frameworks are
named by their IZA framework type code alone; their structure properties are not
included. `DATA_SOURCES.md` lists the sources and licenses of the material descriptors
that appear in `params`.

## The census

```sh
python census.py                 # census, by-study table, named checks, GPU checks
python census.py --view record   # count each pose and stage record on its own outcome
python census.py --json          # the same summary as JSON
```

`census.py` uses the Python standard library only. Over the 11,574 local records it prints:

| verdict | records |
|---|---:|
| `supported` | 9,962 |
| `out_of_scope` | 834 |
| `inconclusive` | 73 |
| `contradicted` | 7 |
| `budget_exceeded` | 0 |
| never reached the rule | 698 (gas screen 670, `not_dispatched` 28) |

Of the 834 `out_of_scope` records, 815 fall in the two studies swept to their models'
validity boundaries (`mems_pressure_diaphragm` 544, `pemwe_mea_membrane_ptl` 271), with 12
in `rgo_fet_channel_selection` and 7 in `pem_mea_cathode_gdl`. All 7 `contradicted`
records belong to `hydrogen_electrode_catalyst` and carry
`adsorbate_stayed_at_the_requested_site`. Over the 6,662 GPU records the verifier logs
55,503 check evaluations (50,862 passed, 3,502 failed, 1,063 not applicable, 76 warnings),
with 24 distinct checks failing; `the_scan_bracketed_its_minimum` fails 2,979 times.

### Reconciliation with Figure 3a and Tables A8 and A11

`census.py` ends with a line-by-line comparison against the counts printed in the paper.
Three differences are recorded there:

- **Supported and inconclusive.** Figure 3a prints 9,973 `supported` and 62
  `inconclusive`. Eleven chain records account for the difference: the nine pose records
  of three receptors (triphenylsulfonium, tetraphenylphosphonium, tetraphenylarsonium)
  whose every pose stopped `inconclusive` at `uma_complex`, and two
  `electrochemical_sensor_codesign` records (ethylenediammonium, stopped at `uma_complex`;
  spermine tetracation, stopped at `pyscf_complex` on
  `basis_refinement_is_stable_enough_for_delta_correction`). The rule above counts them
  `inconclusive`; Figure 3a and Table A8 count them `supported`. The same record adds one
  firing and one check to the named-check table (1,157 firings over 15 checks).
- **GPU record count.** Table A11 counts 6,664 JSON files. Two of them are index files
  rather than engine records (the list of 33 `ang_buffer_vessel` frameworks refused before
  dispatch, and the pack3 analyte code map), so the GPU store holds 6,662 records.
- **GPU study attribution.** The deciding chain (`pack2/chain`, 1,275 records) carries the
  candidates of two jobs: 862 records continue `job_b` (`pfas_water_treatment_codesign`)
  and 413 continue `job_d` (`electrochemical_sensor_codesign`). Records are attributed to
  the study whose candidates they carry; Table A11 lists the whole chain with `job_d`.
