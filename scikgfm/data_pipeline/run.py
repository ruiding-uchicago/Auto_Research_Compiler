"""Phase 0 runner: download + parse a KG into the unified schema, then write stats.

  python -m data_pipeline.run <kg> [--no-download] [--no-parse] [--limit N]
  python -m data_pipeline.run --selftest
  python -m data_pipeline.run --list
"""
from __future__ import annotations

import argparse
import importlib
import os

from . import schema
from . import stats as stats_mod
from .registry import REGISTRY, RAW, PROCESSED, SANITY, PUBLIC_SOURCES


def run_kg(name: str, do_download: bool = True, do_parse: bool = True, limit: int | None = None):
    if name not in REGISTRY:
        raise SystemExit(f"unknown KG '{name}'. known: {', '.join(sorted(REGISTRY))}")
    meta = REGISTRY[name]
    raw_dir = os.path.join(RAW, name)
    os.makedirs(raw_dir, exist_ok=True)
    parser = importlib.import_module(f"data_pipeline.parsers.{name}")

    if do_download and hasattr(parser, "download"):
        parser.download(raw_dir, meta)
    if not do_parse:
        return None

    df = parser.parse(raw_dir, meta)
    if limit:
        df = df.head(limit)
    # dedup once up-front so stats (per-relation counts) match the written triples
    df = df.drop_duplicates(subset=["head_id", "relation_id", "tail_id"]).reset_index(drop=True)
    out = os.path.join(PROCESSED, name)
    counts = schema.write_processed(df, out)
    st = stats_mod.compute_stats(df, name, meta)
    st.update(counts)
    stats_mod.write_stats(st, os.path.join(SANITY, f"{name}.json"))
    return st


def selftest():
    from .schema import Triple, triples_to_frame, write_processed
    trs = [
        Triple("m:Si", "has_property", "p:bandgap", "Silicon", "has property",
               "Band gap", "Material", "Property", "selftest", "unit-test"),
        Triple("m:Si", "has_property", "p:bandgap", "Silicon", "has property",
               "Band gap", "Material", "Property", "selftest", "unit-test"),  # exact dup
        Triple("m:GaAs", "synthesized_by", "s:MBE", "Gallium arsenide",
               "synthesized by", "MBE", "Material", "Method", "selftest", "unit-test"),
    ]
    df = triples_to_frame(trs)
    out = os.path.join(PROCESSED, "_selftest")
    counts = write_processed(df, out)
    st = stats_mod.compute_stats(df, "_selftest")
    st.update(counts)
    stats_mod.write_stats(st, os.path.join(SANITY, "_selftest.json"))
    assert counts["n_triples"] == 2, counts          # exact dup removed
    assert counts["n_relations"] == 2, counts
    assert counts["n_entities"] == 4, counts
    print("selftest OK ->", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kg", nargs="?", help="KG name from registry")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--no-parse", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        selftest()
    elif a.list:
        print(f"{'kg':16} {'layer':7} {'role':12} license")
        for k, m in REGISTRY.items():
            print(f"{k:16} {m['layer']:7} {m['role']:12} {m['license']}")
        print(f"\n{len(PUBLIC_SOURCES)} public source KGs")
    elif a.kg:
        run_kg(a.kg, do_download=not a.no_download, do_parse=not a.no_parse, limit=a.limit)
    else:
        ap.print_help()
