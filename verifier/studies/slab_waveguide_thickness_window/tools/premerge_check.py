#!/usr/bin/env python3
"""Dry-run the merge: does studies/portfolio.py accept this study as the engine's evidence?

    lane_python -B tools/premerge_check.py

Nothing is edited. The engine ENTRY is injected into engines.ENGINES, the study id is
appended to portfolio.POSITIVE_STUDIES, and a merged copy of studies/index.json carrying
this study's INDEX_ENTRY is written to a scratch path and handed to portfolio.validate().
"""
import importlib.util, json, sys, tempfile
from pathlib import Path

LANE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "studies"))

import engines as em
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

eng = load("_eng_frag", LANE / "_registry_fragments" / "slab_mode_eigengate.py")
em.ENGINES["slab_mode_eigengate"] = eng.ENTRY
study = load("_study_frag", LANE / "_registry_fragments" / "slab_waveguide_thickness_window.study.py")

import portfolio
portfolio.POSITIVE_STUDIES = portfolio.POSITIVE_STUDIES + (study.POSITIVE_STUDY,)

index = json.loads((LANE / "studies" / "index.json").read_text(encoding="utf-8"))
index["studies"] = [s for s in index["studies"] if s["id"] != study.POSITIVE_STUDY]
index["studies"].append(study.INDEX_ENTRY)
tmpdir = Path(tempfile.mkdtemp(prefix="slab_window_premerge_"))
merged = tmpdir / "index_merged.json"
merged.write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")

# studies/verify.py's index schema check, run on the merged document
verify = load("_studies_verify", LANE / "studies" / "verify.py")
doc = verify.load_index(merged)
print("studies/verify.py accepted the merged index:", len(doc["studies"]), "studies")

report = portfolio.validate(merged)
cov = report["engine_coverage"].get("slab_mode_eigengate", [])
print("portfolio.validate PASSED")
print("registered engines:", report["registered_engine_count"],
      "covered:", report["covered_engine_count"])
print("slab_mode_eigengate coverage rows:", len(cov))
for row in cov[:3]:
    print("  ", row["study_id"], row["role"], row["verification_kind"], row["record_path"])
print("selected_designs carries this study:", study.POSITIVE_STUDY in report["selected_designs"])
print("merged index written to a temp dir, not to the lane:", merged)
