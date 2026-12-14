#!/usr/bin/env python3
"""Re-derive this study's selection from its own records. No network, no GPU.

Registered as this study's `verification` command, so it has to resolve and it has to
exercise the claims rather than restate them. Every check below can fail, and several
were made to fail on purpose while this file was written -- see RUN_REPORT.md.

  1  every record in results/ passes contract.verify and carries this engine's identity
  2  the decision's own decision_sha256 recomputes
  3  every engine_evidence item resolves, hashes, and its application_input_bindings
     equal the record's request.supplied EXACTLY (not a subset)
  4  the selected design point really is at or below the declared 1e-6 target, and so is
     the same point at the +30 % tunnelling mass -- read out of the records, not the prose
  5  each published TIE really does straddle the target: inside at the shelf mass and
     outside at the +30 % mass
  6  each published ohmic window edge is bracketed by two records that sit on opposite
     sides of the target, and the log-interpolated edge reproduces the published value
  7  the published interval is the engine's own three-rung ladder, is non-degenerate,
     and is narrower than the mass-band decision it is being distinguished from
  8  the refusals are refusals: every N_ record is `contradicted` or `out_of_scope`
  9  the grid CSV agrees with the records row for row
 10  the 26 duplicated requests across legs returned identical result_sha256 -- an
     unplanned but real determinism check
"""
from __future__ import annotations
import csv, glob, hashlib, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.dirname(HERE)
LANE = os.path.dirname(os.path.dirname(STUDY))
sys.path.insert(0, os.path.join(LANE, "src"))
from contract import digest, verify as verify_record          # noqa: E402

ENGINE = "schottky_contact_transport"
TARGET = 1.0e-6
fails: list[str] = []


def check(label, ok, detail=""):
    print("  %-62s %s%s" % (label, "PASS" if ok else "FAIL",
                            "" if ok else "  -- " + detail))
    if not ok:
        fails.append(label)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rho(rec):
    return rec["observable"]["value"]


def need(cid):
    """A named record this study's claims rest on. A missing one is a FAIL, not a crash.

    An earlier version indexed `records[cid]` directly, and deleting one record that a
    published tie rests on raised KeyError instead of naming the check that broke. Exit 1
    either way, but a traceback tells a reader the verifier is broken rather than the
    study.
    """
    hit = records.get(cid.replace("+", ""))
    if hit is None:
        check("the record this claim rests on is present: %s" % cid, False, "missing")
        return None
    return hit[0]


# --------------------------------------------------------------------------------- 1
print("1. record integrity")
records, bad_hash, bad_engine = {}, [], []
for path in sorted(glob.glob(os.path.join(STUDY, "results", "*", "*.json"))):
    rec = json.load(open(path, encoding="utf-8"))
    if rec.get("contract") != "physroute.candidate_result.v2":
        continue
    records[rec["case_id"].replace("+", "")] = (rec, path)
    if not verify_record(rec):
        bad_hash.append(os.path.basename(path))
    if (rec.get("engine") or {}).get("id") != ENGINE:
        bad_engine.append(os.path.basename(path))
check("every record passes contract.verify (%d records)" % len(records),
      not bad_hash and len(records) >= 300, "%d failed: %s" % (len(bad_hash), bad_hash[:3]))
check("every record is this engine", not bad_engine, str(bad_engine[:3]))

# --------------------------------------------------------------------------------- 2
print("2. the decision hashes itself")
dec = json.load(open(os.path.join(STUDY, "outputs", "decision.json"), encoding="utf-8"))
check("decision_sha256 recomputes",
      dec.get("decision_sha256") == digest({k: v for k, v in dec.items()
                                            if k != "decision_sha256"}))
check("decision_status is design_selected", dec.get("decision_status") == "design_selected")
check("validation_status is in_silico_candidate_for_wet_lab",
      dec.get("validation_status") == "in_silico_candidate_for_wet_lab")

# --------------------------------------------------------------------------------- 3
print("3. engine_evidence resolves, hashes, and binds exactly")
ev = dec["engine_evidence"]
bad_path, bad_sha, bad_bind, bad_role = [], [], [], []
ROLES = {"decision_path", "independent_validation", "negative_control"}
for item in ev:
    p = os.path.join(STUDY, item["record_path"])
    if not os.path.isfile(p):
        bad_path.append(item["record_path"]); continue
    if sha256_file(p) != item["sha256"]:
        bad_sha.append(item["record_path"])
    if item["role"] not in ROLES:
        bad_role.append(item["role"])
    rec = json.load(open(p, encoding="utf-8"))
    if item["application_input_bindings"] != rec["request"]["supplied"]:
        bad_bind.append(item["record_path"])
