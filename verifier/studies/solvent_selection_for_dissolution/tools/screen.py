#!/usr/bin/env python3
"""Re-run the whole screen through src/lane.py and compare against the stored records.

    lane_python -B tools/screen.py --check      # re-run and diff against results/ (default)
    lane_python -B tools/screen.py --write DIR  # re-run and write fresh records to DIR

The 37 records in results/ were produced by exactly the parameter sets this file builds.
They were produced before `polymer_solvent_miscibility` existed in src/engines.py -- it
could not, because studies/portfolio.py refuses a registry entry with no study behind it --
so the runs went through a scratch COPY of src/engines.py that carried the ENTRY from
_registry_fragments/polymer_solvent_miscibility.py, with the real worker and the real
lane interpreter. Nothing about the run differed: the records name the real
`.venv-lane/bin/python` and the real worker, and re-running the decalin case through the
merged registry reproduces `result_sha256` bit for bit, every field identical except the
hash-excluded `duration_seconds`. --check is how you confirm that for all 37.

The candidate list, the state variables and the chi declaration rule are all in
PREREGISTERED.json in words; this file is the same thing in code, and
tools/verify_selection.py re-derives the chi rule a third time from the worker's shelf so
that agreement between the three is not an accident of copying.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
ENGINE = "polymer_solvent_miscibility"
R_GAS = 8.314462618
T_REF = 298.15
HANSEN_ENTROPIC = 0.34
DECLARATION_PREFACTOR = 1.0            # the DECLARED chi: plain regular solution
CHECK_PREFACTOR = 0.6                  # the engine's own independent leg

spec = importlib.util.spec_from_file_location(
    "pms_worker", os.path.join(LANE, "workers", "polymer_solvent_miscibility.py"))
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

FIXED = {
    "polymer_code": 0, "polymer_volume_fraction": 0.05, "crystallinity": 0.70,
    "lamella_thickness_nm": 25.0, "fold_surface_energy_mJ_per_m2": 0.0,
    "chi_solvent_a_solvent_b": 0.0, "chi_enthalpic_fraction": 0.5, "chi_uncertainty": 0.05,
    "degree_of_polymerization": 7000.0, "temperature_search_low_K": 200.0,
    "temperature_search_high_K": 800.0, "hansen_entropic_chi": HANSEN_ENTROPIC,
    "hansen_prefactor": CHECK_PREFACTOR, "chi_model_spread_tolerance_K": 20.0,
    "van_t_hoff_relative_tolerance": 0.001,
    "heat_of_fusion_recovery_relative_tolerance": 0.001, "chi_recovery_tolerance": 0.02,
    "exact_root_agreement_K": 1e-06, "bisection_iterations": 40,
}
MIXTURES = [(12, 0, 0.50), (12, 6, 0.50), (0, 6, 0.70), (0, 10, 0.50), (12, 10, 0.50)]
MAP = json.load(open(os.path.join(HERE, "record_map.json"), encoding="utf-8"))


def declared_chi(code, v1_mix):
    d2 = W._hansen_distance_squared(W.POLYMERS[FIXED["polymer_code"]], W.SOLVENTS[code])
    return round(HANSEN_ENTROPIC + DECLARATION_PREFACTOR * v1_mix * d2 / (R_GAS * T_REF), 6)


def pure(code, **over):
    v1 = W.SOLVENTS[code]["V_cm3_per_mol"]
    chi = declared_chi(code, v1)
    return dict(FIXED, solvent_a_code=code, solvent_b_code=code,
                solvent_a_volume_fraction=1.0, chi_polymer_solvent_a=chi,
                chi_polymer_solvent_b=chi, **over)


def cases():
    out = {}
    for code in sorted(W.SOLVENTS):
        out["P%02d" % code] = pure(code)
    for a, b, psi in MIXTURES:
        v1 = psi * W.SOLVENTS[a]["V_cm3_per_mol"] + (1 - psi) * W.SOLVENTS[b]["V_cm3_per_mol"]
        out["M%d%d_%02d" % (a, b, round(psi * 100))] = dict(
            FIXED, solvent_a_code=a, solvent_b_code=b, solvent_a_volume_fraction=psi,
            chi_polymer_solvent_a=declared_chi(a, v1),
            chi_polymer_solvent_b=declared_chi(b, v1))
    for sig in (63.0, 117.0):
        out["S_sigma%d" % sig] = pure(12, fold_surface_energy_mJ_per_m2=sig)
    for l in (17.5, 32.5):
        out["S_l%s" % str(l).replace(".", "p")] = pure(12, lamella_thickness_nm=l)
    for x in (0.60, 0.80):
        out["S_xc%d" % round(x * 100)] = pure(12, crystallinity=x)
    for phi in (0.02, 0.10):
        out["S_phi%d" % round(phi * 1000)] = pure(12, polymer_volume_fraction=phi)
    out["C_tol_sigma63"] = pure(0, fold_surface_energy_mJ_per_m2=63.0)
    out["C_tol_sigma117"] = pure(0, fold_surface_energy_mJ_per_m2=117.0)
    out["C_tol_l17p5"] = pure(0, lamella_thickness_nm=17.5)
    out["C_tol_l32p5"] = pure(0, lamella_thickness_nm=32.5)
    out["C_pxy_sigma63"] = pure(6, fold_surface_energy_mJ_per_m2=63.0)
    out["C_pxy_sigma117"] = pure(6, fold_surface_energy_mJ_per_m2=117.0)
    out["V_fh0"] = pure(12, chi_enthalpic_fraction=0.0)
    out["V_fh0_toluene"] = pure(0, chi_enthalpic_fraction=0.0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", metavar="DIR", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    all_cases = cases()
    assert sorted(all_cases) == sorted(MAP), (set(all_cases) ^ set(MAP))
    interp = os.path.join(LANE, ".venv-lane", "bin", "python")
    out_dir = args.write or os.path.join(HERE, "_rerun")
    os.makedirs(out_dir, exist_ok=True)
    bad = []
    for cid in sorted(all_cases):
        rid = "sel_rerun_" + cid
        proc = subprocess.run(
            [interp, "-B", "src/lane.py", "run", "--engine", ENGINE,
             "--params", json.dumps(all_cases[cid]), "--run-id", rid],
            cwd=LANE, capture_output=True, text=True)
        found = [p for p in glob.glob(os.path.join(LANE, "runs", rid, "*.json"))
                 if "MANIFEST" not in p]
        if len(found) != 1:
            print("  %-16s NO RECORD  %s" % (cid, (proc.stderr or "").strip()[-160:]))
            bad.append(cid)
            continue
        dst = os.path.join(out_dir, MAP[cid].replace("/", "__"))
        shutil.copy(found[0], dst)
        fresh = json.load(open(dst, encoding="utf-8"))
        stored_path = os.path.join(STUDY, "results", MAP[cid])
        stored = json.load(open(stored_path, encoding="utf-8"))
        same = fresh["result_sha256"] == stored["result_sha256"]
        print("  %-16s %-13s %s" % (cid, fresh["verdict"],
                                    "reproduces the stored record"
                                    if same else "DIFFERS from the stored record"))
        if not same:
            bad.append(cid)
    print()
    if bad:
        print("%d case(s) did not reproduce: %s" % (len(bad), bad))
        return 1
    print("all %d records reproduce bit for bit (result_sha256)" % len(all_cases))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
