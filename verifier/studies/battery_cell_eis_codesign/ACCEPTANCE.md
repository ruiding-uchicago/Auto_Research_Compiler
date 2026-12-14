# Acceptance protocol

The study is accepted only when all of the following are true:

- The primary result remains `design_selected` and
  `in_silico_candidate_for_wet_lab`.
- LiF and Li2O each follow a complete material -> handoff -> DFN -> handoff -> EIS
  chain, and every source record, adapter source, handoff payload, target request, and
  retained solver result verifies by SHA-256.
- Perturbing a material output changes its PyBaMM request; perturbing a real PyBaMM
  output changes its EIS request.
- A missing or modified handoff prevents target-solver invocation.
- The selected LiF design reaches at least 0.95 C, 95% capacity utilisation, and 16 Wh,
  and its EIS spectrum is supported with its characteristic frequency inside the sweep.
- The NaCl route is rejected before PyBaMM, the 3 C SPM refuses its invalid regime, and
  the phase-permuted EIS spectrum is contradicted.
- No hand-entered target/blank Rct contrast is used.
- Adapter model-form uncertainty and scientific limitations remain in the primary result
  without automatically turning the positive in-silico decision into abstention.
- `MANIFEST.json` verifies bidirectional file coverage and all byte hashes.

Wet-lab cell fabrication, rate testing, EIS fitting, cycling, and post-mortem interphase
characterization remain the final validation.
