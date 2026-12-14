#!/usr/bin/env python3
"""ONE-OFF provenance record: fetch a frozen OPTIMADE snapshot. NOT a run-time component.

WHAT THIS IS
------------
This script hits four public OPTIMADE endpoints over the network exactly once and freezes
the responses verbatim under `library/optimade/raw/`. Everything downstream -- the
converter, the artifact bundle, the manifest, and any lane run -- reads only those frozen
files. The shipped data is the frozen JSON; this script is the record of where it came
from.

WHY IT IS GUARDED
-----------------
A library that phones a database at run time is not a library, it is a dependency on
somebody else's uptime and on somebody else's mutable record. A provider that has since
re-relaxed a structure would silently change a barrier that a study already published,
and nothing in the run record would say so. So this file refuses to do anything unless it
is invoked with an explicit flag that names the intent:

    python3 library/tools/fetch_optimade_snapshot.py --refresh-snapshot-hits-the-network

Imported, or run bare, it does nothing. There is no other entry point that opens a socket.

WHAT IT FETCHES
---------------
Sixty-odd OPTIMADE filters across five buckets (Li/Na conductors, SEI binaries, sensing
oxides, halide perovskites, and fill), against whichever of four providers answers that
filter. One page per filter, first page in the provider's own default order -- which is
deterministic and reproducible, and is recorded together with `meta.data_returned` so the
truncation is visible rather than implied.

PROVIDER QUIRKS, MEASURED 2026-08-13
------------------------------------
  mp          full filter grammar, page_limit=100, ~0.5 s/query
  alexandria  full grammar EXCEPT `nperiodic_dimensions` (HTTP 400), page_limit=100
  oqmd        full grammar, page_limit=100, but 3-18 s/query
  cod         no `nsites` filter (HTTP 501) and page_limit>50 is HTTP 403; the nsites cut
              is therefore applied by the converter instead, and COD is the only provider
              here carrying experimental structures with partial occupancy, which the
              converter drops on `structure_features`

`nperiodic_dimensions` appears in no filter because Alexandria rejects it; every provider
here serves 3-D bulk crystals and the converter asserts three lattice vectors anyway.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPTIMADE_DIR = HERE.parent / "optimade"
RAW_DIR = OPTIMADE_DIR / "raw"
FETCH_LOG = OPTIMADE_DIR / "fetch_log.json"

USER_AGENT = os.environ.get("PHYSROUTE_USER_AGENT", "omniphysverifier-library-build/1.0")
TIMEOUT_S = 90.0
RETRIES = 3

PROVIDERS = {
    "mp": {
        "base_url": "https://optimade.materialsproject.org/v1/structures",
        "name": "Materials Project (OPTIMADE)",
        "page_limit": 100,
        "supports_nsites_filter": True,
        "pause_s": 0.2,
    },
    "alexandria": {
        "base_url": "https://alexandria.icams.rub.de/pbe/v1/structures",
        "name": "Alexandria PBE (OPTIMADE)",
        "page_limit": 100,
        "supports_nsites_filter": True,
        "pause_s": 0.3,
    },
    "oqmd": {
        "base_url": "https://oqmd.org/optimade/v1/structures",
        "name": "OQMD (OPTIMADE)",
        "page_limit": 100,
        "supports_nsites_filter": True,
        "pause_s": 0.5,
    },
    "cod": {
        "base_url": "https://www.crystallography.net/cod/optimade/v1/structures",
        "name": "Crystallography Open Database (OPTIMADE)",
        # COD enforces a hard ceiling of 10 and answers anything larger with
        # `403 {"detail": "maximum value of 'page_limit' exceeded: 50 > 10"}`. The first
        # pass of this snapshot ran at 50 and lost every COD query to that 403; the
        # ceiling is written down here so the next reader does not rediscover it.
        "page_limit": 10,
        "supports_nsites_filter": False,
        "pause_s": 0.5,
    },
}

RESPONSE_FIELDS = ",".join([
    "lattice_vectors",
    "cartesian_site_positions",
    "species_at_sites",
    "species",
    "chemical_formula_reduced",
    "chemical_formula_descriptive",
    "nsites",
    "nelements",
    "elements",
    "structure_features",
])

# Bucket keys are the ones the manifest counts by. `e_fill` is not a chemistry, it is the
# top-up pass that brings the snapshot to ~400 with more of (a)-(d); its entries are
# labelled by the query that found them so the fill is auditable rather than anonymous.
BUCKETS = {
    "a_li_na_conductors": "Li / Na solid electrolytes and ionic conductors",
    "b_sei_binaries": "binary oxides / fluorides / sulfides of SEI-forming elements",
    "c_sensing_oxides": "oxide semiconductors used as chemiresistive sensing layers",
    "d_halide_perovskites": "inorganic ABX3-type halides, X = Cl/Br/I",
    "e_fill": "top-up drawn from the same four chemistries",
}

# (bucket, label, filter, [provider keys]).  `{NS}` is replaced by an `AND nsites<=N`
# clause, or by nothing on a provider that cannot filter on nsites (COD).
Q = []


def _q(bucket, label, flt, providers):
    Q.append((bucket, label, flt, providers))


_ALL = ["mp", "alexandria", "oqmd", "cod"]
_FAST = ["mp", "alexandria"]
_FAST_OQMD = ["mp", "alexandria", "oqmd"]

# --------------------------------------------------------- a. Li / Na conductors
_q("a_li_na_conductors", "li_p_s", 'elements HAS ALL "Li","P","S"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "li_p_s_cl_argyrodite",
   'elements HAS ALL "Li","P","S","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "li_ge_p_s", 'elements HAS ALL "Li","Ge","P","S"{NS}', _FAST)
_q("a_li_na_conductors", "li_si_p_s", 'elements HAS ALL "Li","Si","P","S"{NS}', _FAST)
_q("a_li_na_conductors", "li_p_o", 'elements HAS ALL "Li","P","O"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "li_la_zr_o_garnet",
   'elements HAS ALL "Li","La","Zr","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_ti_p_o_latp", 'elements HAS ALL "Li","Ti","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_al_ti_p_o", 'elements HAS ALL "Li","Al","Ti","P","O"{NS}',
   _FAST)
_q("a_li_na_conductors", "li_si_o", 'elements HAS ALL "Li","Si","O"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "li_al_o", 'elements HAS ALL "Li","Al","O"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "li_o_cl_antiperovskite",
   'elements HAS ALL "Li","O","Cl"{NS}', _ALL)
_q("a_li_na_conductors", "li_o_br_antiperovskite",
   'elements HAS ALL "Li","O","Br"{NS}', _FAST)
_q("a_li_na_conductors", "li_y_cl_halide", 'elements HAS ALL "Li","Y","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "li_in_cl_halide", 'elements HAS ALL "Li","In","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "li_zr_cl_halide", 'elements HAS ALL "Li","Zr","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "li_sc_cl_halide", 'elements HAS ALL "Li","Sc","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "li_n_binary",
   'elements HAS ALL "Li","N" AND nelements=2{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "li_b_o", 'elements HAS ALL "Li","B","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_ta_o", 'elements HAS ALL "Li","Ta","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_nb_o", 'elements HAS ALL "Li","Nb","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_fe_p_o", 'elements HAS ALL "Li","Fe","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_ga_s", 'elements HAS ALL "Li","Ga","S"{NS}', _FAST)
_q("a_li_na_conductors", "li_s_binary",
   'elements HAS ALL "Li","S" AND nelements=2{NS}', _ALL)
_q("a_li_na_conductors", "na_p_s", 'elements HAS ALL "Na","P","S"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "na_zr_p_o_nasicon",
   'elements HAS ALL "Na","Zr","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "na_si_p_o", 'elements HAS ALL "Na","Si","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "na_al_o", 'elements HAS ALL "Na","Al","O"{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "na_o_cl_antiperovskite",
   'elements HAS ALL "Na","O","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "na_y_cl_halide", 'elements HAS ALL "Na","Y","Cl"{NS}', _FAST)
_q("a_li_na_conductors", "na_p_o", 'elements HAS ALL "Na","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "na_s_binary",
   'elements HAS ALL "Na","S" AND nelements=2{NS}', _FAST_OQMD)
_q("a_li_na_conductors", "na_fe_p_o", 'elements HAS ALL "Na","Fe","P","O"{NS}', _FAST)
_q("a_li_na_conductors", "li_b_h", 'elements HAS ALL "Li","B","H"{NS}', _FAST)

# --------------------------------------------------------- b. SEI-forming binaries
_SEI_1 = '"Li","Na","Mg","Al","Si"'
_SEI_2 = '"P","S","C","K","Ca"'
_SEI_3 = '"Zn","Ti","Mn","Fe","Ni","Cu"'
for _anion in ("O", "F", "S"):
    for _n, _grp in (("1", _SEI_1), ("2", _SEI_2), ("3", _SEI_3)):
        if _anion == "S" and _grp is _SEI_2:
            _grp = '"P","C","K","Ca"'          # S HAS S is vacuous
        _q("b_sei_binaries", f"binary_{_anion.lower()}_grp{_n}",
           f'nelements=2 AND elements HAS "{_anion}" AND elements HAS ANY {_grp}{{NS}}',
           _ALL if _anion != "S" else _FAST_OQMD)

# --------------------------------------------------------- c. sensing oxides
for _m in ("Sn", "Zn", "In", "W", "Ti", "Fe", "Ni", "Cu", "Co", "Mo", "V", "Ga", "Ce"):
    _q("c_sensing_oxides", f"oxide_{_m.lower()}",
       f'nelements=2 AND elements HAS ALL "{_m}","O"{{NS}}',
       _ALL if _m in ("Sn", "Zn", "In", "Ti", "W") else _FAST_OQMD)

# --------------------------------------------------------- d. halide perovskites
_A_SITE = '"Cs","Rb","K","Na","Li"'
_B_SITE = '"Pb","Sn","Ge","Bi","Sb","Ag","In","Cu"'
for _x in ("Cl", "Br", "I"):
    _q("d_halide_perovskites", f"abx3_{_x.lower()}",
       f'nelements=3 AND elements HAS "{_x}" AND elements HAS ANY {_A_SITE} '
       f'AND elements HAS ANY {_B_SITE}{{NS}}', _ALL)
    _q("d_halide_perovskites", f"abx3_{_x.lower()}_cs_only",
       f'nelements=3 AND elements HAS ALL "Cs","{_x}" AND elements HAS ANY {_B_SITE}{{NS}}',
       _FAST_OQMD)

# --------------------------------------------------------- e. fill
_q("e_fill", "li_ternary_oxide_wide",
   'elements HAS "Li" AND elements HAS "O" AND nelements=3{NS}', _FAST)
_q("e_fill", "na_ternary_oxide_wide",
   'elements HAS "Na" AND elements HAS "O" AND nelements=3{NS}', _FAST)
_q("e_fill", "li_ternary_fluoride_wide",
   'elements HAS "Li" AND elements HAS "F" AND nelements=3{NS}', _FAST_OQMD)
_q("e_fill", "na_ternary_fluoride_wide",
   'elements HAS "Na" AND elements HAS "F" AND nelements=3{NS}', _FAST)
_q("e_fill", "li_ternary_sulfide_wide",
   'elements HAS "Li" AND elements HAS "S" AND nelements=3{NS}', _FAST)
_q("e_fill", "na_ternary_sulfide_wide",
   'elements HAS "Na" AND elements HAS "S" AND nelements=3{NS}', _FAST)
_q("e_fill", "li_binary_halide",
   'nelements=2 AND elements HAS "Li" AND elements HAS ANY "F","Cl","Br","I"{NS}', _ALL)
_q("e_fill", "na_binary_halide",
   'nelements=2 AND elements HAS "Na" AND elements HAS ANY "F","Cl","Br","I"{NS}', _ALL)
_q("e_fill", "sensing_oxide_ternary",
   'nelements=3 AND elements HAS "O" AND elements HAS ANY "Sn","Zn","In","W","Ce" '
   'AND elements HAS ANY "Ti","Fe","Ni","Cu","Co","Mo","V","Ga"{NS}', _FAST)
_q("e_fill", "alkali_halide_ternary",
   'nelements=3 AND elements HAS ANY "Cs","Rb","K" '
   'AND elements HAS ANY "Cl","Br","I"{NS}', _FAST)

# Small cells only: the artifact validator's nearest-contact check is O(N^2) over 27
# images, and the migration engine builds a 2x2x2 or 3x3x3 supercell on top of whatever
# arrives. 60 sites is the working ceiling; the converter enforces a hard 200 on top.
NSITES_CEILING = 60


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _get(url: str) -> tuple[int, bytes]:
    last = None
    for attempt in range(RETRIES):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                return int(response.status), response.read()
        except urllib.error.HTTPError as exc:                      # noqa: PERF203
            return int(exc.code), exc.read()
        except Exception as exc:                                   # noqa: BLE001
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url}: {type(last).__name__}: {last}")


def main(only_provider: str | None = None) -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    retrieved = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()
    retrieved = retrieved.replace("+00:00", "Z")
    log = {
        "note": ("Frozen OPTIMADE snapshot. Produced once by "
                 "library/tools/fetch_optimade_snapshot.py; nothing on the lane's run-time "
                 "path opens a socket. Re-running the fetch is a deliberate act that "
                 "produces a NEW snapshot with a new retrieval date and new hashes."),
        "retrieved_utc": retrieved,
        "user_agent": USER_AGENT,
        "response_fields": RESPONSE_FIELDS,
        "nsites_ceiling_in_filter": NSITES_CEILING,
        "buckets": BUCKETS,
        "providers": {k: {kk: vv for kk, vv in v.items() if kk != "pause_s"}
                      for k, v in PROVIDERS.items()},
        "queries": [],
    }
    # A provider-scoped pass exists because one provider can lose a whole pass to a quirk
    # nobody knew about -- COD answered every query of the first pass with a 403 for
    # page_limit=50 against its undocumented ceiling of 10. Re-running everything to repair
    # one provider would re-date the entire snapshot; this repairs it in place and keeps
    # each query's own `retrieved_utc`.
    if only_provider:
        if not FETCH_LOG.exists():
            raise SystemExit("--only-provider repairs an existing snapshot; none is here")
        previous = json.loads(FETCH_LOG.read_text(encoding="utf-8"))
        log["retrieved_utc"] = previous["retrieved_utc"]
        log["queries"] = [q for q in previous["queries"] if q["provider"] != only_provider]
        log["retrieved_utc_passes"] = sorted(set(
            previous.get("retrieved_utc_passes", [previous["retrieved_utc"]])
            + [retrieved]))
        log["provider_repair_passes"] = sorted(set(
            previous.get("provider_repair_passes", [])
            + [f"{only_provider}@{retrieved}"]))

    total_rows = 0
    for index, (bucket, label, template, providers) in enumerate(Q):
        for provider_key in providers:
            if only_provider and provider_key != only_provider:
                continue
            provider = PROVIDERS[provider_key]
            clause = (f" AND nsites<={NSITES_CEILING}"
                      if provider["supports_nsites_filter"] else "")
            flt = template.replace("{NS}", clause)
            params = urllib.parse.urlencode({
                "filter": flt,
                "page_limit": str(provider["page_limit"]),
                "response_fields": RESPONSE_FIELDS,
            })
            url = f"{provider['base_url']}?{params}"
            stem = f"{provider_key}__{bucket[0]}__{index:03d}_{label}"
            started = time.monotonic()
            try:
                status, raw = _get(url)
            except Exception as exc:                               # noqa: BLE001
                log["queries"].append({
                    "bucket": bucket, "label": label, "provider": provider_key,
                    "provider_base_url": provider["base_url"], "optimade_filter": flt,
                    "url": url, "ok": False, "error": f"{type(exc).__name__}: {exc}",
                })
                print(f"  !! {stem}: {type(exc).__name__}: {exc}", file=sys.stderr)
                continue
            elapsed = time.monotonic() - started
            record = {
                "bucket": bucket, "label": label, "provider": provider_key,
                "provider_name": provider["name"],
                "provider_base_url": provider["base_url"],
                "optimade_filter": flt, "url": url, "page_limit": provider["page_limit"],
                "http_status": status, "elapsed_s": round(elapsed, 3),
                "retrieved_utc": retrieved,
            }
            if status != 200:
                record["ok"] = False
                record["error"] = raw[:400].decode("utf-8", "replace")
                log["queries"].append(record)
                print(f"  !! {stem}: HTTP {status}", file=sys.stderr)
                continue
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception as exc:                               # noqa: BLE001
                record["ok"] = False
                record["error"] = f"unparseable JSON: {exc}"
                log["queries"].append(record)
                continue
            # Frozen verbatim: re-serialised with sorted keys so the file is byte-stable
            # across runs of json.dumps, but with no field of ours added to the body. The
            # query metadata lives in this log, not inside the provider's document.
            path = RAW_DIR / f"{stem}.json"
            payload = (json.dumps(body, sort_keys=True, indent=1,
                                  ensure_ascii=True) + "\n").encode("utf-8")
            path.write_bytes(payload)
            rows = len(body.get("data", []) or [])
            total_rows += rows
            record.update({
                "ok": True,
                "raw_file": f"raw/{path.name}",
                "raw_sha256": _sha256(payload),
                "raw_bytes": len(payload),
                "rows_returned": rows,
                "data_returned_reported_by_provider": (body.get("meta", {}) or {})
                .get("data_returned"),
            })
            log["queries"].append(record)
            print(f"  {stem}: {rows} rows "
                  f"(provider reports {record['data_returned_reported_by_provider']}) "
                  f"{elapsed:.1f}s")
            time.sleep(provider["pause_s"])

    if only_provider:
        # Stale files from a pass that 403'd carry no data; leave nothing behind that the
        # converter could read as a real response.
        kept = {q["raw_file"].split("/")[-1] for q in log["queries"] if q.get("ok")}
        for path in RAW_DIR.glob(f"{only_provider}__*.json"):
            if path.name not in kept:
                path.unlink()
        log["queries"].sort(key=lambda q: (q["bucket"], q["label"], q["provider"]))
        total_rows = sum(q.get("rows_returned", 0) for q in log["queries"] if q.get("ok"))
    log["total_rows_frozen"] = total_rows
    log["raw_files"] = sorted(p.name for p in RAW_DIR.glob("*.json"))
    FETCH_LOG.write_text(json.dumps(log, indent=1, sort_keys=True) + "\n",
                         encoding="utf-8")
    print(f"\nfrozen {len(log['raw_files'])} raw files, {total_rows} rows -> {RAW_DIR}")
    print(f"fetch log -> {FETCH_LOG}")
    return 0


if __name__ == "__main__":
    if "--refresh-snapshot-hits-the-network" not in sys.argv:
        sys.stderr.write(
            "refusing to run: this is a ONE-OFF snapshot fetcher, not a run-time "
            "component.\nThe shipped data is the frozen JSON under library/optimade/raw/; "
            "the converter\n(library/tools/build_optimade_artifacts.py) reads only that "
            "and never opens a socket.\n\nTo deliberately produce a NEW snapshot (new "
            "retrieval date, new hashes, and every\ndownstream manifest invalidated):\n\n"
            "    python3 library/tools/fetch_optimade_snapshot.py "
            "--refresh-snapshot-hits-the-network\n")
        raise SystemExit(2)
    _only = None
    if "--only-provider" in sys.argv:
        _only = sys.argv[sys.argv.index("--only-provider") + 1]
        if _only not in PROVIDERS:
            raise SystemExit(f"--only-provider must be one of {sorted(PROVIDERS)}")
    raise SystemExit(main(_only))
