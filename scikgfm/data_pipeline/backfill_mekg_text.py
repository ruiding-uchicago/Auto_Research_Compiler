"""Phase 1.5 text backfill for MEKG (Materials Experiment KG).

Fills head_text / tail_text ADDITIVELY from the raw mps_eighth.sql source.
No text is invented; entities without a usable name keep empty text.

Entity-ID namespaces and name sources
--------------------------------------
  sample:{uuid}     -> public_release.sample  .label  (e.g. "1134-1193")
  process:{uuid}    -> no human-readable name in the SQL; stays empty
  collection:{uuid} -> public_release.collection .label (e.g. "421")
  machine:{name}    -> the suffix IS the name (e.g. "hte-eche-04")
  ptype:{type}      -> the suffix IS the name (e.g. "eche")
  technique:{tech}  -> the suffix IS the name (e.g. "CA1")
  stype:{stype}     -> the suffix IS the name (e.g. "JCAP_sample")

Run:
    python -m data_pipeline.backfill_mekg_text
  or
    python data_pipeline/backfill_mekg_text.py
"""
from __future__ import annotations

import os
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
import re
import sys

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_PHASE0 = os.path.abspath(os.path.join(_HERE, ".."))
TRIPLES_PATH = os.path.join(DATA_ROOT, "processed", "mekg", "triples.parquet")
SQL_PATH = os.path.join(DATA_ROOT, "raw", "mekg", "mps_eighth.sql")
OUT_DIR = os.path.join(DATA_ROOT, "processed", "mekg")

NULL = "\\N"


# ---------------------------------------------------------------------------
# Step 1: parse SQL for id -> label maps
# ---------------------------------------------------------------------------
def _parse_sql_labels(sql_path: str) -> tuple[dict, dict]:
    """Return (sample_labels, collection_labels) dicts: {uuid -> label}."""
    WANT = {"public_release.sample", "public_release.collection"}
    sample_labels: dict[str, str] = {}
    collection_labels: dict[str, str] = {}

    cur = None
    idx: dict[str, int] = {}

    with open(sql_path, errors="replace") as f:
        for line in f:
            if cur is None:
                m = re.match(r"COPY (\S+) \(([^)]*)\) FROM stdin;", line)
                if m and m.group(1) in WANT:
                    cur = m.group(1)
                    cols = [c.strip().strip('"') for c in m.group(2).split(",")]
                    idx = {c: i for i, c in enumerate(cols)}
                continue
            if line.startswith("\\."):
                cur = None
                continue
            row = line.rstrip("\n").split("\t")
            try:
                if cur == "public_release.sample":
                    sid = row[idx["id"]]
                    label = row[idx["label"]]
                    if sid and label and label != NULL:
                        sample_labels[sid] = label
                elif cur == "public_release.collection":
                    cid = row[idx["id"]]
                    label = row[idx["label"]]
                    if cid and label and label != NULL:
                        collection_labels[cid] = label
            except (IndexError, KeyError):
                continue

    return sample_labels, collection_labels


# ---------------------------------------------------------------------------
# Step 2: build entity_id -> text map
# ---------------------------------------------------------------------------
def build_id_to_text(sample_labels: dict, collection_labels: dict) -> dict[str, str]:
    """Build a complete entity_id -> human-readable text mapping.

    Self-describing prefixes (machine / ptype / technique / stype) use the
    portion of the ID after the colon directly as their text.
    sample / collection UUIDs look up the label from the SQL parse.
    process UUIDs have no usable name in this SQL subset -> not mapped.
    """
    id2text: dict[str, str] = {}

    # UUID-based: samples
    for uuid, label in sample_labels.items():
        id2text[f"sample:{uuid}"] = label

    # UUID-based: collections
    for uuid, label in collection_labels.items():
        id2text[f"collection:{uuid}"] = label

    # Self-describing prefixes are resolved at fill time using string splits,
    # but we can also pre-populate any known values encountered in the SQL.
    # (The actual fill loop below handles these inline for robustness.)

    return id2text


# ---------------------------------------------------------------------------
# Step 3: fill text columns
# ---------------------------------------------------------------------------
_SELF_DESCRIBING_PREFIXES = {"machine", "ptype", "technique", "stype"}


def _resolve_text(entity_id: str, id2text: dict[str, str]) -> str:
    """Return human-readable text for an entity_id, or '' if unknown."""
    if not entity_id:
        return ""
    # Fast path: pre-built lookup
    if entity_id in id2text:
        return id2text[entity_id]
    # Self-describing prefixes: use suffix as name
    colon = entity_id.find(":")
    if colon != -1:
        prefix = entity_id[:colon]
        if prefix in _SELF_DESCRIBING_PREFIXES:
            suffix = entity_id[colon + 1:]
            if suffix:
                return suffix
    return ""


