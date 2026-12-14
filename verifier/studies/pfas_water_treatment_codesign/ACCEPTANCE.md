# Acceptance criteria

The owned study is accepted when all of the following are true:

1. The primary decision has `decision_status: "design_selected"` and
   `validation_status: "in_silico_candidate_for_wet_lab"`.
2. `selected_design` contains a named adsorbent, PFOA target concentration, pH,
   ionic environment, bed length, velocity, residence time and regeneration condition.
3. The 27 declared molecular candidates have retained `uma_complex` and `xtb_complex`
   records whose candidate-lane hashes verify.
4. The selected target has retained `pyscf_complex` and `binding_delta` records.
5. `solution_chemistry`, `pygaps_isotherm` and `cadet_column` have retained solver
   records, with the selected equilibrium and column point supported.
6. The explicit affinity mapping states that its proxy is not a computed standard free
   energy and identifies its calibration assumption.
7. Flat `engine_evidence` lists every executed engine and each retained record path,
   candidate-lane result hash, and record-file byte hash, including the independent
   application-specific `uma_interaction` and `xtb_molecular` headgroup-recognition
   proxies and the `openpnm_transport` porous-domain control.
8. `selection_objective` is concrete, references only `decision_path` evidence for
   scoring, and explicitly excludes independent validation controls.
9. `MANIFEST.json`, `verify.py` and `tests/test_study.py` pass without changing any
   file outside this directory.
10. Both rigid-interaction engines execute `system_code=3`, retain charged-fragment
    provenance, predict an attractive phenylguanidinium/carboxylate contact, disclose
    the acetate-proxy limitations, and remain excluded from selection.
11. A one-rung PySCF basis span is not treated as zero uncertainty: the decision and
    affinity mapping retain a positive declared conservative basis half-width.
