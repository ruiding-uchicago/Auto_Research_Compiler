"""Dispatch and retain every solver record this study needs. Idempotent.

Separate from run_pipeline.py on purpose: the engine calls are expensive and must survive a
session interruption, so they are done once, written to outputs/records/, and consumed
afterwards by `run_pipeline.py`, which touches no solver.

THE SITE IS UNIFORM, AND THAT IS THE POINT
    Every metal is screened at the SAME site -- atop on (111) -- so the comparison is
    like for like. This is deliberate. The prior ORR branch screened each metal at its own
    scan minimum and then had to record, as its own defect, that "the site is not the same
    on every metal"; a uniform site removes that. Atop is also where the lane's certified
    Pt(111) OH anchor lives, at both of the sites it certifies.

    Nothing is hidden by this: ONE surface record per metal already carries the engine's
    own four-site scan, so each metal's own preferred site and its degenerate set are
    published beside the screen, and a metal whose atop is more than the 20 meV degeneracy
    floor above its own minimum is refused promotion rather than screened flatteringly.

    pass 1  one uma_surface record per metal at atop. That single record carries the
            four-site scan, the 4/5/6-layer thickness ladder and the 3x3 coverage probe,
            so neither the site comparison nor the finite-size interval costs a run.
    pass 2  one uma_vibrations record per metal at atop, rebuilt at that metal's OWN
            relaxed lattice constant from pass 1. That is what makes the pair matched.
    pass 3  the anchor's degenerate second leg (Pt bridge), surface and Hessian, because
            the engine puts every site on Pt(111) inside the degeneracy floor and a screen
            referenced to one arbitrary member of that set would hide the shift.
    pass 4  the oxygen-reference negative control on two metals.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
RECORDS = HERE / "outputs" / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import stable_bytes, verify   # noqa: E402
from lane import run_one                    # noqa: E402

STUDY_ID = "orr_oh_screening_tier"
WORKER_TIMEOUT_S = 3600.0

SITE_NAMES = ("ontop", "bridge", "fcc", "hcp")
ADSORBATE_OH = 3
ANCHOR_Z = 78
SCREEN_SITE_CODE = 0                 # atop, uniform across every metal
ANCHOR_SECOND_LEG_CODE = 1           # bridge, the anchor's other lane-certified site
SITE_DEGENERACY_EV = 0.02

# Five of the nine fcc metals this engine can build. Cu, Rh, Ir and Au are NOT computed and
# are named in the decision as a declared COMPUTE-BUDGET exclusion, not as refusals: the box
# this ran on was carrying another workspace's UMA job at a load average near 190 on 16
# cores, and a surface record costing ~290 s of CPU was taking ~48 min of wall clock.
METALS = {13: "Al", 28: "Ni", 46: "Pd", 47: "Ag", 78: "Pt"}

# EXECUTION ORDER ONLY -- it changes nothing about the science, and the decision iterates
# METALS above. Ordered cheapest-completion-first so that a COMPLETE, verifiable study
# exists as early as possible and only grows afterwards: Al and Ni already have surface
# records, so they need one Hessian each; then the control; then the two candidates that
# need both halves.
PRIORITY = (13, 28, 46, 47)

# The anchor is IMPORTED, not recomputed. These four runs in the certified lane are the
# matched-lattice Pt(111) OH anchor at both of the sites the lane certifies, and their
# request parameters are byte-identical to the ones this study asks for. Reusing another
# study's retained runs rather than repeating them is this repository's own practice --
# `hydrogen_electrode_catalyst` states that seven of its surface records and eight of its
# vibrational records are `cathodic_protection_setpoint`'s retained runs. Recomputing them
# here would produce the same numbers with worse provenance: these have already been
# mutation-tested against `tools/validate_surface_vibration_lattice.py`.
LANE_ANCHOR_RUNS = {
    ("uma_surface", "Pt_OH_at_ontop"): "orr_pt_oh_atop_surface_20260816",
    ("uma_surface", "Pt_OH_at_bridge"): "orr_pt_oh_bridge_surface_20260816",
    ("uma_vibrations", "Pt_OH_vib_at_ontop"): "orr_matched_pt_oh_atop_postreview_20260816",
    ("uma_vibrations", "Pt_OH_vib_at_bridge"):
        "orr_matched_pt_oh_bridge_postreview_20260816",
}
# The anchor runs are read from `runs/<run_id>/` under the verifier root.
CERTIFIED_LANE = LANE

SLAB = {"facet_code": 0, "adsorbate_code": ADSORBATE_OH, "supercell_size": 2,
        "n_layers": 5, "free_layers": 2, "vacuum_angstrom": 10.0}
TEMPERATURE_K = 298.15
# ONE control record is enough, and it is a stronger control than two.
# `adsorption_energy_water_referenced_eV` is adslab - slab - (E_H2O - 1/2 E_H2), which
# contains NO O2 term, so the quantity this study reads is EXACTLY invariant to the oxygen
# reference by construction, while the elemental primary shifts by 0.236 eV per oxygen atom.
# One record on the anchor exhibits both halves of that at once.
CONTROL_METALS = (78,)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(engine: str, case: str, supplied: dict[str, Any]):
    """Retain the record whatever verdict comes back. A refusal is evidence, not a failure."""
    cached = reusable(engine, case, supplied)
    if cached is not None:
        print(f"  reuse  {engine:15s} {case:30s} {cached[0]['verdict']}", flush=True)
        return cached[0]
    t = time.monotonic()
    record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": f"physroute.{STUDY_ID}.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    print(f"  ran    {engine:15s} {case:30s} {record['verdict']:14s} "
          f"{time.monotonic() - t:6.1f}s", flush=True)
    return record


def secondary(record: dict[str, Any], name: str):
    for item in record.get("secondary_observables", []):
        if item.get("name") == name:
            return item.get("value")
    return None


def surface_request(z: int, site_code: int, oxygen_reference_code: int = 0):
    return dict(SLAB, metal_atomic_number=z, site_code=site_code,
                oxygen_reference_code=oxygen_reference_code)


def vibration_request(z: int, site_code: int, lattice: float):
    return {"metal_atomic_number": z, "facet_code": 0, "adsorbate_code": ADSORBATE_OH,
            "site_code": site_code, "supercell_size": 2, "n_layers": 5, "free_layers": 2,
            "vacuum_angstrom": 10.0, "lattice_constant_angstrom": float(lattice),
            "temperature_K": TEMPERATURE_K}


def import_lane_anchor() -> None:
    """Retain the certified lane's matched Pt anchor as this study's own evidence.

    Refuses anything whose request parameters are not EXACTLY the ones this study asks for,
    so an import can never quietly substitute a differently-built slab for the anchor the
    whole screen is referenced to.
    """
    expected = {
        ("uma_surface", "Pt_OH_at_ontop"): surface_request(ANCHOR_Z, 0),
        ("uma_surface", "Pt_OH_at_bridge"): surface_request(ANCHOR_Z, 1),
    }
    for key, run_id in LANE_ANCHOR_RUNS.items():
        engine, case = key
        folder = CERTIFIED_LANE / "runs" / run_id
        files = [p for p in sorted(folder.glob("*.json")) if p.name != "RUN_MANIFEST.json"]
        if len(files) != 1:
            print(f"  IMPORT SKIPPED {case}: {folder} holds {len(files)} record(s)",
                  flush=True)
            continue
        record = json.loads(files[0].read_text(encoding="utf-8"))
        if not verify(record):
            raise RuntimeError(f"{run_id}: lane record does not match its own hash")
        if record["engine"]["id"] != engine:
            raise RuntimeError(f"{run_id}: expected {engine}, got {record['engine']['id']}")
        if record["verdict"] != "supported":
            raise RuntimeError(f"{run_id}: anchor leg is {record['verdict']}")
        supplied = record["request"]["supplied"]
        if engine == "uma_vibrations":
            # The Hessian's lattice must be the one the SURFACE record relaxed to, which is
            # what makes the pair matched. Read it from the imported surface leg rather than
            # trusting the number written in the vibration request.
            site_code = int(supplied["site_code"])
            surf = reusable("uma_surface", f"Pt_OH_at_{SITE_NAMES[site_code]}",
                            surface_request(ANCHOR_Z, site_code))
            if surf is None:
                raise RuntimeError(f"{run_id}: import the surface leg before the Hessian")
            lattice = secondary(surf[0], "relaxed_lattice_constant_angstrom")
            want = vibration_request(ANCHOR_Z, site_code, float(lattice))
        else:
            want = expected[key]
        if supplied != want:
            raise RuntimeError(
                f"{run_id}: the lane record was not built the way this study asks.\n"
                f"  lane:     {json.dumps(supplied, sort_keys=True)}\n"
                f"  required: {json.dumps(want, sort_keys=True)}")
        if reusable(engine, case, supplied) is not None:
            print(f"  reuse  {engine:15s} {case:30s} already imported", flush=True)
            continue
        record.pop("duration_seconds", None)
        path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
        write_json(path, {
            "schema": f"physroute.{STUDY_ID}.record.v1",
            "study_id": STUDY_ID, "case_id": case, "engine": engine,
            "record": record, "record_sha256": record["result_sha256"],
            "request_sha256": record["request_sha256"],
            "imported_from_certified_lane_run": run_id,
            "why_imported_rather_than_recomputed": (
                "this is the certified lane's own matched-lattice Pt(111) OH anchor, "
                "already mutation-tested against "
                "tools/validate_surface_vibration_lattice.py. Its request parameters are "
                "byte-identical to the ones this study asks for, so recomputing it would "
                "reproduce the same numbers with worse provenance."),
        })
        print(f"  import {engine:15s} {case:30s} {record['verdict']:14s} "
              f"from runs/{run_id}", flush=True)


def matched_hessian(z: int, symbol: str, site_code: int, surface: dict[str, Any]) -> None:
    """One Hessian at the SAME site, on the surface record's OWN relaxed lattice."""
    site = SITE_NAMES[site_code]
    if surface.get("verdict") != "supported":
        print(f"  {symbol}: surface at {site} is {surface.get('verdict')}; no Hessian "
              f"is requested for it", flush=True)
        return
    lattice = secondary(surface, "relaxed_lattice_constant_angstrom")
    if not lattice or lattice <= 0:
        print(f"  {symbol}: no relaxed lattice constant; no Hessian", flush=True)
        return
    execute("uma_vibrations", f"{symbol}_OH_vib_at_{site}",
            vibration_request(z, site_code, float(lattice)))


