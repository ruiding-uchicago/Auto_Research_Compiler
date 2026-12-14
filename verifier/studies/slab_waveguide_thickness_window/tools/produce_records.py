#!/usr/bin/env python3
"""Produce every record of this study, all of them against ONE worker version, or abort.

    lane_python -B tools/produce_records.py

Each case is a real `lane.run_one` call through src/lane.py. The engine is not in
src/engines.py yet -- it cannot be until this study exists -- so its ENTRY is loaded from
_registry_fragments/slab_mode_eigengate.py and inserted into `engines.ENGINES` BEFORE
src/lane.py is imported, so that every module-level table the lane derives from the registry
is built with this engine present, exactly as it will be after the merge. No shared lane
file is edited. Once the engine is registered this indirection can be deleted and the body
of `run()` becomes a plain `lane.run_one`.

The worker file is re-hashed after every case and nothing is written unless the hash is
unchanged from the start of the run: a study whose records were produced half against one
version of an engine and half against another is not one measurement, and this engine was
being edited concurrently while this study was first produced.
"""
import hashlib, importlib.util, json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
LANE = STUDY.parent.parent
sys.path.insert(0, str(LANE / "src"))

import engines as _engines                                              # noqa: E402

if "slab_mode_eigengate" not in _engines.ENGINES:
    _spec = importlib.util.spec_from_file_location(
        "_slab_fragment", str(LANE / "_registry_fragments" / "slab_mode_eigengate.py"))
    _frag = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_frag)
    _engines.ENGINES["slab_mode_eigengate"] = _frag.ENTRY

import lane                                                            # noqa: E402


class runner:                                       # keeps the call sites below readable
    lane = lane

    @staticmethod
    def run(params, timeout=1800.0):
        return lane.run_one("slab_mode_eigengate", params, timeout=timeout)


W = LANE / "workers" / "slab_mode_eigengate.py"
OUT = STUDY / "results"

CASES = [
 ("W01_selected_175nm", {"slab_thickness_nm": 175.0, "continuation_steps": 200}),
 ("W02_tolerance_thin_157p5nm", {"slab_thickness_nm": 157.5, "continuation_steps": 200}),
 ("W03_tolerance_thick_192p5nm", {"slab_thickness_nm": 192.5, "continuation_steps": 200}),
 ("W04_runner_up_200nm", {"slab_thickness_nm": 200.0, "continuation_steps": 200}),
 ("W05_below_coupler_floor_144nm", {"slab_thickness_nm": 144.0, "continuation_steps": 200}),
 ("W06_determinacy_edge_inside_730nm", {"slab_thickness_nm": 730.0, "continuation_steps": 200, "branch_scan_points": 6000}),
 ("W07_determinacy_edge_outside_733nm", {"slab_thickness_nm": 733.0, "continuation_steps": 200, "branch_scan_points": 6000}),
 ("W08_near_fold_1148nm_both_pinned", {"slab_thickness_nm": 1148.0, "continuation_steps": 400, "branch_scan_points": 6000}),
 ("W09_fold_band_tie_1000nm", {"slab_thickness_nm": 1000.0, "continuation_steps": 400, "branch_scan_points": 6000}),
 ("W10_exact_inversion_765p687nm", {"slab_thickness_nm": 765.686970459, "continuation_steps": 200}),
 ("W11_above_fold_refused_1149nm", {"slab_thickness_nm": 1149.0, "continuation_steps": 400, "branch_scan_points": 6000}),
 ("W12_above_fold_refused_1200nm", {"slab_thickness_nm": 1200.0, "continuation_steps": 400, "branch_scan_points": 6000}),
 ("W13_step_guard_fires_600nm_default_steps", {"slab_thickness_nm": 600.0}),
 ("W14_near_fold_1148nm_scan_only_pinned", {"slab_thickness_nm": 1148.0, "branch_scan_points": 6000}),
 ("W15_ladder_225nm", {"slab_thickness_nm": 225.0, "continuation_steps": 200}),
 ("W16_ladder_250nm", {"slab_thickness_nm": 250.0, "continuation_steps": 200}),
 ("W17_ladder_300nm", {"slab_thickness_nm": 300.0, "continuation_steps": 200}),
 ("W18_ladder_400nm", {"slab_thickness_nm": 400.0, "continuation_steps": 200}),
 ("W19_ladder_500nm", {"slab_thickness_nm": 500.0, "continuation_steps": 200}),
 ("W20_ladder_600nm", {"slab_thickness_nm": 600.0, "continuation_steps": 200}),
 ("W21_ladder_700nm", {"slab_thickness_nm": 700.0, "continuation_steps": 200}),
 ("W22_ladder_725nm", {"slab_thickness_nm": 725.0, "continuation_steps": 200}),
 ("W23_coupler_floor_crossing_148nm", {"slab_thickness_nm": 148.0, "continuation_steps": 200}),
 ("W24_coupler_floor_crossing_150nm", {"slab_thickness_nm": 150.0, "continuation_steps": 200}),
 ("W25_fold_band_tie_1100nm", {"slab_thickness_nm": 1100.0, "continuation_steps": 400, "branch_scan_points": 6000}),
 ("W26_determinacy_edge_inside_730nm_scan20000", {"slab_thickness_nm": 730.0, "continuation_steps": 200, "branch_scan_points": 20000}),
 ("W27_determinacy_edge_outside_731nm", {"slab_thickness_nm": 731.0, "continuation_steps": 200, "branch_scan_points": 6000}),
 ("W28_material_sensitivity_epsz_minus5pct", {"slab_thickness_nm": 175.0, "continuation_steps": 200, "eps_out_of_plane": -2.85}),
 ("W29_material_sensitivity_epsz_plus5pct", {"slab_thickness_nm": 175.0, "continuation_steps": 200, "eps_out_of_plane": -3.15}),
]

def wh():
    return hashlib.sha256(W.read_bytes()).hexdigest()

h0 = wh()
print("WORKER_SHA256_START", h0, flush=True)
staged = {}
for name, params in CASES:
    t = time.time()
    rec = runner.run(params)
    h = wh()
    if h != h0:
        print("ABORT worker changed mid-run:", h, flush=True)
        sys.exit(2)
    staged[name] = json.dumps(runner.lane.sanitize(rec), indent=1, sort_keys=True) + "\n"
    o = rec["observable"]
    print(json.dumps({"case": name, "verdict": rec["verdict"], "N": o["value"],
                      "hw": o["uncertainty"].get("half_width"),
                      "failed": [g["name"] for g in rec["gates"] if g["status"] == "failed"],
                      "s": round(time.time() - t, 1)}), flush=True)
if wh() != h0:
    print("ABORT worker changed before staging was written", flush=True); sys.exit(2)
for name, body in staged.items():
    (OUT / (name + ".json")).write_text(body, encoding="utf-8")
# The hash of the worker that produced these records, written by the run that produced them.
# tools/assemble_decision.py reads it from here rather than hashing the worker at assembly
# time, which would name a different moment.
PROV = STUDY / "outputs" / "PRODUCTION_PROVENANCE.json"
side = json.loads(PROV.read_text(encoding="utf-8"))
side["worker_sha256"] = h0
side["records_produced"] = len(staged)
PROV.write_text(json.dumps(side, indent=1) + "\n", encoding="utf-8")
print("WORKER_SHA256_END", wh(), flush=True)
print("WROTE", len(staged), flush=True)