check("%d evidence records exist" % len(ev), not bad_path, str(bad_path[:3]))
check("every evidence sha256 matches the file bytes", not bad_sha, str(bad_sha[:3]))
check("every evidence role is legal", not bad_role, str(bad_role[:3]))
check("every application_input_bindings EQUALS request.supplied exactly",
      not bad_bind, str(bad_bind[:3]))
check("at least one decision_path item",
      any(i["role"] == "decision_path" for i in ev))
dp_not_supported = []
for item in ev:
    if item["role"] != "decision_path":
        continue
    p_dp = os.path.join(STUDY, item["record_path"])
    if not os.path.isfile(p_dp):
        dp_not_supported.append(item["record_path"] + " (missing)")
        continue
    if json.load(open(p_dp, encoding="utf-8"))["verdict"] != "supported":
        dp_not_supported.append(item["record_path"])
check("every decision_path record is `supported`", not dp_not_supported,
      str(dp_not_supported[:3]))

# --------------------------------------------------------------------------------- 4
print("4. the selected design point clears the declared target, at both masses")
sel, worst = need("A_Si_nd8e19_phi070"), need("F_m247_nd8e19_phi700")
if sel is None or worst is None:
    print("  the selected design point is missing; sections 4 and 7 cannot run")
    raise SystemExit(1)
check("selected point <= 1e-6 ohm cm^2 (%.6e)" % rho(sel), rho(sel) <= TARGET)
check("selected point at +30 %% mass <= 1e-6 (%.6e)" % rho(worst), rho(worst) <= TARGET)
check("the +30 % mass really is a penalty here", rho(worst) > rho(sel))
check("the two runs differ ONLY in tunnelling_mass_override",
      {k: v for k, v in sel["request"]["supplied"].items()
       if k != "tunnelling_mass_override"}
      == {k: v for k, v in worst["request"]["supplied"].items()
          if k != "tunnelling_mass_override"})
check("the declared design ceiling is the one that was run",
      sel["request"]["supplied"]["barrier_height_eV"]
      == dec["selected_design"]["primary_selection_n_Si"]["barrier_height_ceiling_eV"])

# --------------------------------------------------------------------------------- 5
MASS_BY_TABLE = {"n_Si_300K_shelf_mass": (0, 0.0),
                 "n_Si_300K_mass_plus_30_percent": (0, 0.247),
                 "n_Si_300K_mass_minus_30_percent": (0, 0.133),
                 "n_4H_SiC_300K_shelf_mass": (4, 0.0)}
closes = dec["selected_design"]["where_the_ohmic_window_closes"]

print("5. every published tie really straddles the target")
# The tie list is READ OUT OF decision.json and matched to records by (semiconductor, donor
# density, barrier height), NOT hardcoded here. Hardcoding it meant a tie could be deleted from
# the decision document and this script would still exit 0 -- measured, by deleting the
# 0.60 eV / 5e19 n-Si row on a copy. `expected_ties` only bounds how few may be published.
PLUS_30 = {0: 0.247, 4: 0.377}                    # the +30 % override per semiconductor code


def _find(mat, nd, phi, mass):
    """A supported record at this (semiconductor, Nd, phi_b, mass override), or None.

    Several legs deliberately re-run the same grid point (A/B duplicate the primary grid, D and F
    duplicate the +30 % line), so more than one hit is normal and is used as a replicate check: if
    the duplicates disagree on rho_c by more than 1e-9 relative they are not the same measurement
    and this returns None rather than picking one.
    """
    hits = []
    for rec, _ in records.values():
        if rec["verdict"] != "supported":
            continue
        s = rec["request"]["supplied"]
        if int(s.get("semiconductor_code", 0)) != mat:
            continue
        if abs(s["donor_density_cm3"] - nd) > 1.0e-9 * nd:
            continue
        if abs(s["barrier_height_eV"] - phi) > 1.0e-9:
            continue
        if s["temperature_K"] != 300.0 or s.get("image_force_code", 0) != 0:
            continue
        if s.get("energy_grid_points", 1201) != 1201:
            continue
        if abs(s.get("tunnelling_mass_override", 0.0) - mass) > 1.0e-12:
            continue
        hits.append(rec)
    if not hits:
        return None
    lo, hi = min(rho(r) for r in hits), max(rho(r) for r in hits)
    if hi - lo > 1.0e-9 * hi:
        check("replicates of mat=%d Nd=%.0e phi=%.2f m=%s agree"
              % (mat, nd, phi, mass or "shelf"), False,
              "%d records span %.6e..%.6e" % (len(hits), lo, hi))
        return None
    return hits[0]