def main() -> int:
    site = SITE_NAMES[SCREEN_SITE_CODE]

    print("PASS 0: import the certified lane's matched Pt anchor, both legs")
    import_lane_anchor()

    # The control comes before the candidates: it depends on nothing else, and verify.py
    # requires it, so a complete and verifiable study should not be waiting on it.
    print("\nPASS 1: the oxygen-reference negative control on the anchor")
    for z in CONTROL_METALS:
        symbol = METALS[z]
        execute("uma_surface", f"{symbol}_OH_at_{site}_oxygen_reference_control",
                surface_request(z, SCREEN_SITE_CODE, oxygen_reference_code=1))

    print(f"\nPASS 2: candidates, cheapest-completion-first")
    surfaces: dict[int, dict[str, Any]] = {}
    for z in PRIORITY:
        symbol = METALS[z]
        surfaces[z] = execute("uma_surface", f"{symbol}_OH_at_{site}",
                              surface_request(z, SCREEN_SITE_CODE))
        matched_hessian(z, symbol, SCREEN_SITE_CODE, surfaces[z])

    print("\nPASS 3 site report: where each metal actually prefers OH")
    anchor = reusable("uma_surface", f"Pt_OH_at_{site}",
                      surface_request(ANCHOR_Z, SCREEN_SITE_CODE))
    if anchor is not None:
        surfaces[ANCHOR_Z] = anchor[0]
    for z, symbol in METALS.items():
        record = surfaces.get(z)
        if record is None:
            print(f"  {symbol}: no surface record yet")
            continue
        scan = record.get("diagnostics", {}).get("site_energies_eV") or {}
        if not scan:
            print(f"  {symbol}: no site scan (verdict {record['verdict']})")
            continue
        floor = min(scan.values())
        offset = scan.get(site, floor) - floor
        degenerate = sorted(s for s, v in scan.items() if v - floor <= SITE_DEGENERACY_EV)
        print(f"  {symbol}: minimum {min(scan, key=scan.get):6s}  {site} is "
              f"{1000 * offset:6.1f} mV above it  degenerate={degenerate}"
              + ("" if offset <= SITE_DEGENERACY_EV
                 else "   <-- OFF ITS OWN MINIMUM"), flush=True)

    print("HARVEST COMPLETE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
