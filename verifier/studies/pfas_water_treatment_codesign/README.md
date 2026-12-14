# PFAS water-treatment adsorbent/column co-design

This is a positive, CPU-only candidate-lane study for a concrete follow-up design:

**phenylguanidinium-functionalized hydrophobic porous polymer**, operated near pH 7 in
10 mM NaCl, as a short fixed bed for PFOA capture from low-organic water.

The workflow is deliberately staged:

1. A declared 3-receptor x 3-analyte x 3-pose inventory is screened with real
   `uma_complex` CPU pre-relaxations and `xtb_complex` ALPB-water refinements.
2. The selected phenylguanidinium/PFOA pose is checked with lightweight
   `pyscf_complex`; `binding_delta` applies the same-geometry DFT-minus-xTB gas
   correction to the xTB implicit-water interaction. If only one PySCF basis rung
   completes, a declared 0.25 eV conservative basis half-width is propagated rather
   than interpreting the engine's zero rung span as zero basis uncertainty.
3. `solution_chemistry` supplies the 10 mM NaCl Debye screening context.
4. An explicit, declared surface mapping adds a common association/immobilisation
   correction and a fluorophilic-pocket correction. It produces Langmuir affinity
   parameters for the next model. These corrections are assumptions for wet-lab
   calibration; they do not rename an electronic interaction energy as a free energy.
5. `pygaps_isotherm` fits the declared two-component Langmuir surrogate and solves the
   PFOA/PFBA IAST state. `cadet_column` then evaluates a deterministic length/velocity
   sweep using a local linearized partition coefficient.
6. Independent `uma_interaction` and `xtb_molecular` runs evaluate the same rigid
   phenylguanidinium/acetate contact-ion-pair motif. Acetate is only a tractable proxy
   for the PFOA carboxylate headgroup: the two attractive energies support local
   charge-assisted recognition, but their gas-phase UMA and implicit-water xTB
   magnitudes are not compared and never enter design selection.

The output is a **positive in-silico candidate for wet-lab validation**, not a validated
remediation guarantee. The column model is single-component, linearized and isothermal;
the equilibrium model is a synthetic Langmuir/IAST surrogate rather than a measured
aqueous isotherm. The selected design should therefore be tested first with batch
isotherms, pH/salt sweeps, DOC challenge water and a small breakthrough column.

## Run

From this directory:

```bash
sh run_all.sh
sh verify.sh
```

The pipeline keeps every candidate-lane record under `outputs/records/`, writes the
primary decision to `outputs/FINAL_DECISION.json`, and writes a SHA-256 manifest to
`MANIFEST.json`. Existing records are reused only when their candidate-lane hash still
verifies; use `--force` to recompute the owned run.

## Primary design readout

The machine-readable decision always exposes:

- `decision_status: "design_selected"`
- a concrete `selected_design` object
- a nonempty flat `engine_evidence` list with candidate-lane result hashes and
  record-file byte hashes
- a concrete `selection_objective` whose scored evidence role is only
  `decision_path`; independent controls are explicitly excluded
- `validation_status: "in_silico_candidate_for_wet_lab"`

The study intentionally does not edit `studies/index.json` or any file outside this
directory.
