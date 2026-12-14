#!/usr/bin/env python3
"""Mutation test for tools/verify_agreement.py.

A verifier that has only ever been run on the correct decision has not been tested; it has
been demonstrated. This script makes one targeted edit at a time to a COPY of the study --
never to the study itself -- re-runs verify_agreement.py against the copy, and requires a
non-zero exit for every mutation. A mutation that still PASSES is a hole in the verifier and
is reported as a failure of this script.

    <lane>/.venv-lane/bin/python -B tools/mutate_and_recheck.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
LANE = STUDY.parents[1]
PYTHON = LANE / ".venv-lane" / "bin" / "python"
RESULTS = "results/two_potential_agreement"


def load(root: Path, rel: str):
    return json.loads((root / rel).read_text("utf-8"))


def save(root: Path, rel: str, payload) -> None:
    (root / rel).write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                            encoding="utf-8")


def rehash(root: Path) -> None:
    """Re-stamp decision_sha256 so the mutation is not caught by the hash alone.

    Without this, every mutation would be caught by one check and the other twenty would
    never be exercised -- which is how a verifier ends up with exactly one working test.
    """
    sys.path.insert(0, str(LANE / "src"))
    from contract import digest
    decision = load(root, "outputs/decision.json")
    body = {k: v for k, v in decision.items() if k != "decision_sha256"}
    decision["decision_sha256"] = digest(body)
    save(root, "outputs/decision.json", decision)


# Each mutation takes the copied study root and edits it in place.
def m_hash_only(root):
    d = load(root, "outputs/decision.json")
    d["decision_sha256"] = "0" * 64
    save(root, "outputs/decision.json", d)


def m_tier_promoted(root):
    d = load(root, "outputs/decision.json")
    widest = max(d["selected_design"]["ranked_by_how_much_the_answer_depends_on_the_potential"],
                 key=lambda r: r["spread_eV"])["pair"]
    for name, members in d["selected_design"]["tiers"].items():
        if widest in members:
            members.remove(widest)
    d["selected_design"]["tiers"]["A_trusted"].append(widest)
    d["selected_design"]["tiers"]["A_trusted"].sort()
    d["selected_design"]["tier_assignment"][widest]["tier"] = "A_trusted"
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_tier_demoted(root):
    d = load(root, "outputs/decision.json")
    victim = d["selected_design"]["tiers"]["A_trusted"][0]
    d["selected_design"]["tiers"]["A_trusted"].remove(victim)
    d["selected_design"]["tiers"]["C_not_trusted"].append(victim)
    d["selected_design"]["tier_assignment"][victim]["tier"] = "C_not_trusted"
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_spread_shrunk(root):
    d = load(root, "outputs/decision.json")
    victim = d["selected_design"]["tiers"]["A_trusted"][0]
    d["selected_design"]["tier_assignment"][victim]["spread_eV"] = 0.0001
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_barrier_changed(root):
    d = load(root, "outputs/decision.json")
    victim = d["selected_design"]["tiers"]["A_trusted"][0]
    d["selected_design"]["tier_assignment"][victim]["barrier_eV"] += 0.05
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_boundary_widened(root):
    d = load(root, "outputs/decision.json")
    d["selection_objective"]["tier_boundaries_eV"]["A_trusted_max"] = 5.0
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_pair_dropped(root):
    d = load(root, "outputs/decision.json")
    dropped = d["selected_design"]["declared_pair_set"].pop()
    for members in d["selected_design"]["tiers"].values():
        if dropped in members:
            members.remove(dropped)
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_evidence_hash(root):
    d = load(root, "outputs/decision.json")
    d["engine_evidence"][0]["sha256"] = "f" * 64
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_bindings_trimmed(root):
    d = load(root, "outputs/decision.json")
    d["engine_evidence"][0]["application_input_bindings"].pop("run_check_potential")
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_bindings_altered(root):
    d = load(root, "outputs/decision.json")
    d["engine_evidence"][0]["application_input_bindings"]["supercell_a"] = 3
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_record_barrier_edited(root):
    pair = sorted(p.stem for p in (root / RESULTS).glob("*.json")
                  if not p.name.endswith(".provenance.json"))[0]
    rec = load(root, f"{RESULTS}/{pair}.json")
    rec["observable"]["value"] = float(rec["observable"]["value"]) + 0.2
    save(root, f"{RESULTS}/{pair}.json", rec)


def m_record_request_edited(root):
    pair = sorted(p.stem for p in (root / RESULTS).glob("*.json")
                  if not p.name.endswith(".provenance.json"))[0]
    rec = load(root, f"{RESULTS}/{pair}.json")
    rec["request"]["supplied"]["supercell_c"] = 3
    save(root, f"{RESULTS}/{pair}.json", rec)


def m_risk_flags_emptied(root):
    d = load(root, "outputs/decision.json")
    d["risk_flags"] = [{"flag": "none", "detail": "none"}]
    save(root, "outputs/decision.json", d)
    rehash(root)


def m_do_not_merge_removed(root):
    d = load(root, "outputs/decision.json")
    text = json.dumps(d).replace("DO NOT MERGE", "cleared for merge")
    save(root, "outputs/decision.json", json.loads(text))
    rehash(root)


def m_record_deleted(root):
    pair = sorted(p for p in (root / RESULTS).glob("*.json")
                  if not p.name.endswith(".provenance.json"))[0]
    pair.unlink()


MUTATIONS = [
    ("decision_sha256 zeroed", m_hash_only),
    ("a tier-B/C pair promoted into tier A", m_tier_promoted),
    ("a tier-A pair demoted into tier C", m_tier_demoted),
    ("a published spread shrunk to 0.0001 eV", m_spread_shrunk),
    ("a published barrier moved by 0.05 eV", m_barrier_changed),
    ("the tier-A boundary widened to 5 eV", m_boundary_widened),
    ("one declared pair dropped from the set", m_pair_dropped),
    ("an evidence sha256 replaced", m_evidence_hash),
    ("a parameter removed from application_input_bindings", m_bindings_trimmed),
    ("a parameter value changed in application_input_bindings", m_bindings_altered),
    ("a barrier edited inside a contract record", m_record_barrier_edited),
    ("a request parameter edited inside a contract record", m_record_request_edited),
    ("risk_flags replaced with a stub", m_risk_flags_emptied),
    ("the DO NOT MERGE statement removed", m_do_not_merge_removed),
    ("one contract record deleted", m_record_deleted),
]


def main() -> int:
    # Control: the untouched study must PASS, or every mutation below proves nothing.
    env = dict(os.environ, PHYSROUTE_LANE_ROOT=str(LANE))
    base = subprocess.run([str(PYTHON), "-B", str(STUDY / "tools" / "verify_agreement.py")],
                          capture_output=True, text=True, cwd=str(STUDY), env=env)
    rows = [{"mutation": "NONE (control)", "exit_code": base.returncode,
             "expected": 0, "ok": base.returncode == 0}]

    holes = 0 if base.returncode == 0 else 1
    for label, mutate in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / STUDY.name
            shutil.copytree(STUDY, root)
            mutate(root)
            proc = subprocess.run(
                [str(PYTHON), "-B", str(root / "tools" / "verify_agreement.py")],
                capture_output=True, text=True, cwd=str(root), env=env)
            caught = proc.returncode != 0
            rows.append({"mutation": label, "exit_code": proc.returncode,
                         "expected": "non-zero", "ok": caught,
                         "first_failure": (proc.stdout + proc.stderr).strip()
                         .splitlines()[-1][:160] if not caught else None})
            if not caught:
                holes += 1

    print(json.dumps(rows, indent=1))
    if holes:
        print(f"\nFAIL: {holes} mutation(s) were NOT caught -- the verifier has holes",
              file=sys.stderr)
        return 1
    print(f"\nPASS: control passes and all {len(MUTATIONS)} mutations are caught")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