def _parse_case(case):
    """(semiconductor code, Nd, [phi_b ...]) out of a published tie's own case string."""
    mat = 4 if "SiC" in case else 0
    m_nd = re.search(r"([0-9.]+)e(\d+)\s*cm\^-3", case)
    if not m_nd:
        return None
    nd = float(m_nd.group(1)) * 10.0 ** int(m_nd.group(2))
    phis = [float(x) for x in re.findall(r"phi_b\s*=\s*([0-9.]+)(?:\s*to\s*([0-9.]+))?", case)[0]
            if x] if re.search(r"phi_b\s*=", case) else []
    if not phis:
        return None
    return mat, nd, phis


published_ties = dec["selected_design"]["published_ties_not_selected"]
check("at least 4 ties are published", len(published_ties) >= 4)
for entry in published_ties:
    case = entry.get("case", "")
    parsed = _parse_case(case)
    if parsed is None:
        check("tie case parses: %s" % case[:60], False, "unrecognised case string")
        continue
    mat, nd, phis = parsed
    mass = PLUS_30[mat]
    strip = len(phis) > 1
    if strip:
        # A published STRIP is defined by the decision's own two window edges, so check it
        # against those: every endpoint must lie between the +30 % edge and the shelf edge.
        lo_edge = hi_edge = None
        for table, (m, ms) in MASS_BY_TABLE.items():
            for nd_key, published in closes.get(table, {}).items():
                if m != mat or abs(float(nd_key) - nd) > 1.0e-9 * nd:
                    continue
                if not isinstance(published, (int, float)):
                    continue
                if ms == 0.0:
                    hi_edge = float(published)
                elif abs(ms - mass) < 1.0e-12:
                    lo_edge = float(published)
        check("strip %s is bounded by the decision's own two edges" % case[:40],
              lo_edge is not None and hi_edge is not None
              and all(lo_edge <= phi <= hi_edge for phi in phis),
              "edges %s..%s against endpoints %s" % (lo_edge, hi_edge, phis))
    # A tie is a case whose shelf-mass run is inside the target and whose +30 % run is outside.
    for phi in phis:
        a, b = _find(mat, nd, phi, 0.0), _find(mat, nd, phi, mass)
        if a is None:
            check("tie %s at phi_b=%.2f: the shelf-mass record exists" % (case[:40], phi), False,
                  "no supported shelf-mass record at that point")
            continue
        check("tie %s at phi_b=%.2f: shelf mass %.4e is inside the target"
              % (case[:40], phi, rho(a)), rho(a) <= TARGET)
        if b is None:
            # Only legitimate inside a strip, whose far end IS the shelf-mass edge: nothing was
            # run at +30 % there because the decision locates that end by interpolation, not by a
            # run. Stated rather than silently skipped, and refused outside a strip.
            check("tie %s at phi_b=%.2f: a +30 %% record exists" % (case[:40], phi), strip,
                  "no +30 %% record; inside a strip that is expected, alone it is a gap")
            continue
        check("tie %s at phi_b=%.2f: +30 %% mass %.4e is outside the target"
              % (case[:40], phi, rho(b)), rho(b) > TARGET)

# --------------------------------------------------------------------------------- 5b
print("5b. the published tie list is COMPLETE against the records")
# The other half of the tamper hole: checking that each published tie is real does not stop one
# being DELETED. So enumerate every grid point the records themselves show straddling the target
# -- shelf mass inside, +30 % outside -- and require the decision to publish each one. Deleting
# the 0.60 eV / 5e19 n-Si row now fails here by name.
by_point = {}
for rec_, _ in records.values():
    if rec_["verdict"] != "supported":
        continue
    s = rec_["request"]["supplied"]
    if s.get("temperature_K") != 300.0 or s.get("image_force_code", 0) != 0:
        continue
    if s.get("energy_grid_points", 1201) != 1201:
        continue
    key = (int(s.get("semiconductor_code", 0)), s["donor_density_cm3"],
           s["barrier_height_eV"], s.get("tunnelling_mass_override", 0.0))
    by_point.setdefault(key, []).append(rho(rec_))
