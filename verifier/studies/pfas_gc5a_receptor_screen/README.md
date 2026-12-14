# Realistic PFAS receptor branch: full GC5A-6C

This branch evaluates the literature-real aqueous PFOA receptor GC5A-6C rather
than promoting the failed simple-guanidinium screen. The covalent model is the
full `C70H110N15O5+5` pentaguanidinium calix[5]arene with five lower
4-methylpentyl chains. PFOA, PFBA, and acetate are compared over the same three
predeclared contact/threading poses.

The 2019 experimental PFOA association constant establishes that this is a real
receptor scaffold. It is never fitted to UMA, xTB, the capped local DFT motif,
or the final ranking. See `SOURCES.md` and `ASSUMPTIONS.md`.

**Retained outcome:** computational and thermodynamic `abstain`. UMA supports
8/9 poses, but only 3/9 xTB records retain every numerical/physical gate; all
three acetate poses transfer the declared guanidinium proton. No local DFT
delta is applied. Full values and hashes are in `RESULTS.md`.

## Workflow

Run from this directory. Every official JSON is canonical, content-addressed,
atomically written, and refuses a conflicting overwrite.

```sh
# Deterministic full-host construction and frozen protocol
$PHYSROUTE_UMA_PYTHON -B build_inputs.py
$PHYSROUTE_UMA_PYTHON -B freeze_protocol.py

# Full-host CPU stages
$PHYSROUTE_UMA_PYTHON -B workers/uma_stage.py --threads 4
$PHYSROUTE_XTB_PYTHON -B workers/xtb_stage.py --threads 4

# Median-pose local calibration inputs and CPU single points
$PHYSROUTE_UMA_PYTHON -B prepare_dft.py
# Run the next two commands only when DFT_SELECTION.json has nonempty motifs.
$PHYSROUTE_XTB_PYTHON -B workers/local_xtb.py --threads 4
$PHYSROUTE_LANE_PYTHON -B workers/local_pyscf.py --threads 4 --grid-level 1

# Delta propagation, tests, and durable-file manifest
$PHYSROUTE_UMA_PYTHON -B finalize_screen.py
$PHYSROUTE_UMA_PYTHON -B -m unittest discover -s tests -p 'test_*.py' -v
$PHYSROUTE_UMA_PYTHON -B make_manifest.py
$PHYSROUTE_UMA_PYTHON -B verify_artifacts.py
```

`uma_stage.py`, `xtb_stage.py`, `local_xtb.py`, `local_pyscf.py`, and
`finalize_screen.py` return exit code 2 when their declared support condition is
not met. That is a scientific inconclusive/fail signal, not necessarily a
software crash; inspect the hashed JSON before deciding.

## Durable outputs

- `outputs/INPUT_INVENTORY.json`: exact host/analyte graphs, nine poses, hashes.
- `outputs/PROTOCOL.json`: predeclared methods, gates, decision rule, code hashes.
- `outputs/PROTOCOL_AMENDMENT_1.json`: pre-xTB static pose-bound formula correction.
- `outputs/PROTOCOL_AMENDMENT_2.json`: pre-production xTB API/path compatibility fix.
- `outputs/PROTOCOL_AMENDMENT_3.json`: conservative proton-integrity gate added from smoke QA.
- `outputs/PROTOCOL_AMENDMENT_4.json`: truthful no-delta final-report wording.
- `outputs/UMA_STAGE.json` and `outputs/uma/`: CPU MLIP geometry screen.
- `outputs/XTB_STAGE.json` and `outputs/xtb/`: full-host ALPB-water review.
- `outputs/DFT_SELECTION.json` and `outputs/dft_inputs/`: median-pose local motifs.
- `outputs/LOCAL_XTB_STAGE.json`, `outputs/LOCAL_PYSCF_STAGE.json`: conditional
  local method ladder; intentionally absent in the retained abstaining run.
- `outputs/FINAL_SCREEN.json`: explicit delta correction and interval propagation.
- `outputs/MANIFEST.json`: SHA-256 and size of every durable branch file.

The retained `rejected_geometry_attempt_1/` is a negative construction audit,
not an alternate result. Temporary PDF rendering and Matplotlib cache files
under `tmp/` are excluded from the durable manifest.

## Interpretation

The workflow has two deliberately separate conclusions:

1. `computational_screen_decision` ranks the fixed electronic-interaction
   protocol and can be `screening_supported`, `failed`, or `abstain`.
2. `thermodynamic_claim_status` remains `abstain` because no solution binding
   free energy is calculated and no valid chemistry-to-ChemFET voltage adapter
   exists.

No reported UMA, xTB, or PySCF energy is `Delta G`; no computed `Ka` is emitted.
See `INTEGRATION.md` before connecting this branch to the device-side worker.
