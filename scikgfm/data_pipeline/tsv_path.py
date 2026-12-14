"""tsv_path.py — resolve a processed-KG table whether or not it has been gzipped.

WHY. `data/processed/*/entities.tsv` totals several GB across the panel and compresses ~6.4x, and it
is read from several places in the pipeline. Rather than teach each of them about `.gz`, they all
call `ents()` / `tbl()` here, which returns whichever form exists. `pandas.read_csv` decompresses a
`.gz` path transparently, so the call sites need no other change.

Entity text is display metadata: the model consumes integer ids only, and `triples.parquet` carries
those. Compressing it therefore costs nothing computational — only a few seconds per read.
"""
import os


def tbl(kg_dir: str, name: str) -> str:
    """Path to `<kg_dir>/<name>`, preferring the plain file and falling back to `.gz`.

    Returns the plain path when neither exists, so the caller's own FileNotFoundError still names
    the file a human went looking for.
    """
    plain = os.path.join(kg_dir, name)
    if os.path.exists(plain):
        return plain
    gz = plain + ".gz"
    return gz if os.path.exists(gz) else plain


def ents(kg_dir: str) -> str:
    return tbl(kg_dir, "entities.tsv")


def rels(kg_dir: str) -> str:
    return tbl(kg_dir, "relations.tsv")
