#!/usr/bin/env python3
"""Run the lane's molecular binding chain on one host/guest pair and print the pieces
the binding calibration needs.

    lane_python tools/binding_calibration_run.py --receptor 1 --analyte 2 --pose 0

The chain is exactly the one the three consuming studies use:

    uma_complex  ->  xtb_complex  ->  pyscf_complex  ->  (binding_delta arithmetic)

and the number this tool exists to produce is the last one: the delta-corrected
implicit-water interaction energy E_int, together with the two measured half-widths
(xTB pose sensitivity, DFT basis sensitivity) that `binding_delta` sums.

Why this is a tool and not a study: the output is a calibration input for
`workers/_binding_calibration.py`, which every consumer of `competitive_binding`
inherits. Regenerating it must be a single command that leaves a JSON record behind,
not a notebook.

`binding_delta` itself is not invoked. It requires typed hash-addressed handoff
provenance from a workflow layer, and its observable is a three-line arithmetic
identity over numbers this tool already has in hand:

    E_int = E_xTB,aq + (E_DFT,gas - E_xTB,gas)

The identity is asserted against the shipped guanidinium/acetate record in
`tests/test_binding_calibration.py`, so the shortcut is checked rather than trusted.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LANE))

from src.lane import run_one  # noqa: E402


def _secondary(record: dict, name: str):
    for item in record.get("secondary_observables", []) or []:
        if item.get("name") == name:
            return item.get("value")
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--receptor", type=int, required=True)
    ap.add_argument("--analyte", type=int, required=True)
    ap.add_argument("--pose", type=int, default=0)
    ap.add_argument("--uma-max-steps", type=int, default=200)
    ap.add_argument("--xtb-max-steps", type=int, default=300)
    ap.add_argument("--functional", type=int, default=0, help="0=HF, as the studies use")
    ap.add_argument("--basis", type=int, default=1, help="1=STO-3G->def2-SVP, as the studies use")
    ap.add_argument("--timeout", type=float, default=3600.0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    out = Path(args.out) if args.out else (
        LANE / "runs" / "binding_calibration"
        / f"r{args.receptor}_a{args.analyte}_p{args.pose}.json")
    out.parent.mkdir(parents=True, exist_ok=True)

    stages: dict[str, dict] = {}
    t0 = time.monotonic()

    uma = run_one("uma_complex", {
        "receptor_code": args.receptor,
        "analyte_code": args.analyte,
        "pose_code": args.pose,
        "fmax_eV_per_A": 0.08,
        "max_steps": args.uma_max_steps,
    }, timeout=args.timeout)
    stages["uma_complex"] = uma
    sys.stderr.write(f"uma_complex: {uma['verdict']} "
                     f"{uma['observable']['value'] if uma.get('observable') else None} "
                     f"({time.monotonic() - t0:.0f} s)\n")
    if uma["verdict"] != "supported":
        _dump(out, args, stages, None)
        return 1

    xtb = run_one("xtb_complex", {
        "fmax_eV_per_A": 0.08,
        "max_steps": args.xtb_max_steps,
    }, timeout=args.timeout, artifacts=uma["artifacts"])
    stages["xtb_complex"] = xtb
    sys.stderr.write(f"xtb_complex: {xtb['verdict']} "
                     f"{xtb['observable']['value'] if xtb.get('observable') else None} "
                     f"({time.monotonic() - t0:.0f} s)\n")
    if xtb["verdict"] != "supported":
        _dump(out, args, stages, None)
        return 1

    dft = run_one("pyscf_complex", {
        "functional_code": args.functional,
        "basis_code": args.basis,
        "grid_level": 1,
    }, timeout=args.timeout, artifacts=xtb["artifacts"])
    stages["pyscf_complex"] = dft
    sys.stderr.write(f"pyscf_complex: {dft['verdict']} "
                     f"{dft['observable']['value'] if dft.get('observable') else None} "
                     f"({time.monotonic() - t0:.0f} s)\n")
    if dft["verdict"] != "supported":
        _dump(out, args, stages, None)
        return 1

    xtb_aq = xtb["observable"]["value"]
    xtb_gas = _secondary(xtb, "gas_phase_frozen_fragment_interaction_energy_eV")
    dft_gas = dft["observable"]["value"]
    pose_half = _secondary(xtb, "aqueous_pose_sensitivity_half_width_eV")
    basis_half = _secondary(dft, "basis_refinement_half_width_eV")
    if basis_half is None:
        basis_half = _secondary(dft, "basis_sensitivity_half_width_eV")

    delta = {
        "xtb_aqueous_interaction_eV": xtb_aq,
        "xtb_gas_interaction_eV": xtb_gas,
        "dft_gas_interaction_eV": dft_gas,
        "delta_corrected_interaction_eV": xtb_aq + (dft_gas - xtb_gas),
        "xtb_aqueous_pose_half_width_eV": pose_half,
        "dft_basis_half_width_eV": basis_half,
    }
    _dump(out, args, stages, delta)
    sys.stdout.write(json.dumps(delta, indent=1) + "\n")
    sys.stderr.write(f"wrote {out}\n")
    return 0


def _dump(out: Path, args, stages: dict, delta: dict | None) -> None:
    payload = {
        "receptor_code": args.receptor,
        "analyte_code": args.analyte,
        "pose_code": args.pose,
        "pyscf_functional_code": args.functional,
        "pyscf_basis_code": args.basis,
        "construction": (
            stages.get("uma_complex", {}).get("artifacts", [{}])[0]
            .get("content", {}).get("construction")),
        "verdicts": {k: v.get("verdict") for k, v in stages.items()},
        "verdict_reasons": {k: v.get("verdict_reason") for k, v in stages.items()},
        "non_passing_gates": {
            k: [{"name": g.get("name"), "kind": g.get("kind"),
                 "status": g.get("status"), "detail": g.get("detail")}
                for g in (v.get("gates") or [])
                if g.get("status") not in ("passed", "not_applicable")]
            for k, v in stages.items()},
        "minimum_interfragment_distance_A": {
            k: _secondary(v, "minimum_interfragment_distance_A") for k, v in stages.items()},
        "result_sha256": {k: v.get("result_sha256") for k, v in stages.items()},
        "request_sha256": {k: v.get("request_sha256") for k, v in stages.items()},
        "observables": {
            k: (v.get("observable") or {}).get("value") for k, v in stages.items()},
        "binding_delta_inputs": delta,
    }
    out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
