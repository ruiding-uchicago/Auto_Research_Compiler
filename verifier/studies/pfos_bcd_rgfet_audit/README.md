# PFOS beta-CD/rGO remote-gate FET co-design candidate

This branch selects a concrete, positive in-silico PFOS ChemFET design for
wet-lab validation. It reads the verifier and
`studies/chemfet_device` only as immutable dependencies. The selected design
is a mono-amino-beta-cyclodextrin modified rGO remote gate operated at 4 ppt
added PFOS, `Vg=-0.2 V`, and `Vd=0.05 V`.

The branch separates three evidence types:

1. Nine beta-CD host-guest poses receive CPU UMA/OMol gas pre-relaxation and
   constrained GFN2-xTB ALPB-water refinement. Their electronic energies are
   mechanism diagnostics only.
2. The chemistry-to-voltage edge is fitted solely from machine-readable Nature
   source-data Fig. 2c. A fixed 10 ppt point is held out as
   `independent_validation`; it is not used in the 4 ppt interval, device
   stress cases, or design score.
3. The training-derived empirical gate-shift interval drives a real DEVSIM
   transfer simulation. The 10 ppt residual is retained as a separate risk
   diagnostic.
   Fig. 3a FET interferents and Fig. 3d PFOS/SDS QCM data contribute to a
   transparent design score and remain visible as risk flags when their gates
   fail.

No UMA/xTB/PySCF energy is converted to free energy, association constant,
occupancy, surface charge, concentration, or gate voltage.

The primary decision is an `in_silico_candidate_for_wet_lab`, not an
experimental validation claim. Engineering constraints first require runnable
molecular and device evidence; a weighted score then ranks the best available
candidate. The weights and failed-gate risks are recorded in
`outputs/FINAL_DECISION.json`.

## Full CPU run

Run from this directory on the same Mac software stack:

```sh
sh run_all.sh
```

The primary solver commands are:

```sh
$PHYSROUTE_UMA_PYTHON -B workers/uma_stage.py --threads 4
$PHYSROUTE_XTB_PYTHON -B workers/xtb_stage.py --threads 4
$PHYSROUTE_LANE_PYTHON -B pyscf_feasibility.py
$PHYSROUTE_UMA_PYTHON -B fit_adapter.py
$PHYSROUTE_UMA_PYTHON -B run_device.py
```

`run_all.sh` resolves its own study directory and accepts
`PHYSROUTE_WORKSPACES_ROOT`, `PHYSROUTE_UMA_PYTHON`,
`PHYSROUTE_XTB_PYTHON`, and `PHYSROUTE_LANE_PYTHON` overrides. The checked-in
records remain a frozen audit; rerunning in a materially different software
environment should write a new study snapshot rather than overwrite them.

`run_all.sh` also reruns one PFOS molecular case, the complete adapter, and all
DEVSIM cases into separate paths. `outputs/RERUN_EVIDENCE.json` compares them
before the final decision is written, so the primary decision includes the
complete engine-evidence list.
Exit code `2` means a scientific gate was inconclusive; the pipeline continues
to collect downstream evidence without upgrading that status.

## Outputs

- `outputs/PROTOCOL.json`: pre-solver methods, thresholds, split, and code hashes.
- `outputs/EMPIRICAL_DATA.json`: exact machine-readable article data and units.
- `outputs/uma/`, `outputs/xtb/`: one content-addressed record per pose.
- `outputs/ADAPTER.json`: training-only 4 ppt selection interval plus a
  separate 10 ppt validation-only diagnostic.
- `outputs/DEVICE_STAGE.json`: real DEVSIM cases, operating point, and controls.
- `outputs/PORTFOLIO_EVIDENCE.json` and `outputs/engine_evidence/`: study-owned
  candidate-lane records for the reusable molecular, solution, transduction, and
  FET interfaces. The companion chain is independent validation, not a hidden
  replacement for the beta-CD selection objective.
- `outputs/FINAL_DECISION.json`: independent molecular/adapter/device/selectivity gates.
- `MANIFEST.json`: bidirectional file coverage with SHA-256 and byte counts.

See `RESULTS.md` for actual values and `CLAIM_BOUNDARIES.md` for interpretation.
