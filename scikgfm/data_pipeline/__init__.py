"""Phase 0 data pipeline.

Download heterogeneous scientific knowledge graphs and parse each into a single
unified triple schema (see schema.py). One parser module per KG lives in
data_pipeline/parsers/<name>.py and exposes:

    download(raw_dir, meta)        # fetch raw files into raw_dir (idempotent)
    parse(raw_dir, meta) -> DataFrame   # return unified triples

Run:  python -m data_pipeline.run <kg> [--no-download] [--limit N]
      python -m data_pipeline.run --selftest
      python -m data_pipeline.run --list
"""