def fill_text(df: pd.DataFrame, id2text: dict[str, str]) -> pd.DataFrame:
    """Fill head_text / tail_text only where currently empty.  Additive."""
    df = df.copy()

    # Vectorised fill for head_text
    mask_h = df["head_text"].isna() | (df["head_text"] == "")
    if mask_h.any():
        df.loc[mask_h, "head_text"] = (
            df.loc[mask_h, "head_id"].map(lambda eid: _resolve_text(eid, id2text))
        )

    # Vectorised fill for tail_text
    mask_t = df["tail_text"].isna() | (df["tail_text"] == "")
    if mask_t.any():
        df.loc[mask_t, "tail_text"] = (
            df.loc[mask_t, "tail_id"].map(lambda eid: _resolve_text(eid, id2text))
        )

    return df


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    # --- load -----------------------------------------------------------------
    print(f"Loading triples from {TRIPLES_PATH} ...")
    df = pd.read_parquet(TRIPLES_PATH)
    original_count = len(df)
    print(f"  {original_count:,} rows, columns: {list(df.columns)}")

    # --- parse SQL ------------------------------------------------------------
    print(f"\nParsing SQL labels from {SQL_PATH} ...")
    sample_labels, collection_labels = _parse_sql_labels(SQL_PATH)
    print(f"  sample labels loaded:     {len(sample_labels):,}")
    print(f"  collection labels loaded: {len(collection_labels):,}")

    # --- build map ------------------------------------------------------------
    id2text = build_id_to_text(sample_labels, collection_labels)
    print(f"  UUID-keyed entries in id2text: {len(id2text):,}")

    # --- fill -----------------------------------------------------------------
    print("\nFilling head_text / tail_text (additive) ...")
    df_filled = fill_text(df, id2text)

    # --- ASSERT: additive, no triple gained or lost ---------------------------
    filled_count = len(df_filled)
    assert filled_count == original_count, (
        f"Triple count changed: {original_count} -> {filled_count}. "
        "This must never happen in an additive backfill."
    )
    print(f"  Triple count unchanged: {filled_count:,} [ASSERT PASSED]")

    # --- coverage report ------------------------------------------------------
    head_filled = (df_filled["head_text"].notna() & (df_filled["head_text"] != "")).sum()
    tail_filled = (df_filled["tail_text"].notna() & (df_filled["tail_text"] != "")).sum()
    both_filled = (
        (df_filled["head_text"].notna() & (df_filled["head_text"] != "")) &
        (df_filled["tail_text"].notna() & (df_filled["tail_text"] != ""))
    ).sum()

    head_pct = 100.0 * head_filled / filled_count
    tail_pct = 100.0 * tail_filled / filled_count
    both_pct = 100.0 * both_filled / filled_count

    print(f"\n  head_text filled: {head_filled:,} / {filled_count:,}  ({head_pct:.1f}%)")
    print(f"  tail_text filled: {tail_filled:,} / {filled_count:,}  ({tail_pct:.1f}%)")
    print(f"  both non-empty:   {both_filled:,} / {filled_count:,}  ({both_pct:.1f}%)")

    # --- examples -------------------------------------------------------------
    print("\n--- Example filled triples ---")
    ex = df_filled[(df_filled["head_text"] != "") & (df_filled["tail_text"] != "")].head(3)
    for _, row in ex.iterrows():
        print(f"  [{row['head_text']}] --{row['relation_text']}--> [{row['tail_text']}]")
        print(f"    ids: {row['head_id']} -> {row['tail_id']}")

    # --- write ----------------------------------------------------------------
    print(f"\nWriting processed files to {OUT_DIR} ...")
    # Import here so works when invoked as a script
    sys.path.insert(0, _PHASE0)
    from data_pipeline.schema import write_processed  # noqa: E402
    stats = write_processed(df_filled, OUT_DIR)
    assert stats["n_triples"] == original_count, (
        f"write_processed deduplication changed count: "
        f"{original_count} -> {stats['n_triples']}. "
        "Investigate duplicate (head, relation, tail) keys."
    )
    print(f"  write_processed stats: {stats}")
    print("\nDONE.")

    # Summary line for the final report
    print(
        f"\n[SUMMARY] text_coverage={both_pct:.1f}%  "
        f"head={head_pct:.1f}%  tail={tail_pct:.1f}%"
    )


if __name__ == "__main__":
    main()