straddlers = []
for (mat, nd, phi, m), vals in sorted(by_point.items()):
    if m != 0.0 or mat not in PLUS_30:
        continue
    heavy = by_point.get((mat, nd, phi, PLUS_30[mat]))
    if not heavy:
        continue
    if min(vals) <= TARGET < min(heavy):
        straddlers.append((mat, nd, phi))
check("the records contain at least 6 straddling grid points (found %d)" % len(straddlers),
      len(straddlers) >= 6)
covered = []
for entry in published_ties:
    parsed = _parse_case(entry.get("case", ""))
    if parsed is None:
        continue
    mat, nd, phis = parsed
    lo, hi = min(phis), max(phis)
    covered.append((mat, nd, lo, hi))
for mat, nd, phi in straddlers:
    hit = any(m == mat and abs(n - nd) <= 1.0e-9 * nd and lo - 1.0e-9 <= phi <= hi + 1.0e-9
              for (m, n, lo, hi) in covered)
    check("straddler mat=%d Nd=%.0e phi_b=%.2f is published as a tie" % (mat, nd, phi), hit,
          "the records say this point is undecided and the decision does not say so")

# --------------------------------------------------------------------------------- 6
print("6. every published window edge is bracketed and reproduces")
# The edge list is READ OUT OF decision.json, not hardcoded. Hardcoded, the silicon edge could
# be moved 0.8320 -> 0.90 in the decision document and this script would still exit 0 -- measured,
# on a copy, before this was rewritten. Every NUMERIC entry of the decision's own closing table
# plus the two SiC band edges is checked, and the count is asserted, so an edge cannot be moved
# and cannot be deleted to avoid being checked.
EDGES = []
for table, (mat, mass) in MASS_BY_TABLE.items():
    if table not in closes:
        check("decision.json still publishes %s" % table, False, "table missing")
        continue
    for nd_key, published in closes[table].items():
        if not isinstance(published, (int, float)):
            continue                         # e.g. "refused, not certifiable" -- checked in 6b
        EDGES.append((mat, float(nd_key), mass, float(published)))
sic = dec["selected_design"]["secondary_selection_n_4H_SiC"]
for key, mass in (("ohmic_window_edge_eV_shelf_mass", 0.0),
                  ("ohmic_window_edge_eV_mass_plus_30_percent", 0.377),
                  ("ohmic_window_edge_eV_mass_minus_30_percent", 0.203)):
    v = sic.get(key)
    if isinstance(v, (int, float)):
        EDGES.append((4, float(sic["donor_density_cm3"]), mass, float(v)))
si = dec["selected_design"]["primary_selection_n_Si"]
for key, mass in (("ohmic_window_edge_eV_shelf_mass", 0.0),
                  ("ohmic_window_edge_eV_mass_plus_30_percent", 0.247),
                  ("ohmic_window_edge_eV_mass_minus_30_percent", 0.133)):
    v = si.get(key)
    if isinstance(v, (int, float)):
        EDGES.append((0, float(si["donor_density_cm3"]), mass, float(v)))
EDGES = sorted(set(EDGES))
check("the decision publishes at least 15 numeric window edges (found %d)" % len(EDGES),
      len(EDGES) >= 15)
for mat, nd, m, published in EDGES:
    pts = []
    for rec, _ in records.values():
        if rec["verdict"] != "supported":
            continue
        s = rec["request"]["supplied"]
        if int(s.get("semiconductor_code", 0)) != mat:
            continue
        if abs(s["donor_density_cm3"] - nd) > 1.0e-9 * nd:
            continue
        if s["temperature_K"] != 300.0 or s.get("image_force_code", 0) != 0:
            continue
        if s.get("energy_grid_points", 1201) != 1201:
            continue
        if s.get("tunnelling_mass_override", 0.0) != m:
            continue
        pts.append((s["barrier_height_eV"], rho(rec)))
    pts = sorted(set(pts))
    got = None
    for (p0, r0), (p1, r1) in zip(pts, pts[1:]):
        if r0 <= TARGET < r1:
            f = math.log(TARGET / r0) / math.log(r1 / r0)
            got = p0 + f * (p1 - p0)
            break
    check("edge mat=%d Nd=%.0e m=%s -> %s (published %.4f)"
          % (mat, nd, m or "shelf", "%.4f" % got if got else "none", published),
          got is not None and abs(got - published) < 5.0e-4,
          "bracket missing or moved")

