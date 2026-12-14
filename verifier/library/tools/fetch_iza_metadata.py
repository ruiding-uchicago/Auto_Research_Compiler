#!/usr/bin/env python3
"""Fetch the IZA-SC framework page for every code and freeze its structural metadata.

The molecular-sieving axis is the reason to carry 255+ zeolite topologies rather than two,
and it is not derivable from the CIF without a pore-analysis code. IZA publishes it on
each framework page and this pulls it once:

  * essential rings, e.g. `[8^1 6^1 4^1]` -- the 8/10/12-ring aperture classification
  * channel dimensionality (1-, 2- or 3-dimensional)
  * maximum diameter of a sphere that can be INCLUDED (the cavity, an LCD analogue)
  * maximum diameter of a sphere that can DIFFUSE ALONG a, b and c (a PLD analogue,
    resolved per direction, which is the number a sieving screen actually filters on)
  * accessible volume %, framework density in T atoms per 1000 A^3

FETCH ONCE, FREEZE, SHIP: the output is `library/zeolites/iza_metadata.json` and nothing
in the lane calls this at run time.

    python3 library/tools/fetch_iza_metadata.py --out library/zeolites/iza_metadata.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.request
from pathlib import Path

PAGE = "https://america.iza-structure.org/IZA-SC/framework.php?ID={id}"
AGENT = os.environ.get("PHYSROUTE_USER_AGENT", "omniphysverifier-library-build/1.0")


def flatten(html: str) -> str:
    text = re.sub(r"<[^>]+>", " | ", html)
    text = text.replace("&Aring;", "A").replace("&nbsp;", " ").replace("&deg;", "deg")
    text = text.replace("&middot;", "*").replace("&gt;", ">").replace("&lt;", "<")
    text = re.sub(r"\s*\|\s*(\|\s*)+", " | ", text)
    return re.sub(r"[ \t]+", " ", text)


def number(pattern: str, text: str, group: int = 1) -> float | None:
    found = re.search(pattern, text)
    try:
        return float(found.group(group)) if found else None
    except (TypeError, ValueError):
        return None


def parse(html: str) -> dict:
    text = flatten(html)
    # The ring system MUST be read off the raw HTML, not the flattened text. IZA writes it
    # as `[8<sub>1</sub>&middot;6<sub>1</sub>&middot;4<sub>1</sub>]`, where the plain digit
    # is the RING SIZE and the subscript is its multiplicity. Strip the tags first and the
    # two run together into "81*61*41" -- an 81-ring zeolite, which does not exist.
    rings = re.search(r"Essential rings:.*?\[(.*?)\]", html, re.S)
    ring_text = rings.group(1).strip() if rings else ""
    sizes = [int(value) for value in
             re.findall(r"(?:^|&middot;|·)\s*(\d+)\s*<sub>", ring_text)]
    ring_sizes = sorted({size for size in sizes if 3 <= size <= 30}, reverse=True)
    diffuse = re.search(
        r"that can diffuse along\s*\|\s*a:\s*([\d.]+)\s*A\s*\|\s*b:\s*([\d.]+)\s*A\s*\|"
        r"\s*c:\s*([\d.]+)\s*A", text)
    dimensionality = re.search(r"Topological \(pore opening > 6-ring\):\s*([\w-]+)", text)
    return {
        "cell": {
            "a": number(r"\|\s*a\s*\|\s*=\s*([\d.]+)\s*A", text),
            "b": number(r"\|\s*b\s*\|\s*=\s*([\d.]+)\s*A", text),
            "c": number(r"\|\s*c\s*\|\s*=\s*([\d.]+)\s*A", text),
        },
        "space_group": (re.search(r"Cell parameters:\s*\|\s*[\w ]+\s*\|\s*([^|]+?)\s*\(#\s*\d+\)",
                                  text).group(1).strip()
                        if re.search(r"Cell parameters:\s*\|\s*[\w ]+\s*\|\s*([^|]+?)\s*\(#\s*\d+\)", text)
                        else None),
        "volume_A3": number(r"Volume =\s*\|\s*([\d.]+)\s*A", text),
        "framework_density_T_per_1000A3": number(r"Framework density \(FD[^)]*\):\s*\|?\s*([\d.]+)", text),
        "essential_rings_raw": ring_text,
        "ring_sizes": ring_sizes,
        "max_ring": max(ring_sizes) if ring_sizes else None,
        "channel_dimensionality": dimensionality.group(1) if dimensionality else None,
        "sphere_included_A": number(r"that can be included\s*\|?\s*([\d.]+)\s*A", text),
        "sphere_diffuse_A": ([float(diffuse.group(1)), float(diffuse.group(2)),
                              float(diffuse.group(3))] if diffuse else None),
        "accessible_volume_percent": number(r"Accessible volume:\s*\|?\s*([\d.]+)\s*%", text),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--record", default="library/zeolites/source_cif/_download_record.json")
    parser.add_argument("--out", required=True)
    parser.add_argument("--delay", type=float, default=0.3)
    arguments = parser.parse_args()

    record = json.loads(Path(arguments.record).read_text(encoding="utf-8"))["frameworks"]
    result = {}
    for index, (code, meta) in enumerate(sorted(record.items()), start=1):
        request = urllib.request.Request(PAGE.format(id=meta["iza_id"]),
                                         headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            html = response.read().decode("utf-8", errors="replace")
        result[code] = dict(parse(html), iza_id=meta["iza_id"])
        time.sleep(arguments.delay)
        if index % 25 == 0:
            print(f"  {index}/{len(record)}")
    Path(arguments.out).write_text(
        json.dumps({"source": PAGE, "frameworks": result}, indent=1, sort_keys=True) + "\n",
        encoding="utf-8")
    parsed = sum(1 for v in result.values() if v["max_ring"])
    print(f"{len(result)} framework pages, {parsed} with a parsed ring system -> {arguments.out}")


if __name__ == "__main__":
    main()
