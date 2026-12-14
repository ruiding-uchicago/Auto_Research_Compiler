# Sources and model boundaries

- PyBaMM `Chen2020` is executed through the local candidate-lane worker. The selected
  and alternative routes use the full Doyle-Fuller-Newman model and publish capacity,
  voltage, current, energy, utilisation, refinement, and applicability evidence.
- The material stage uses local pymatgen element/composition tables through
  `materials_gate`. It computes charge balance, radius ratio, electronegativity spread,
  and packing estimates; it does not establish phase stability, interphase morphology,
  conductivity, or electrochemical compatibility.
- The study-owned `composition_screen_to_cell_rate_v1` mapping is a declared screening
  derating anchored to LiF, with a retained +/-20% rate interval. It must not be read as
  a first-principles conductivity prediction.
- The study-owned `dfn_discharge_to_randles_protocol_v1` mapping uses the real DFN
  loaded initial-to-mean voltage drop divided by current as an operating polarization
  proxy, then exposes a 20/80 Rs/Rct partition. Its Rct interval spans 60-100% of that
  proxy because the partition is not identifiable from discharge alone.
- pyimpspec evaluates the generated Randles/CPE/Warburg spectrum and records passivity,
  Kramers-Kronig, Z-HIT, and window-coverage checks. The spectrum is a protocol prior,
  not measured impedance.

Every local solver call is retained under `outputs/records/`. Every cross-engine model
form is retained under `outputs/handoffs/` with the source-result hash, source-file hash,
adapter-source hash, target request payload, and handoff hash. Controls are retained
under `outputs/controls/`.