# --------------------------------------------------------------------------------- 7
print("7. the published interval is the engine's own ladder, and it is narrow")
u = sel["observable"]["uncertainty"]
check("uncertainty kind is discretization_interval",
      u.get("kind") == "discretization_interval")
check("the ladder has three rungs", len(u.get("ladder", [])) == 3)
check("the ladder is not degenerate", u.get("degenerate") is False)
ladder_rel = u["relative_half_width"]
mass_rel = abs(rho(worst) - rho(sel)) / rho(sel)
check("the ladder (%.3e) is >=1e4 narrower than the mass band (%.3f)"
      % (ladder_rel, mass_rel), mass_rel / ladder_rel > 1.0e4)
grid = {cid: rec for cid, (rec, _) in records.items() if cid.startswith("M_grid")}
rels = {int(cid[6:]): grid[cid]["observable"]["uncertainty"]["relative_half_width"]
        for cid in grid}
check("the ladder responds to its own knob over >=2 decades (%s)"
      % {k: "%.2e" % v for k, v in sorted(rels.items())},
      max(rels.values()) / min(rels.values()) > 100.0)
check("and rho_c is unchanged across that knob to 1e-5 relative",
      max(abs(grid[c]["observable"]["value"] / rho(sel) - 1.0) for c in grid) < 1.0e-5)

# --------------------------------------------------------------------------------- 8
print("8. the refusals are refusals")
refusals = {c: r for c, (r, _) in records.items() if c.startswith("N")}
check("all %d N_ controls are refused" % len(refusals),
      refusals and all(r["verdict"] in ("contradicted", "out_of_scope")
                       for r in refusals.values()),
      str({c: r["verdict"] for c, r in refusals.items() if r["verdict"] == "supported"}))
too_ohmic = need("N7_the_contact_is_too_ohmic_to_rectify")
check("the too-ohmic control fails `the_contact_rectifies` and nothing else",
      too_ohmic is not None
      and [g["name"] for g in too_ohmic["gates"]
           if g["status"] == "failed"] == ["the_contact_rectifies"])
n_rect = sum(1 for r, _ in records.values()
             if any(g["name"] == "the_contact_rectifies" and g["status"] == "failed"
                    for g in r["gates"]))
check("the rectification gate refused 30 of the grid's runs (%d)" % n_rect, n_rect == 30)

# --------------------------------------------------------------------------------- 9
print("9. the grid CSV agrees with the records")
rows = list(csv.DictReader(open(os.path.join(STUDY, "outputs",
                                             "ohmic_window_grid.csv"), encoding="utf-8")))
check("one CSV row per record (%d)" % len(rows), len(rows) == len(records))
mismatch = []
for row in rows:
    hit = records.get(row["case_id"].replace("+", ""))
    if hit is None:
        mismatch.append(row["case_id"] + " (no record)")
        continue
    rec, _ = hit
    if row["verdict"] != rec["verdict"]:
        mismatch.append(row["case_id"])
    if rec["observable"]["value"] is not None:
        if abs(float(row["rho_c_ohm_cm2"]) / rec["observable"]["value"] - 1.0) > 1.0e-5:
            mismatch.append(row["case_id"])
    elif row["rho_c_ohm_cm2"]:
        mismatch.append(row["case_id"])
check("every CSV verdict and rho_c matches its record", not mismatch, str(mismatch[:3]))
n_clear = sum(1 for row in rows if row["clears_1e-6_target"] == "True")
check("the CSV's own pass column counts %d clearing cells" % n_clear, n_clear > 100)

# --------------------------------------------------------------------------------- 10
print("10. the duplicated requests were deterministic")
byreq = {}
for rec, _ in records.values():
    byreq.setdefault(rec["request_sha256"], []).append(rec)
dups = [v for v in byreq.values() if len(v) > 1]
inconsistent = [v[0]["case_id"] for v in dups
                if len({r["result_sha256"] for r in v}) != 1]
check("%d requests were run more than once" % len(dups), len(dups) >= 20)
check("every repeated request returned an identical result_sha256",
      not inconsistent, str(inconsistent[:3]))

print()
if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails:
        print("  -", f)
    raise SystemExit(1)
print("all checks passed")
