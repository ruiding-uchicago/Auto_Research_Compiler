# Acceptance protocol

The study is accepted only when all conditions below hold:

- The primary output says `design_selected` and
  `in_silico_candidate_for_wet_lab`, and names PFOA, guanidinium recognition, the
  electrode stack, electrolyte, concentration, and EIS protocol.
- All nine registered engines execute locally. Every one of the 22 retained records
  verifies its candidate-result hash, engine identity, request hash, result hash, and
  file hash.
- UMA geometry artifacts feed xTB; xTB artifacts feed PySCF; the five delta-correction,
  six competitive-binding, and three transduction scalar handoffs are typed and
  content-addressed.
- Target PFOA occupancy exceeds blank occupancy and produces a larger computed effective
  gate shift. The exact shifts reproduce the blank and target DEVSIM requests.
- Real DEVSIM surface potential and apparent capacitance, together with pyEQL
  conductivity, exactly reproduce every pyimpspec request through
  `device_electrostatics_to_randles.v1`.
- The derived target low-frequency impedance is at least 10% above blank, its
  characteristic frequency lies inside the sweep, and its passivity and KK gates pass.
- The target spectrum with phase order deliberately scrambled is contradicted by the KK
  gate.
- Tampering with a source result, adapter payload, derived request, reference hash, or
  target request fails closed in the owned tests.
- `MANIFEST.json` covers every durable source, record, adapter, decision, and protocol
  file except itself and verifies all byte hashes.

Broad model-form intervals are disclosed as wet-lab priorities; they do not erase the
positive nominal in-silico design or silently turn it into an abstention.
