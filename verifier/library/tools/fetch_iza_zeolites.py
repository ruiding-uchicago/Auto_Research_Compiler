#!/usr/bin/env python3
"""Fetch the IZA-SC idealised all-silica CIF for every approved framework type code.

FETCH ONCE, FREEZE, SHIP. This script is the provenance record for
`library/zeolites/source_cif/`, not a run-time dependency: nothing in the lane calls it,
and `library/zeolites/manifest.json` carries the SHA-256 of every file it wrote so the
frozen copy can be checked against the source without going back to the network.

Source
------
`https://america.iza-structure.org/IZA-SC/ftc_table.php` lists every approved framework
type code with a numeric ID; `download_cif.php?ID=<n>` returns that framework's CIF. The
IZA header on each file says what it is: "The atom coordinates and the cell parameters
were optimized with DLS76 assuming a pure SiO2 composition." That is the whole point of
this family for `raspa3_gcmc` -- an uncharged all-silica framework is the one case where
ChargeMethod=None is not an approximation.

    python3 library/tools/fetch_iza_zeolites.py --out library/zeolites/source_cif
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import urllib.request
from pathlib import Path

TABLE = "https://america.iza-structure.org/IZA-SC/ftc_table.php"
CIF = "https://america.iza-structure.org/IZA-SC/download_cif.php?ID={id}"
AGENT = os.environ.get("PHYSROUTE_USER_AGENT", "omniphysverifier-library-build/1.0")


def get(url: str, timeout: float = 60.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def framework_codes() -> list[tuple[int, str]]:
    html = get(TABLE).decode("utf-8", errors="replace")
    pairs = re.findall(r'framework\.php\?ID=(\d+)[^>]*>(.*?)</a>', html, re.S)
    seen: dict[str, int] = {}
    for raw_id, raw_text in pairs:
        code = re.sub(r"<[^>]+>", "", raw_text).strip()
        # Approved framework type codes are three upper-case letters, optionally prefixed
        # with '-' (an interrupted framework) or '*' (a disordered-family parent).
        if re.fullmatch(r"[-*]?[A-Z]{3}", code) and code not in seen:
            seen[code] = int(raw_id)
    return sorted(seen.items(), key=lambda item: item[0])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--delay", type=float, default=0.35,
                        help="seconds between requests; be polite to a free service")
    arguments = parser.parse_args()

    out = Path(arguments.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    codes = framework_codes()
    print(f"{len(codes)} approved framework type codes")
    record = {}
    for index, (code, iza_id) in enumerate(codes, start=1):
        # '*' and '-' are legal in the code but '*' is not something to put in a filename.
        stem = code.replace("*", "STAR-")
        path = out / f"{stem}.cif"
        if path.is_file() and path.stat().st_size > 200:
            payload = path.read_bytes()
        else:
            payload = get(CIF.format(id=iza_id))
            path.write_bytes(payload)
            time.sleep(arguments.delay)
        record[code] = {
            "iza_id": iza_id,
            "file": path.name,
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        if index % 25 == 0:
            print(f"  {index}/{len(codes)}")
    (out / "_download_record.json").write_text(
        json.dumps({"source_table": TABLE, "source_cif_url": CIF,
                    "frameworks": record}, indent=1, sort_keys=True) + "\n",
        encoding="utf-8")
    print(f"wrote {len(record)} CIFs to {out}")


if __name__ == "__main__":
    main()
