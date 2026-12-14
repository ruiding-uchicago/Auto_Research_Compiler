#!/usr/bin/env python3
"""Build and hash the predeclared full-GC5A-6C screening inventory."""

from __future__ import annotations

from pathlib import Path

from io_utils import content_hash, envelope, write_json
from pfas_model import build_inventory


ROOT = Path(__file__).resolve().parent


def main() -> int:
    inventory, cases = build_inventory()
    records = []
    for case_id, geometry in sorted(cases.items()):
        geometry_hash = content_hash(geometry)
        record = envelope(
            "pfas_realistic.geometry_record.v1",
            {"case_id": case_id, "geometry": geometry},
        )
        path = ROOT / "outputs" / "inputs" / f"{case_id}.json"
        write_json(path, record)
        records.append(
            {
                "case_id": case_id,
                "geometry_sha256": geometry_hash,
                "record_sha256": record["payload_sha256"],
                "path": str(path.relative_to(ROOT)),
            }
        )
    inventory["geometry_records"] = records
    report = envelope("pfas_realistic.inventory_record.v1", inventory)
    write_json(ROOT / "outputs" / "INPUT_INVENTORY.json", report)
    print(report["payload_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

