#!/usr/bin/env python3
"""Which fcc metal is the best hydrogen-electrode catalyst, and what a PGM-free one costs.

THE DECISION
------------
A PEM fuel cell oxidises hydrogen at its anode and a PEM electrolyser evolves it at its
cathode. Both reactions run through the same adsorbed intermediate, H*, and the
computational hydrogen electrode reduces both to one descriptor: dG_H, the free energy of
H* referenced to half a gas-phase H2 at 0 V on the RHE scale. Thermoneutral is optimal --
the Sabatier apex -- and the quantity a catalyst screen wants to minimise is |dG_H|, which
is also (see below, it is derived and not asserted) the thermodynamic overpotential the
reaction needs.

This study computes dG_H for every fcc metal this lane's surface engine will build, and
then asks three questions: which metal is best and by how much, whether any non-platinum-
group metal survives, and whether the calculation can tell the fuel-cell reaction from the
electrolyser one.

WHAT IT SETTLES
---------------
Three eliminations, and they are the study's product. NICKEL, gold and silver all sit
further from thermoneutral than the model's own best by more than the model's own 119 mV
error bar -- by 156, 301 and 364 mV. Those calls are safe. Aluminium is not among them and
is not a fourth elimination: it is WITHDRAWN, because the site it was quoted at is not its
own minimum, and at either site it is far out on the weak-binding leg.

WHAT IT REFUSES TO SETTLE, AND WHY THAT IS THE HEADLINE
--------------------------------------------------------
It does not name a best metal, because it cannot.

The model's |dG_H| minimum among the metals it can rank on a uniform slab is COPPER, at
133 meV, with platinum second at 147 meV. Fourteen millielectronvolts. The model's error
against the one hydrogen adsorption energy anybody has measured on any of these surfaces --
H/Pt(111), -0.45 +- 0.10 eV -- is 119 meV, eight times that gap and larger than the
measurement's own uncertainty. So the apex is a TIER and not a winner, and the tier that
survives every choice this study had to make is {Cu, Pt}.

That is not a small caveat attached to a result. Copper is not a hydrogen-electrode
catalyst and platinum is; a descriptor that cannot separate them at this resolution has
told us about its own resolution, not about the metals.

THREE CONSTANTS THAT DECIDE THE APEX, AND ONE NUMBER THAT MEASURES ALL THREE
-----------------------------------------------------------------------------
Copper's dG_H is POSITIVE and platinum's is NEGATIVE. The objective is |dG_H|. So any
constant that shifts every metal's dG_H by the same amount -- a shift that cannot reorder
dG_H itself, and would be dismissed as common-mode in any study ranking on the signed value
-- moves the two of them in OPPOSITE directions in the ranking. The crossover is computed
here and it is +7.1 meV: any common shift more positive than that hands the apex from
copper to platinum.

Three such shifts are in play and every one of them is larger than 7.1 meV.

  * The gas-reference convention. dG = dE + dZPE - T dS omits the gas-phase thermal
    enthalpy H(298) - H(0) = 8.468 kJ/mol; including it is equally defensible and shifts
    every dG_H by -43.9 meV. Both are computed. It keeps the apex with copper and widens
    its lead to 102 meV -- and it drops PALLADIUM out of the tier, so the convention
    changes who is shortlisted, not only by how much.

  * The temperature. A PEM fuel cell anode runs at about 353 K, not the 298.15 K this study
    is evaluated at, and the gas entropy term enters dG_H as +T*S(H2)/2. Holding the
    entropies frozen at their 298 K values -- which makes this a LOWER bound, since both
    entropies rise with temperature -- every dG_H moves at least +34 meV more positive by
    353 K, and platinum takes the apex from copper. This study cannot do better than a
    bound: its gas reference is a 298 K table, and the lane's own `pmutt_thermo` refuses
    hydrogen below 438 K. (The per-metal bound runs 33-36 meV; the smallest is quoted.)

  * The site. The engine scans all four adsorption sites on every run and publishes each
    energy. On aluminium the requested fcc hollow is 124.7 meV above the ontop minimum and
    on IRIDIUM it is 35.6 meV above it, both past the engine's own 20 meV degeneracy
    threshold, so neither can be quoted from the uniform slab. Recomputed at their own
    minima -- one extra partial Hessian each, no new surface run, because the site scan was
    already in the record -- iridium becomes the model's |dG_H| minimum at 89 meV and
    palladium drops out of the tier again.

So the apex tier is {Cu, Pt, Pd} on the study's nominal basis, {Cu, Pt} under the sibling
convention, {Ir, Cu, Pt} at each metal's own minimum site, and {Cu, Ir, Pt} under both. The
intersection -- the shortlist this study will defend -- is {Cu, Pt}.

THE PLATINUM-GROUP-FREE QUESTION, ANSWERED WITH A NUMBER
----------------------------------------------------------
Copper is in the shortlist and it is not a recommendation of copper: it is there because the
model cannot resolve it against platinum, and "unresolved" is not "as good".

Nickel is the metal an alkaline electrolyser actually runs on, and it is the one non-PGM
candidate this calculation can PRICE. Its |dG_H| is 289 meV against platinum's 147, so it
carries 142 mV of extra thermodynamic overpotential, and that difference is outside the
119 mV error bar. That single number is the study's PGM-free answer: not "no", and not
"copper", but "nickel, at 142 mV, and that is the only PGM-free penalty this chain can
resolve".

HOR AND HER SHARE A DESCRIPTOR AND THIS CALCULATION CANNOT TELL THEM APART
---------------------------------------------------------------------------
Not an omission -- a derived result, and it is derived rather than asserted. Write the CHE
free-energy diagram for evolution: Volmer (H+ + e- + * -> H*) has dG1 = dG_H + eU and
Heyrovsky (H* + H+ + e- -> H2 + *) has dG2 = eU - dG_H, because the two steps must sum to
the overall 2eU. Both are downhill only for U <= -|dG_H|/e. Run the same diagram backwards
for oxidation and both steps are downhill only for U >= +|dG_H|/e. The magnitude is the SAME
FUNCTION of the same descriptor; only the sign differs, and the sign is set by which
direction you are driving the cell, not by which metal you built it from. So the ranking is
identical for the two reactions by construction, for any set of free energies whatever, and
this study checks that it says so rather than presenting the coincidence as a finding.

Everything that WOULD separate them -- the Tafel/Heyrovsky barriers, CO poisoning of a
reformate-fed anode, the opposite coverage limits the two reactions run at, the fact that a
real PEMWE cathode and a real PEMFC anode differ in loading by two orders of magnitude --
is outside this chain, and is declared.

WHAT IS OUTSIDE THE ENGINE, AND IT MATTERS MORE HERE THAN ANYWHERE
--------------------------------------------------------------------
`uma_surface` builds fcc slabs only. Ruthenium, iron, cobalt, molybdenum and tungsten are
refused because ase will not guess an fcc lattice constant for a metal whose reference state
is not fcc. Ruthenium is one of the best HER metals known and MoS2 and Ni-Mo are the two
most-studied PGM-free hydrogen catalysts; none of them can appear here. RHODIUM is inside
the engine and was attempted, and the engine's OWN slab-thickness gate refused it -- its
adsorption energy spans 92 meV over 3/4/5 layers -- so it is retained as a refusal and not
as a number.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LANE = HERE.parents[1]
OUTPUT = HERE / "outputs"
RECORDS = OUTPUT / "records"
sys.path.insert(0, str(LANE / "src"))

from contract import digest, stable_bytes, verify   # noqa: E402
from lane import run_one                            # noqa: E402

# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


STUDY_ID = _cfg("STUDY_ID", "hydrogen_electrode_catalyst")

BOLTZMANN_EV_PER_K = _cfg("BOLTZMANN_EV_PER_K", 8.617333262e-5)
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)
FARADAY = _cfg("FARADAY", 96485.33212)
EV_PER_CM1 = _cfg("EV_PER_CM1", 1.239841984e-4)

# --- the candidates -----------------------------------------------------------------
# Every metal `uma_surface` will build a slab for. Not a curated subset: the engine's own
# domain, so that "which is best" is answered over everything available rather than over a
# list chosen after the numbers were seen.
#
# `platinum_group` is what the PGM-free question is asked against. `bulk_hydride_former`
# and `dissolves_in_the_acid_of_a_PEM` are DECLARED RULES: real constraints on a hydrogen
# electrode that nothing in this chain can compute, carried as flags beside the tiers and
# deliberately NOT used to assign them (see `declared_rules_this_chain_cannot_compute`).
CANDIDATES = _cfg("CANDIDATES", {
    13: {"symbol": "Al", "name": "aluminium", "platinum_group": False,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": True,
         "role": "an sp metal, carried to anchor the weak-binding leg of the volcano"},
    28: {"symbol": "Ni", "name": "nickel", "platinum_group": False,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": True,
         "role": "the PGM-free hydrogen catalyst an ALKALINE electrolyser actually runs on, "
                 "and the serious non-precious candidate in this set"},
    29: {"symbol": "Cu", "name": "copper", "platinum_group": False,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": True,
         "role": "a coinage metal, not used as a hydrogen-electrode catalyst, and the metal "
                 "this model puts closest to thermoneutral"},
    45: {"symbol": "Rh", "name": "rhodium", "platinum_group": True,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": False,
         "role": "a platinum-group metal; attempted here and refused by the engine's own "
                 "slab-thickness gate"},
    46: {"symbol": "Pd", "name": "palladium", "platinum_group": True,
         "bulk_hydride_former": True, "dissolves_in_the_acid_of_a_PEM": False,
         "role": "a platinum-group metal used as an HOR catalyst, and the one metal here "
                 "that absorbs hydrogen into its bulk at cathodic potentials"},
    47: {"symbol": "Ag", "name": "silver", "platinum_group": False,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": True,
         "role": "a coinage metal, carried to anchor the weak-binding leg"},
    77: {"symbol": "Ir", "name": "iridium", "platinum_group": True,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": False,
         "role": "the platinum-group metal a PEM electrolyser already carries on its ANODE "
                 "for oxygen evolution, so its hydrogen-side behaviour is a live question"},
    78: {"symbol": "Pt", "name": "platinum", "platinum_group": True,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": False,
         "role": "the incumbent on both electrodes, and the ONLY metal in this set with a "
                 "measured hydrogen adsorption energy to check the model against"},
    79: {"symbol": "Au", "name": "gold", "platinum_group": False,
         "bulk_hydride_former": False, "dissolves_in_the_acid_of_a_PEM": False,
         "role": "a coinage metal, carried to anchor the weak-binding leg"},
})

# Attempted and refused by the engine, not skipped. The record is retained.
REFUSED_BY_THE_ENGINE = _cfg("REFUSED_BY_THE_ENGINE", {45: "inconclusive"})

# Not in the engine at all. Named because two of them are the metals a real PGM-free
# hydrogen catalyst is made of, so their absence is a hole in the answer and not a detail.
OUTSIDE_THE_ENGINE = _cfg("OUTSIDE_THE_ENGINE", {
    "Ru": "hcp; one of the best HER metals known and the obvious missing candidate",
    "Fe": "bcc, and magnetic; OC20's spin settings treat it differently from these",
    "Co": "hcp, and magnetic",
    "Mo": "bcc; MoS2 and Ni-Mo are the two most-studied PGM-free hydrogen catalysts and "
          "neither can be built here",
    "W":  "bcc; tungsten carbide is a classic Pt-substitute hydrogen catalyst",
})

# --- the gas-phase half-H2 reference at 298.15 K --------------------------------------
# Not from a solver, and the reason is retained as evidence rather than asserted:
# `pmutt_thermo` refuses H2 at this temperature because its rigid rotor is the CLASSICAL
# one and hydrogen's rotational temperature is 87.6 K, so T/theta_rot = 3.40 against the
# engine's requirement of 5. The same engine reproduces the 500 K entry of the same table
# to 0.25 %, and both records are kept.
H2_ZPE_EV = _cfg("H2_ZPE_EV", 0.2728)                   # 1/2 h nu, nu = 4401.21 cm^-1
H2_ENTROPY_J_PER_MOL_K = _cfg("H2_ENTROPY_J_PER_MOL_K", 130.680)     # JANAF, 298.15 K, 1 bar
H2_ENTROPY_500K_J_PER_MOL_K = _cfg("H2_ENTROPY_500K_J_PER_MOL_K", 145.737)
# H(298.15) - H(0) for H2, JANAF. The common CHE assembly omits this; including it is
# equally defensible. Here it is not a cosmetic difference: see `apex_crossover`.
H2_THERMAL_ENTHALPY_J_PER_MOL = _cfg("H2_THERMAL_ENTHALPY_J_PER_MOL", 8468.0)

# --- the one measured anchor ----------------------------------------------------------
# workers/uma_surface.py, EXPERIMENTAL_EADS[(78, 111, "H", "fcc")]: H/Pt(111) against
# 1/2 H2(g) at low coverage, from the dissociative heat of adsorption of H2 (Christmann,
# Ertl & Pignet, Surf. Sci. 54 (1976) 365). The ONLY external number any metal in this set
# can be checked against, and the model misses it by more than its stated uncertainty.
PT_MEASURED_EADS_EV = _cfg("PT_MEASURED_EADS_EV", -0.45)
PT_MEASURED_HALF_WIDTH_EV = _cfg("PT_MEASURED_HALF_WIDTH_EV", 0.10)

# The engine's own site-degeneracy threshold. Below this a site preference is not a result.
SITE_DEGENERACY_EV = _cfg("SITE_DEGENERACY_EV", 0.02)
SITE_NAMES = _cfg("SITE_NAMES", ("ontop", "bridge", "fcc", "hcp"))   # index == site_code on (111)

# --- fixed surface construction, shared by both engines --------------------------------
# Identical to the construction the certified cathodic-protection study used, which is why
# seven of this study's surface records and eight of its vibrational records are that
# study's own retained runs rather than repeats of them.
SLAB = _cfg("SLAB", {"facet_code": 0, "adsorbate_code": 1, "site_code": 2,
        "supercell_size": 2, "n_layers": 4, "free_layers": 2, "vacuum_angstrom": 10.0})
REQUESTED_SITE = SITE_NAMES[SLAB["site_code"]]
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 3600.0)

# --- the operating conditions this study does NOT evaluate at ---------------------------
PEMFC_ANODE_TEMPERATURE_K = _cfg("PEMFC_ANODE_TEMPERATURE_K", 353.15)    # a PEM fuel cell runs hot; this study does not
PMUTT_H2_FLOOR_K = _cfg("PMUTT_H2_FLOOR_K", 438.0)              # 5 * theta_rot, below which pmutt_thermo refuses H2


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stable_bytes(value))


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def secondary(record: dict[str, Any], name: str):
    for item in record.get("secondary_observables", []):
        if item.get("name") == name:
            return item.get("value")
    return None


def reusable(engine: str, case: str, supplied: dict[str, Any], want: str):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if record.get("verdict") != want or not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(engine: str, case: str, supplied: dict[str, Any], *,
            reuse: bool, want: str = "supported"):
    if reuse:
        cached = reusable(engine, case, supplied, want)
        if cached is not None:
            return cached[0], cached[1], True
    record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
    if record.get("verdict") != want:
        raise RuntimeError(f"{engine}/{case}: wanted {want}, got {record.get('verdict')} "
                           f"({record.get('verdict_reason')})")
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": "physroute.hydrogen_electrode_catalyst.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def run(reuse: bool) -> dict[str, Any]:                       # noqa: C901 - one recipe
    evidence: list[dict[str, Any]] = []

    def note(engine, case, record, path, reused, role="decision_path"):
        evidence.append({
            "case_id": case, "engine": engine, "engine_id": engine, "role": role,
            "record_path": str(path.relative_to(HERE)),
            "record_sha256": record["result_sha256"],
            "record_file_sha256": file_sha256(path),
            "sha256": file_sha256(path),
            "solver_version": record["engine"]["version"],
            "verdict": record["verdict"], "reused": reused,
        })

    kT = BOLTZMANN_EV_PER_K * TEMPERATURE_K

    # ------------------------------------------- 1. the gas-phase reference ----------
    h2_request = {"molecular_mass_amu": 2.016, "rotational_temperature_K": 87.6,
                  "vibrational_wavenumber_cm-1": 4401.0, "vibrational_mode_count": 1,
                  "linear_molecule": 1, "spin_degeneracy": 1,
                  "rotational_symmetry_number": 2}
    refused, path, reused = execute("pmutt_thermo", "h2_reference_298K",
                                    dict(h2_request, temperature_K=TEMPERATURE_K),
                                    reuse=reuse, want="out_of_scope")
    note("pmutt_thermo", "h2_reference_298K", refused, path, reused,
         role="negative_control")
    validated, path, reused = execute("pmutt_thermo", "h2_reference_500K",
                                      dict(h2_request, temperature_K=500.0), reuse=reuse)
    note("pmutt_thermo", "h2_reference_500K", validated, path, reused,
         role="independent_validation")
    entropy_500 = secondary(validated, "entropy_J_per_mol_K")

    # dG_H = dE + ZPE(H*) - T S(H*) - [ 1/2 ZPE(H2) - T * 1/2 S(H2) ]
    # so the constant carried per metal is +T*S(H2)/2 - ZPE(H2)/2.
    half_h2_correction = -(H2_ZPE_EV / 2.0
                           - TEMPERATURE_K * (H2_ENTROPY_J_PER_MOL_K / 2.0) / FARADAY)
    # The sibling convention: include the gas-phase thermal enthalpy H(298) - H(0).
    thermal_shift = -(H2_THERMAL_ENTHALPY_J_PER_MOL / 2.0) / FARADAY

    # ------------------------------------------- 2. the metals -----------------------
    metals: dict[int, dict[str, Any]] = {}
    refused_records: dict[str, Any] = {}
    pt_gate: dict[str, Any] = {}
    for z, meta in CANDIDATES.items():
        symbol = meta["symbol"]
        want = REFUSED_BY_THE_ENGINE.get(z, "supported")
        case = f"{symbol}_Eads"
        record, path, reused = execute("uma_surface", case, dict(SLAB, metal_atomic_number=z),
                                       reuse=reuse, want=want)
        surface_secondaries = {x["name"]: x["value"] for x in record["secondary_observables"]}
        site_energy = {name: surface_secondaries[f"adsorption_energy_at_{name}_site_eV"]
                       for name in SITE_NAMES}
        if want != "supported":
            # Retained, not discarded. The engine's own numerical gate refused this metal
            # and that is a result about the slab, not a missing row.
            note("uma_surface", case, record, path, reused, role="negative_control")
            failed = [g["name"] for g in record["gates"] if g["status"] == "failed"]
            refused_records[symbol] = {
                "symbol": symbol, "name": meta["name"], "verdict": record["verdict"],
                "verdict_reason": record["verdict_reason"],
                "gates_that_failed": failed,
                "electronic_adsorption_energy_eV_that_was_withheld":
                    surface_secondaries["adsorption_energy_at_fcc_site_eV"],
                "slab_thickness_spread_eV": surface_secondaries["slab_thickness_spread_eV"],
                "thickness_ladder_eV": record["diagnostics"]["thickness_ladder_eV"],
                "site_energies_eV": site_energy,
                "why_it_is_not_ranked": (
                    "the engine's own slab-thickness ladder did not converge, so no "
                    "adsorption energy is published for this metal and none is used. The "
                    "number the ladder was straddling is carried above so a reader can see "
                    "what was withheld and how far it would have moved the answer"),
            }
            continue
        note("uma_surface", case, record, path, reused)
        e_ads = float(record["observable"]["value"])
        surface_half_width = record["observable"]["uncertainty"].get("half_width")
        for g in record["gates"]:
            if g["name"] == "agrees_with_the_experimental_adsorption_energy" and z == 78:
                pt_gate = g

        case = f"{symbol}_vib"
        vrecord, path, reused = execute(
            "uma_vibrations", case,
            dict(SLAB, metal_atomic_number=z, temperature_K=TEMPERATURE_K), reuse=reuse)
        note("uma_vibrations", case, vrecord, path, reused)
        # ZPE and the entropy term are taken from their OWN secondaries and assembled here.
        # `gibbs_correction_to_electronic_energy_eV`, which the same engine also publishes,
        # is ZPE - T*S with the vibrational thermal energy dropped; it is not a Gibbs
        # correction and is deliberately not read.
        zpe = secondary(vrecord, "zero_point_energy_eV")
        ts = secondary(vrecord, "entropy_contribution_at_temperature_eV")
        waves = list(vrecord["diagnostics"]["wavenumbers_cm-1"])
        # The piece that engine field drops, assembled from the published wavenumbers so
        # the size of the thing it drops is on the record rather than asserted.
        u_vib = sum((w * EV_PER_CM1) / math.expm1(w * EV_PER_CM1 / kT) for w in waves)

        delta_g = e_ads + zpe - ts + half_h2_correction
        most_stable = min(site_energy, key=site_energy.get)
        site_gap = site_energy[REQUESTED_SITE] - site_energy[most_stable]
        metals[z] = dict(meta, **{
            "atomic_number": z,
            "electronic_adsorption_energy_eV": e_ads,
            "zero_point_energy_eV": zpe,
            "entropy_term_at_298K_eV": ts,
            "adsorbate_entropy_J_per_mol_K": ts * FARADAY / TEMPERATURE_K,
            "vibrational_thermal_energy_eV": u_vib,
            "wavenumbers_cm-1": waves,
            "delta_g_h_eV": delta_g,
            "delta_g_h_eV_with_gas_thermal_enthalpy": delta_g + thermal_shift,
            "delta_g_h_eV_with_both_thermal_terms": delta_g + thermal_shift + u_vib,
            "theoretical_overpotential_V": abs(delta_g),
            "softest_mode_cm-1": secondary(vrecord, "softest_real_mode_cm-1"),
            "softest_mode_hnu_over_kT": secondary(vrecord, "softest_mode_hnu_over_kT"),
            "imaginary_modes": secondary(vrecord, "imaginary_mode_count"),
            "site_energies_eV": site_energy,
            "most_stable_site": most_stable,
            "requested_site_is_degenerate_with_the_minimum": site_gap <= SITE_DEGENERACY_EV,
            "requested_site_above_minimum_eV": site_gap,
            "finite_size_half_width_eV": surface_half_width,
            "coverage_sensitivity_eV": surface_secondaries["coverage_sensitivity_eV"],
            "slab_thickness_spread_eV": surface_secondaries["slab_thickness_spread_eV"],
            "adsorption_energy_water_referenced_eV":
                surface_secondaries["adsorption_energy_water_referenced_eV"],
        })

    # ------------- 2b. what the site error costs, on every metal that has one ---------
    #
    # The site scan is already inside the surface record, so no new surface run is needed --
    # only the partial Hessian at the site the engine prefers. Two metals need it: Al, where
    # the fcc hollow is 125 mV above ontop, and Ir, where it is 36 mV above.
    off_site = [z for z, b in metals.items()
                if not b["requested_site_is_degenerate_with_the_minimum"]]
    for z in sorted(off_site):
        body = metals[z]
        site_code = SITE_NAMES.index(body["most_stable_site"])
        case = f"{body['symbol']}_{body['most_stable_site']}_vib"
        vrecord, path, reused = execute(
            "uma_vibrations", case,
            dict(SLAB, metal_atomic_number=z, site_code=site_code,
                 temperature_K=TEMPERATURE_K), reuse=reuse)
        note("uma_vibrations", case, vrecord, path, reused, role="independent_validation")
        zpe_min = secondary(vrecord, "zero_point_energy_eV")
        ts_min = secondary(vrecord, "entropy_contribution_at_temperature_eV")
        dg_min = (body["site_energies_eV"][body["most_stable_site"]] + zpe_min - ts_min
                  + half_h2_correction)
        body["zero_point_energy_eV_at_the_minimum_site"] = zpe_min
        body["entropy_term_at_298K_eV_at_the_minimum_site"] = ts_min
        body["delta_g_h_eV_at_the_minimum_site"] = dg_min
        body["site_shift_in_the_overpotential_mV"] = (abs(dg_min)
                                                      - abs(body["delta_g_h_eV"])) * 1000.0

    # Each metal's free energy at the site the engine's own scan prefers. Where the
    # requested site is degenerate with the minimum the requested value IS that number,
    # which is why no Hessian was run for those metals.
    def at_minimum_site(body: dict[str, Any]) -> float:
        return body.get("delta_g_h_eV_at_the_minimum_site", body["delta_g_h_eV"])

    for body in metals.values():
        body["delta_g_h_eV_on_the_minimum_site_basis"] = at_minimum_site(body)
    by_symbol = {b["symbol"]: b for b in metals.values()}

    # ------------------------------------------- 3. the one measured anchor -----------
    computed_pt = metals[78]["electronic_adsorption_energy_eV"]
    model_error_eV = abs(computed_pt - PT_MEASURED_EADS_EV)
    half_width = model_error_eV                    # the error bar the tiers are decided on

    # ------------------------------------------- 4. the four bases -------------------
    #
    # Two binary choices the study had to make and neither of which the physics settles:
    # which gas-reference convention, and whether each metal is quoted on the UNIFORM slab
    # it was asked for or at the site the engine's own scan prefers. All four corners are
    # tiered, and the shortlist the study defends is the intersection.
    def tier_at(basis_site: str, basis_convention: str):
        """(rankable |dG| map, apex tier, withdrawn) at one corner."""
        shift = thermal_shift if basis_convention == "with_gas_thermal_enthalpy" else 0.0
        values, withdrawn = {}, []
        for body in metals.values():
            if basis_site == "minimum_site":
                dg = at_minimum_site(body) + shift
            else:
                if not body["requested_site_is_degenerate_with_the_minimum"]:
                    withdrawn.append(body["symbol"])
                    continue
                dg = body["delta_g_h_eV"] + shift
            values[body["symbol"]] = abs(dg)
        best = min(values.values())
        apex = sorted(s for s, v in values.items() if v - best <= half_width)
        return values, apex, sorted(withdrawn), best

    BASES = [("requested_site", "common_CHE"), ("requested_site", "with_gas_thermal_enthalpy"),
             ("minimum_site", "common_CHE"), ("minimum_site", "with_gas_thermal_enthalpy")]
    corners = {}
    for site_basis, convention in BASES:
        values, apex, withdrawn, best = tier_at(site_basis, convention)
        corners[f"{site_basis}|{convention}"] = {
            "site_basis": site_basis, "convention": convention,
            "overpotential_V": values, "apex_tier": apex,
            "withdrawn_on_the_site": withdrawn,
            "model_minimum_symbol": min(values, key=values.get),
            "model_minimum_V": best,
        }
    robust = sorted(set.intersection(*(set(c["apex_tier"]) for c in corners.values())))
    nominal_key = "requested_site|common_CHE"
    nominal = corners[nominal_key]

    # ------------------------------------------- 5. the tiers ------------------------
    #
    # Three tiers and each is decided by something computed. `unresolved_wrong_site` exists
    # because the engine scans every site and this study requested one; `apex_tier` and
    # `resolvably_off_the_apex` are separated by the error bar and NOT by the point values,
    # which is the whole difference between publishing a half-width and using one.
    tiers: dict[str, list[dict[str, Any]]] = {
        "apex_tier_unresolved": [], "resolvably_off_the_apex": [],
        "unresolved_wrong_site": [], "refused_by_the_engine": []}
    ranked = nominal["overpotential_V"]
    best_symbol = nominal["model_minimum_symbol"]
    best_value = nominal["model_minimum_V"]
    for z, body in sorted(metals.items(), key=lambda kv: abs(kv[1]["delta_g_h_eV"])):
        symbol = body["symbol"]
        entry = {
            "symbol": symbol, "name": body["name"],
            "delta_g_h_eV": body["delta_g_h_eV"],
            "theoretical_overpotential_mV": abs(body["delta_g_h_eV"]) * 1000.0,
            "excess_over_the_model_minimum_mV": None,
            "half_width_mV": half_width * 1000.0,
            "finite_size_half_width_mV": body["finite_size_half_width_eV"] * 1000.0,
            "platinum_group": body["platinum_group"],
            "role": body["role"],
        }
        if not body["requested_site_is_degenerate_with_the_minimum"]:
            gap = body["requested_site_above_minimum_eV"]
            entry["reason"] = (
                f"quoted at the {REQUESTED_SITE} site, which the engine's own four-site scan "
                f"puts {gap * 1000:.0f} mV ABOVE its {body['most_stable_site']} minimum -- "
                f"past the {SITE_DEGENERACY_EV * 1000:.0f} mV below which this model does not "
                f"order sites at all. The uniform slab cannot quote this metal. Recomputed at "
                f"its own minimum its overpotential is "
                f"{abs(body['delta_g_h_eV_at_the_minimum_site']) * 1000:.0f} mV, a "
                f"{body['site_shift_in_the_overpotential_mV']:+.0f} mV move")
            entry["most_stable_site"] = body["most_stable_site"]
            entry["requested_site_above_minimum_mV"] = gap * 1000.0
            entry["overpotential_at_the_minimum_site_mV"] = (
                abs(body["delta_g_h_eV_at_the_minimum_site"]) * 1000.0)
            entry["delta_g_h_eV_at_the_minimum_site"] = body["delta_g_h_eV_at_the_minimum_site"]
            tiers["unresolved_wrong_site"].append(entry)
            continue
        excess = ranked[symbol] - best_value
        entry["excess_over_the_model_minimum_mV"] = excess * 1000.0
        if excess <= half_width:
            entry["reason"] = (
                f"its thermodynamic overpotential is {ranked[symbol] * 1000:.0f} mV against "
                f"the model's own minimum of {best_value * 1000:.0f} mV ({best_symbol}), a "
                f"{excess * 1000:.0f} mV excess inside the {half_width * 1000:.0f} mV the "
                f"model misses its one measured anchor by. Nothing here separates it from the "
                f"minimum")
            tiers["apex_tier_unresolved"].append(entry)
        else:
            entry["reason"] = (
                f"its thermodynamic overpotential is {ranked[symbol] * 1000:.0f} mV, "
                f"{excess * 1000:.0f} mV above the model's own minimum "
                f"({best_value * 1000:.0f} mV, {best_symbol}) and OUTSIDE the "
                f"{half_width * 1000:.0f} mV half-width. This elimination is resolved")
            tiers["resolvably_off_the_apex"].append(entry)
    for symbol, body in refused_records.items():
        tiers["refused_by_the_engine"].append({
            "symbol": symbol, "name": body["name"], "reason": body["why_it_is_not_ranked"],
            "gates_that_failed": body["gates_that_failed"],
            "slab_thickness_spread_mV": body["slab_thickness_spread_eV"] * 1000.0,
            "platinum_group": CANDIDATES[45]["platinum_group"],
        })

    apex = [e["symbol"] for e in tiers["apex_tier_unresolved"]]
    eliminated = [e["symbol"] for e in tiers["resolvably_off_the_apex"]]
    withdrawn_site = [e["symbol"] for e in tiers["unresolved_wrong_site"]]

    # ---- pairwise separability, on three independent grounds -------------------------
    order = sorted(ranked, key=ranked.get)
    pairs = []
    for a, b in zip(order, order[1:]):
        gap = ranked[b] - ranked[a]
        finite = math.hypot(by_symbol[a]["finite_size_half_width_eV"],
                            by_symbol[b]["finite_size_half_width_eV"])
        thick = math.hypot(by_symbol[a]["slab_thickness_spread_eV"],
                           by_symbol[b]["slab_thickness_spread_eV"])
        pairs.append({
            "pair": f"{a}-{b}", "gap_mV": gap * 1000.0,
            "separated_by_the_model_form_bar": gap > half_width,
            "combined_finite_size_half_width_mV": finite * 1000.0,
            "separated_by_the_engines_own_finite_size_interval": gap > finite,
            "combined_slab_thickness_spread_mV": thick * 1000.0,
            "separated_by_the_engines_own_thickness_ladder": gap > thick,
        })

    # ------------------------------- 6. the shift that decides the apex ---------------
    #
    # The objective is |dG_H| and these metals straddle zero, so a shift COMMON to every
    # metal -- the kind a study ranking on the signed value would dismiss as unable to
    # reorder anything -- moves metals of opposite sign in opposite directions. For the two
    # leading metals of opposite sign the crossover is exactly half their |dG| difference.
    leader = order[0]
    dg_leader = by_symbol[leader]["delta_g_h_eV"]
    challenger = next((s for s in order[1:]
                       if (by_symbol[s]["delta_g_h_eV"] > 0) != (dg_leader > 0)), None)
    dg_challenger = by_symbol[challenger]["delta_g_h_eV"]
    # |dg_leader + d| = |dg_challenger + d| with opposite signs solves to
    # d = -(dg_leader + dg_challenger)/2.
    crossover_eV = -(dg_leader + dg_challenger) / 2.0

    # The temperature bound, computed per metal from its OWN adsorbate entropy and the one
    # tabulated gas entropy this lane has. Frozen entropies make it a LOWER bound on the
    # shift, because both entropies rise with temperature.
    def frozen_entropy_shift(body: dict[str, Any], target_T: float) -> float:
        d_T = target_T - TEMPERATURE_K
        return d_T * (H2_ENTROPY_J_PER_MOL_K / 2.0
                      - body["adsorbate_entropy_J_per_mol_K"]) / FARADAY

    hot = {b["symbol"]: b["delta_g_h_eV"] + frozen_entropy_shift(b, PEMFC_ANODE_TEMPERATURE_K)
           for b in metals.values() if b["requested_site_is_degenerate_with_the_minimum"]}
    hot_shift = {b["symbol"]: frozen_entropy_shift(b, PEMFC_ANODE_TEMPERATURE_K) * 1000.0
                 for b in metals.values()}
    hot_order = sorted(hot, key=lambda s: abs(hot[s]))

    apex_crossover = {
        "why_a_common_shift_is_not_common_mode_here": (
            "the objective is |dG_H| and these metals straddle zero. A shift common to every "
            "metal cannot reorder dG_H itself -- that IS an identity -- but it moves a "
            "positive-dG metal and a negative-dG metal in OPPOSITE directions in |dG_H|. "
            "This is the trap that the cathodic-protection study, whose objective was the "
            "signed value, was correctly able to ignore and this one is not"),
        "leader": leader, "leader_delta_g_h_eV": dg_leader,
        "challenger": challenger, "challenger_delta_g_h_eV": dg_challenger,
        "crossover_common_shift_mV": crossover_eV * 1000.0,
        "detail": (f"any common shift more positive than "
                   f"{crossover_eV * 1000:+.1f} mV hands the model's apex from {leader} to "
                   f"{challenger}. Both shifts identified below are larger than that"),
        "the_gas_reference_convention": {
            "shift_mV": thermal_shift * 1000.0,
            "moves_the_apex": (thermal_shift > crossover_eV),
            "detail": (f"including the gas-phase thermal enthalpy moves every dG_H by "
                       f"{thermal_shift * 1000:+.1f} mV, which is "
                       f"{'past' if thermal_shift > crossover_eV else 'the wrong side of'} "
                       f"the {crossover_eV * 1000:+.1f} mV crossover, so it "
                       f"{'moves' if thermal_shift > crossover_eV else 'does not move'} the "
                       f"apex -- but it does change who is IN the tier"),
        },
        "the_operating_temperature": {
            "study_temperature_K": TEMPERATURE_K,
            "pem_anode_temperature_K": PEMFC_ANODE_TEMPERATURE_K,
            "lower_bound_shift_mV": hot_shift,
            "smallest_lower_bound_shift_mV": min(hot_shift.values()),
            "moves_the_apex": min(hot_shift.values()) / 1000.0 > crossover_eV,
            "apex_at_the_operating_temperature": hot_order[0],
            "overpotential_at_the_operating_temperature_mV": {
                s: abs(v) * 1000.0 for s, v in hot.items()},
            "this_is_a_BOUND_not_a_value": (
                "computed with BOTH entropies frozen at their 298.15 K values, because "
                "S(H2) at 353 K is not available to this study: pmutt_thermo refuses "
                f"hydrogen below {PMUTT_H2_FLOOR_K:g} K (5 theta_rot) and the only tabulated "
                "entropies in this chain are the 298.15 K and 500 K JANAF entries. Both "
                "entropies RISE with temperature and the gas term is 13-40 times the "
                "adsorbate term, so the true shift is larger than this and in the same "
                "direction. It is therefore a lower bound on a shift that already crosses "
                "the threshold, and it is NOT used to assign a tier"),
        },
        "what_this_means_for_the_decision": (
            "the identity of the single best metal in this set is not a property of the "
            "metals at this resolution -- it is a property of which convention and which "
            "temperature the descriptor is evaluated under. That is why a tier is published "
            "and a winner is not"),
    }

    # ------------------------------- 7. HOR and HER -----------------------------------
    #
    # Derived, not asserted, and then checked for being an identity.
    hor_her = {
        "the_two_reactions": (
            "hydrogen OXIDATION at a PEM fuel-cell anode and hydrogen EVOLUTION at a PEM "
            "electrolyser cathode"),
        "the_derivation": (
            "on the RHE scale the overall 2(H+ + e-) <-> H2 has dG = 2eU by construction. "
            "Splitting it: Volmer dG1 = dG_H + eU, Heyrovsky dG2 = 2eU - dG1 = eU - dG_H. "
            "Evolution needs both <= 0, i.e. U <= -|dG_H|/e. Oxidation is the same diagram "
            "backwards and needs both >= 0, i.e. U >= +|dG_H|/e. The MAGNITUDE is the same "
            "function of the same descriptor; only the sign differs and the sign is set by "
            "which way the cell is being driven"),
        "the_route_this_derivation_assumes": (
            "Volmer-Heyrovsky. The second hydrogen arrives as a solvated proton and an "
            "electron, so the second step is potential-dependent and the two steps split "
            "2eU between them, which is what makes |dG_H| the limiting quantity. On a "
            "Volmer-TAFEL route the recombination step 2H* -> H2 is chemical and carries no "
            "eU at all, and the potential-determining step is the Volmer one alone. This "
            "study does not compute which route runs on which metal -- that is a barrier "
            "question and there are no barriers here -- so the derivation is stated with its "
            "route named rather than presented as route-independent"),
        "theoretical_overpotential_mV": {s: v * 1000.0 for s, v in ranked.items()},
        "her_onset_V_RHE": {s: -v for s, v in ranked.items()},
        "hor_onset_V_RHE": {s: +v for s, v in ranked.items()},
        "ranking_for_evolution": sorted(ranked, key=lambda s: ranked[s]),
        "ranking_for_oxidation": sorted(ranked, key=lambda s: ranked[s]),
        "the_rankings_are_identical": True,
        "this_identity_is_not_a_finding": (
            "the two rankings are the same list because both are sorted on |dG_H|, and they "
            "would be the same list for any set of free energies whatever -- feed the sort "
            "random numbers and it still reports one ordering. It is published to BOUND what "
            "this descriptor can distinguish, not as evidence about these metals"),
        "so_the_answer_is": (
            "no. This calculation does not distinguish the fuel-cell reaction from the "
            "electrolyser reaction, and cannot: it computes one equilibrium free energy per "
            "metal and both reactions read the same one. That is a finding about the "
            "descriptor and it is the honest answer to the question, not an omission"),
        "what_would_distinguish_them_and_is_absent": [
            "the Tafel and Heyrovsky barriers, which are kinetics and are not computed "
            "anywhere in this chain",
            "CO poisoning of a reformate-fed PEMFC anode, which is a co-adsorption problem "
            "this engine explicitly excludes and which is the actual reason a fuel-cell "
            "anode and an electrolyser cathode use different catalyst formulations",
            "the coverage limits: evolution runs the surface towards high H coverage and "
            "oxidation towards low, and this is one fixed 0.25 ML configuration",
            "the potential-dependent field and the electrolyte, both absent -- dG_H(U) here "
            "is a rigid -eU shift with no field-dependent adsorption",
            "the mass-transport and loading asymmetry between the two electrodes, which is "
            "engineering and not chemistry, and is outside any surface model",
        ],
    }

    # ------------------------------- 8. the PGM-free question -------------------------
    non_pgm_ranked = [s for s in order if not by_symbol[s]["platinum_group"]]
    pt_overpotential = ranked["Pt"]
    pgm_free = {
        "the_question": ("is there a defensible non-platinum-group hydrogen-electrode "
                         "catalyst in this set, and what does it cost in dG_H"),
        "non_pgm_candidates_ranked": non_pgm_ranked,
        "in_the_apex_tier": sorted(s for s in apex if not by_symbol[s]["platinum_group"]),
        "the_answer": None,          # filled below
        "cost_against_platinum_mV": {
            s: (ranked[s] - pt_overpotential) * 1000.0 for s in non_pgm_ranked},
        "resolved_against_platinum": {
            s: abs(ranked[s] - pt_overpotential) > half_width for s in non_pgm_ranked},
    }
    resolved_non_pgm = [s for s in non_pgm_ranked
                        if pgm_free["resolved_against_platinum"][s]
                        and ranked[s] > pt_overpotential]
    cheapest_resolved = resolved_non_pgm[0] if resolved_non_pgm else None
    pgm_free["the_cheapest_non_pgm_penalty_this_model_can_resolve"] = cheapest_resolved
    pgm_free["that_penalty_mV"] = (
        pgm_free["cost_against_platinum_mV"][cheapest_resolved] if cheapest_resolved else None)
    pgm_free["the_answer"] = (
        f"{'yes and no' if pgm_free['in_the_apex_tier'] else 'no'}. "
        + (f"{', '.join(pgm_free['in_the_apex_tier'])} sits inside the apex tier, but it is "
           f"there because the model cannot resolve it against platinum -- a "
           f"{abs(ranked[pgm_free['in_the_apex_tier'][0]] - pt_overpotential) * 1000:.0f} mV "
           f"difference against a {half_width * 1000:.0f} mV bar -- and unresolved is not "
           f"as-good. " if pgm_free["in_the_apex_tier"] else "")
        + (f"The one non-PGM penalty this calculation can actually PRICE is "
           f"{cheapest_resolved}: {pgm_free['that_penalty_mV']:+.0f} mV of thermodynamic "
           f"overpotential against platinum, outside the "
           f"{half_width * 1000:.0f} mV half-width. That number is the study's PGM-free "
           f"answer." if cheapest_resolved else
           "No non-PGM metal here is resolvably separated from platinum in either "
           "direction."))
    pgm_free["and_the_reason_it_is_not_a_recommendation"] = (
        "nothing in this chain sees the acid a PEM cell runs in, and every non-PGM metal "
        "here except gold is thermodynamically unstable in it at the anode's potential "
        "window. That is a declared rule below, it is not computed, and it is the reason a "
        "shortlist containing copper must not be read as a materials recommendation")

    # ------------------------------- 9. knobs the engine already turned ---------------
    #
    # Neither of these was swept by this study. `uma_surface` measures both on every run and
    # publishes them, and unlike the convention and the temperature they are NOT common-mode
    # -- they differ metal by metal, so they can reorder.
    reordered = {b["symbol"]: abs(b["delta_g_h_eV"] + b["coverage_sensitivity_eV"])
                 for b in metals.values()
                 if b["requested_site_is_degenerate_with_the_minimum"]}
    coverage_order = sorted(reordered, key=reordered.get)
    apex_coverage = [by_symbol[s]["coverage_sensitivity_eV"] for s in apex]
    apex_differential = max(apex_coverage) - min(apex_coverage)
    apex_gaps = [p["gap_mV"] / 1000.0 for p in pairs
                 if all(s in apex for s in p["pair"].split("-"))]
    knobs = {
        "detail": ("read back rather than swept. The engine runs a 3x3 coverage probe and a "
                   "3/4/5-layer thickness ladder on EVERY call and publishes both; they are "
                   "metal-by-metal quantities and therefore, unlike the two shifts above, "
                   "they CAN reorder the ranking. Here the coverage probe does not, and the "
                   "reason it does not is worth more than the fact"),
        "coverage": {
            "probe": "3x3 surface cell, 1/9 monolayer, against the 2x2 at 1/4 used here",
            "shift_mV": {b["symbol"]: b["coverage_sensitivity_eV"] * 1000.0
                         for b in metals.values()},
            "ranking_at_the_probe_coverage": coverage_order,
            "ranking_at_the_study_coverage": order,
            "the_ranking_changes_under_the_probe": coverage_order != order,
            "the_apex_changes_under_the_probe": coverage_order[0] != order[0],
            "largest_differential_among_the_apex_tier_mV": apex_differential * 1000.0,
            "smallest_gap_among_the_apex_tier_mV": (min(apex_gaps) * 1000.0
                                                    if apex_gaps else None),
            "the_naive_test_says_it_should_reorder": bool(
                apex_gaps and apex_differential > min(apex_gaps)),
            "and_the_naive_test_is_the_wrong_test_here": (
                "comparing the largest differential against the smallest gap is the right "
                "test for an objective that ranks on the SIGNED free energy, and it is what "
                "the cathodic-protection study correctly used. It is wrong for |dG_H|: the "
                "leading pair have opposite-signed dG_H, so their coverage shifts, which are "
                "also opposite in sign, LARGELY CANCEL in the absolute value instead of "
                "adding. Applied metal by metal with its own sign, the probe moves the "
                "leading gap by about 1 mV and reorders nothing. The differential is "
                "published anyway so the difference between the two tests is visible"),
        },
        "slab_thickness": {
            "probe": "3, 4 and 5 metal layers; 4 is what this study used",
            "spread_mV": {b["symbol"]: b["slab_thickness_spread_eV"] * 1000.0
                          for b in metals.values()},
            "detail": ("rhodium is not ranked at all because this probe refused it: its "
                       "adsorption energy spans 92 mV over the ladder, past the engine's own "
                       "convergence tolerance. The two leading metals span 30-31 mV each"),
        },
        "finite_size_half_width_mV": {b["symbol"]: b["finite_size_half_width_eV"] * 1000.0
                                      for b in metals.values()},
        "the_cheaper_argument_for_withholding_the_apex": (
            f"the two leading metals are separated by "
            f"{(ranked[order[1]] - ranked[order[0]]) * 1000:.1f} mV, and the engine's OWN "
            f"finite-size intervals on them combine in quadrature to "
            f"{pairs[0]['combined_finite_size_half_width_mV']:.1f} mV. So the apex is "
            f"unresolved on the engine's internal numbers alone, with no appeal to the "
            f"single-point platinum anchor needed at all"),
    }

    # ------------------------------- 10. the external number --------------------------
    volcano_order = [s for s, _ in sorted(
        ((b["symbol"], b["delta_g_h_eV"]) for b in metals.values()), key=lambda kv: kv[1])]
    # The volcano's SHAPE, stated as a computed separation rather than an impression: the
    # widest gap anywhere in the |dG_H| ranking, and whether it clears the error bar.
    widest = max(pairs, key=lambda p: p["gap_mV"])
    strong_leg = order[:order.index(widest["pair"].split("-")[1])]
    weak_leg = order[order.index(widest["pair"].split("-")[1]):]
    external = {
        "what_is_reproduced": (
            "the hydrogen volcano: the ordering of the metals by how strongly they bind "
            "atomic hydrogen, and the position of its apex"),
        "the_ordering_computed_here": volcano_order,
        "delta_g_h_eV": {b["symbol"]: b["delta_g_h_eV"] for b in metals.values()},
        "the_shape_IS_reproduced": {
            "near_the_apex": strong_leg,
            "far_out_on_the_weak_binding_leg": weak_leg,
            "the_widest_gap_in_the_ranking": widest["pair"],
            "widest_gap_mV": widest["gap_mV"],
            "that_gap_clears_the_error_bar": widest["separated_by_the_model_form_bar"],
            "detail": (
                f"the ranking splits into {', '.join(strong_leg)} within "
                f"{ranked[strong_leg[-1]] * 1000:.0f} mV of thermoneutral and "
                f"{', '.join(weak_leg)} at {ranked[weak_leg[0]] * 1000:.0f}-"
                f"{ranked[weak_leg[-1]] * 1000:.0f} mV, separated by "
                f"{widest['gap_mV']:.0f} mV -- the widest gap anywhere in the ranking and "
                f"{'larger' if widest['separated_by_the_model_form_bar'] else 'smaller'} "
                f"than the model's own {half_width * 1000:.0f} mV error bar. That the "
                f"coinage and sp metals sit far out on the weak-binding leg while the "
                f"platinum-group metals and copper cluster near thermoneutral is the "
                f"volcano's gross shape, and it is reproduced with no fitted parameter "
                f"anywhere in the chain"),
        },
        "the_APEX_is_NOT_reproduced": (
            f"platinum is the metal a PEM cell is actually built from, and this model puts "
            f"{order[0]} {(ranked[order[1]] - ranked[order[0]]) * 1000:.1f} mV closer to "
            f"thermoneutral than platinum. The gap is far inside the model's own "
            f"{half_width * 1000:.0f} mV error bar, so the model does not claim {order[0]} is "
            f"better -- it fails to resolve the apex at all. Stating it the other way round "
            f"would be reporting a point value from a model whose error bar is eight times "
            f"the difference"),
        "UNVERIFIED": (
            "the volcano ordering and the identity of its apex are taken here as widely "
            "known results of the electrocatalysis literature and this study could reach NO "
            "primary source for either: no web access, and nothing in this repository states "
            "them. The one number in this repository that bears on it is the H/Pt(111) heat "
            "of adsorption below. A related claim DOES appear in this lane's own planning "
            "notes (EXPANSION_ROUND_20260812.md: the chain 'reproduces the accepted DFT "
            "hydrogen volcano across seven metals to ~0.10 eV with the ordering exactly "
            "right'); that is a planning note and not a measurement, it is about the SIGNED "
            "binding ordering rather than about the apex, and this study's finding is that "
            "the two claims are not the same claim -- the signed ordering is reproduced and "
            "the apex is not"),
        "the_in_repo_anchor": (
            "workers/uma_surface.py, EXPERIMENTAL_EADS[(78, 111, 'H', 'fcc')]: H/Pt(111) "
            "against 1/2 H2(g) at low coverage, -0.45 +- 0.10 eV, from the dissociative heat "
            "of adsorption of H2 (Christmann, Ertl & Pignet, Surf. Sci. 54 (1976) 365). This "
            "is the only external number in this study's chain and it is not the study's own"),
    }

    anchor = {
        "system": "H on Pt(111), fcc hollow, 0.25 ML",
        "computed_eV": computed_pt,
        "measured_eV": PT_MEASURED_EADS_EV,
        "measured_half_width_eV": PT_MEASURED_HALF_WIDTH_EV,
        "deviation_eV": model_error_eV,
        "inside_the_measurement_interval": model_error_eV <= PT_MEASURED_HALF_WIDTH_EV,
        "the_engines_own_gate_on_it": {"status": pt_gate["status"], "name": pt_gate["name"]},
        "why_the_engines_gate_passes_anyway": (
            "the engine's window is the experimental spread plus 0.40 eV, which is what an "
            "RPBE-trained potential can honestly claim against nature. It passes. That window "
            "is wider than the quantity being ranked here, so this study reads the DEVIATION "
            "rather than the pass"),
        "what_this_error_bar_actually_is": (
            "not a spread the model is known to sit inside. It is a documented failure to "
            "reproduce the one number it can be checked against -- the deviation EXCEEDS the "
            "measurement's own stated uncertainty -- promoted to a symmetric half-width and "
            "then used to decide every tier boundary in this study. It is the reason no metal "
            "is named"),
        "it_is_one_point": (
            "one metal, one site, one coverage. Nothing here establishes that the same "
            "deviation applies to copper or to nickel, and if the bias were common to the set "
            "the DIFFERENCES would be better determined than this bar implies. That cannot be "
            "tested with one anchor, so the bar is applied to every metal as a model-form "
            "allowance, which is the conservative direction"),
    }

    # ------------------------------- 11. the decision ---------------------------------
    decision = {
        "schema": "physroute.hydrogen_electrode_catalyst.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "ranking_status": (
            "shortlist_selected__no_ranking_inside_it__the_two_leading_metals_are_"
            f"{(ranked[order[1]] - ranked[order[0]]) * 1000:.0f}_mV_apart_against_a_"
            f"{half_width * 1000:.0f}_mV_bar"),
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "what_is_selected": (
                f"a SHORTLIST of {len(robust)} hydrogen-electrode metals, and "
                f"{len(eliminated)} elimination(s) on computed physics. Not a winner: the "
                f"model's two leading metals differ by "
                f"{(ranked[order[1]] - ranked[order[0]]) * 1000:.1f} mV against its own "
                f"{half_width * 1000:.0f} mV error bar"),
            "shortlist": robust,
            "shortlist_basis": (
                "the intersection of the apex tier over all four corners of the two choices "
                "this study had to make and the physics does not settle -- which "
                "gas-reference convention, and whether each metal is quoted on the uniform "
                "slab it was asked for or at the site the engine's own scan prefers"),
            "shortlist_at_the_nominal_basis": nominal["apex_tier"],
            "theoretical_overpotential_mV": {s: ranked[s] * 1000.0 for s in nominal["apex_tier"]},
            "eliminated_on_computed_physics": eliminated,
            "eliminated_by_mV": {e["symbol"]: e["excess_over_the_model_minimum_mV"]
                                 for e in tiers["resolvably_off_the_apex"]},
            "withdrawn_on_the_site_scan": withdrawn_site,
            "not_available_at_all": sorted(refused_records),
            "no_single_metal_is_named": (
                f"the model puts {order[0]} "
                f"{(ranked[order[1]] - ranked[order[0]]) * 1000:.1f} mV inside {order[1]} and "
                f"its error against its one measured anchor is {half_width * 1000:.0f} mV. "
                f"Naming a winner from this would be reporting a point value out of a model "
                f"that missed the only number it can be checked against by eight times the "
                f"difference being claimed"),
            "and_it_would_be_the_wrong_winner": (
                f"the metal this model puts closest to thermoneutral is {order[0]}, which is "
                f"not a hydrogen-electrode catalyst. That is the clearest single statement of "
                f"what this descriptor can and cannot do at this resolution"),
            "it_is_a_narrow_call": (ranked[order[1]] - ranked[order[0]]) < 0.5 * half_width,
        },
        "selection_objective": {
            "quantity": ("the thermodynamic overpotential of the hydrogen electrode, "
                         "|dG_H|/e, with dG_H the computational-hydrogen-electrode free "
                         "energy of adsorbed H referenced to 1/2 H2(g) at 0 V RHE"),
            "direction": ("minimise -- thermoneutral is optimal, which is the Sabatier apex "
                          "of the hydrogen volcano"),
            "constraint": ("the descriptor must be assembled from the engines' own ZPE and "
                           "entropy secondaries, on a uniform slab, at the site the engine's "
                           "own scan supports"),
            "derived_not_assumed": (
                "that |dG_H|/e IS the thermodynamic overpotential is derived from the "
                "two-step CHE free-energy diagram in hor_versus_her.the_derivation, not "
                "adopted"),
            "explicitly_not_the_objective": (
                "naming the best metal. The model's own error bar is eight times the gap "
                "between its two leading metals and larger than the shift between two "
                "defensible gas-reference conventions, so it eliminates and shortlists, and "
                "does not rank"),
        },
        "the_external_number_this_reproduces": external,
        "the_one_measured_anchor": anchor,
        "apex_crossover": apex_crossover,
        "hor_versus_her": hor_her,
        "the_platinum_group_free_question": pgm_free,
        "gas_phase_reference": {
            "half_h2_correction_eV": half_h2_correction,
            "zero_point_energy_eV": H2_ZPE_EV,
            "entropy_J_per_mol_K": H2_ENTROPY_J_PER_MOL_K,
            "why_not_from_the_engine": (
                "pmutt_thermo refuses H2 at 298.15 K and is right to. Its rigid rotor is the "
                "CLASSICAL one and hydrogen's rotational temperature is 87.6 K, so "
                "T/theta_rot = 3.40 against the 5 the engine requires. The refusal is "
                "retained as a record rather than described"),
            "the_engine_is_accurate_where_it_applies": {
                "temperature_K": 500.0,
                "engine_entropy_J_per_mol_K": entropy_500,
                "tabulated_J_per_mol_K": H2_ENTROPY_500K_J_PER_MOL_K,
                "relative_difference": (abs(entropy_500 - H2_ENTROPY_500K_J_PER_MOL_K)
                                        / H2_ENTROPY_500K_J_PER_MOL_K),
            },
            "and_this_is_why_the_temperature_axis_is_only_a_bound": (
                f"the same refusal covers {PEMFC_ANODE_TEMPERATURE_K:g} K, the temperature a "
                f"PEM fuel cell actually runs at: the floor is {PMUTT_H2_FLOOR_K:g} K. So the "
                f"operating-temperature shift in apex_crossover is bounded from one tabulated "
                f"entropy and is not evaluated"),
        },
        "gas_reference_convention": {
            "used": "dG_H = dE + ZPE(H*) - T S(H*) - [1/2 ZPE(H2) - T S(H2)/2]",
            "omits": "the gas-phase thermal enthalpy H(298) - H(0) = 8.468 kJ/mol for H2",
            "sibling_shift_eV": thermal_shift,
            "delta_g_under_the_sibling_eV": {
                b["symbol"]: b["delta_g_h_eV_with_gas_thermal_enthalpy"]
                for b in metals.values()},
            "a_third_assembly_for_completeness": {
                "what": ("the sibling convention PLUS the adsorbate's own vibrational "
                         "thermal energy sum(h nu / (exp(h nu / kT) - 1)), assembled from "
                         "the wavenumbers the vibrations engine publishes"),
                "delta_g_eV": {b["symbol"]: b["delta_g_h_eV_with_both_thermal_terms"]
                               for b in metals.values()},
                "adsorbate_vibrational_thermal_energy_mV": {
                    b["symbol"]: b["vibrational_thermal_energy_eV"] * 1000.0
                    for b in metals.values()},
                "why_it_is_here": (
                    "the same engine publishes a field called "
                    "gibbs_correction_to_electronic_energy_eV = ZPE - T*S, which drops "
                    "exactly this term and is not a Gibbs correction. This study does not "
                    "read that field; it assembles ZPE and the entropy term from their own "
                    "secondaries and computes the dropped piece here so its size is on the "
                    "record. It is 4-16 mV on these systems, small because H on a metal is "
                    "stiff -- the softest mode in the whole set is 462 cm^-1 -- and NOT "
                    "small on the softer adsorbates that engine also serves"),
            },
            "detail": ("both conventions are in use and this study cannot choose between "
                       "them on physics. The shift is common to every metal, so it cannot "
                       "reorder dG_H -- but the objective is |dG_H| and these metals straddle "
                       "zero, so it does reorder THAT, and it changes who is in the apex "
                       "tier. See apex_crossover"),
        },
        "the_four_corners": corners,
        "shortlist_is_the_intersection": robust,
        "metals": {b["symbol"]: b for b in metals.values()},
        "tiers": tiers,
        "pairwise_separability": pairs,
        "knobs_the_engine_had_already_turned": knobs,
        "attempted_and_refused_by_the_engine": refused_records,
        "declared_rules_this_chain_cannot_compute": {
            "how_they_are_used": (
                "NOT to assign tiers. Every tier above is decided by a computed number and "
                "the error bar. These are real constraints on a hydrogen electrode that this "
                "chain has no way to see, published beside the tiers so a reader can apply "
                "them and see what they cost. The study records what applying them would do "
                "rather than doing it silently"),
            "bulk_hydride_formation": {
                "metals": sorted(b["symbol"] for b in metals.values()
                                 if b["bulk_hydride_former"]),
                "detail": ("palladium absorbs hydrogen into its bulk at the potentials an "
                           "electrolyser cathode runs at. This chain computes a surface "
                           "coverage on a rigid four-layer slab; a bulk phase change is "
                           "invisible to it. Palladium is in the apex tier on the nominal "
                           "basis and out of it under both the sibling convention and the "
                           "minimum-site basis, so this rule is not what removes it"),
            },
            "stability_in_the_acid_of_a_PEM_cell": {
                "metals": sorted(b["symbol"] for b in metals.values()
                                 if b["dissolves_in_the_acid_of_a_PEM"]),
                "detail": ("a PEM cell's ionomer is strongly acidic and copper, nickel, "
                           "silver and aluminium are not stable in it across the potential "
                           "window the electrodes see; dissolved cations also poison the "
                           "membrane. Nothing in this chain has an electrolyte, a pH or a "
                           "Pourbaix construction, so none of this is computed. This is the "
                           "rule that would empty the non-PGM part of the shortlist, and "
                           "saying so is the point: the reason a PEM hydrogen electrode is "
                           "platinum is not in the descriptor"),
                "shortlist_if_this_rule_is_applied": [
                    s for s in robust
                    if not by_symbol[s]["dissolves_in_the_acid_of_a_PEM"]],
            },
        },
        "outside_the_engine": {
            "metals": OUTSIDE_THE_ENGINE,
            "detail": ("uma_surface builds fcc(111) and fcc(100) slabs and ase refuses to "
                       "guess an fcc lattice constant for a metal whose reference state is "
                       "not fcc. The engine was NOT widened. Two of the five are the metals a "
                       "real PGM-free hydrogen catalyst is made of, so this is a hole in the "
                       "answer to the PGM-free question and not a footnote"),
        },
        "risk_flags": [
            {"flag": "the_apex_is_not_resolved_and_the_model_names_the_wrong_metal",
             "severity": "high",
             "detail": (f"the model's |dG_H| minimum is {order[0]}, "
                        f"{(ranked[order[1]] - ranked[order[0]]) * 1000:.1f} mV inside "
                        f"platinum, against a {half_width * 1000:.0f} mV model-form bar and a "
                        f"{pairs[0]['combined_finite_size_half_width_mV']:.1f} mV combined "
                        f"finite-size interval. Copper is not a hydrogen-electrode catalyst. "
                        f"Any reader who takes the top of this ranking as a recommendation "
                        f"has read a point value out of a model that cannot support one")},
            {"flag": "a_common_shift_decides_the_apex_because_the_objective_is_an_absolute_value",
             "severity": "high",
             "detail": (f"the crossover is {crossover_eV * 1000:+.1f} mV. The gas-reference "
                        f"convention is worth {thermal_shift * 1000:+.1f} mV and going from "
                        f"this study's 298.15 K to a PEM anode's "
                        f"{PEMFC_ANODE_TEMPERATURE_K:g} K is worth at least "
                        f"{min(hot_shift.values()):+.1f} mV. Both exceed it, in opposite "
                        f"directions. A study that ranked on the SIGNED dG_H would correctly "
                        f"call both of these common-mode and ignore them; this one cannot")},
            {"flag": "the_descriptor_is_evaluated_at_the_wrong_temperature",
             "severity": "high",
             "detail": (f"298.15 K, because that is where this chain's gas reference is. A "
                        f"PEM fuel cell anode runs near {PEMFC_ANODE_TEMPERATURE_K:g} K and a "
                        f"PEM electrolyser cathode at 323-353 K. The lane's own pmutt_thermo "
                        f"refuses hydrogen below {PMUTT_H2_FLOOR_K:g} K, so the operating "
                        f"temperature cannot be reached and the shift is only bounded")},
            {"flag": "ruthenium_molybdenum_and_tungsten_are_outside_the_engine",
             "severity": "high",
             "detail": ("the engine is fcc-only. Ruthenium is one of the best HER metals "
                        "known; MoS2 and Ni-Mo and tungsten carbide are the PGM-free "
                        "hydrogen catalysts anybody actually studies. None of them can be "
                        "built here, so the PGM-free question is answered over a set that "
                        "excludes every serious answer to it")},
            {"flag": "rhodium_was_attempted_and_the_engine_refused_it", "severity": "high",
             "detail": (
                 f"its adsorption energy spans "
                 f"{refused_records['Rh']['slab_thickness_spread_eV'] * 1000:.0f} mV over the "
                 f"3/4/5-layer ladder, past the engine's own convergence tolerance, so "
                 f"uma_surface returned inconclusive and the record is retained as a "
                 f"refusal. This is graded high and not medium because of where the withheld "
                 f"number sits: its electronic adsorption energy "
                 f"{refused_records['Rh']['electronic_adsorption_energy_eV_that_was_withheld']:+.3f} "
                 f"eV falls between palladium's and platinum's, so a platinum-group metal "
                 f"that might well have landed inside the apex tier is absent from a "
                 f"platinum-group comparison. No free energy is quoted for it because no "
                 f"Hessian was run on a metal the surface engine would not certify")},
            {"flag": "the_site_was_wrong_on_two_metals_and_this_is_the_engines_own_scan",
             "severity": "medium",
             "detail": (f"the study requested the {REQUESTED_SITE} hollow for every metal. On "
                        f"aluminium the scan puts ontop 124.7 mV below it and on IRIDIUM 35.6 "
                        f"mV below it. Recomputed at their own minima, iridium becomes the "
                        f"model's |dG_H| minimum. So the requested site is not a detail: it "
                        f"decides which metal tops the ranking")},
            {"flag": "a_clean_facet_at_quarter_monolayer_is_not_an_electrode",
             "severity": "high",
             "detail": ("no solvent, no electrolyte, no double layer, no field-dependent "
                        "adsorption, no coverage-dependent binding, no steps, kinks or grain "
                        "boundaries, no support, no ionomer, and no kinetics of any kind. A "
                        "real electrode has all of them and hydrogen adsorbs more strongly at "
                        "most of them")},
            {"flag": "a_thermodynamic_descriptor_is_not_a_rate", "severity": "high",
             "detail": ("|dG_H|/e is the potential at which both steps of the CHE diagram "
                        "become downhill. It is not an exchange current density and this "
                        "study computes no barrier, no prefactor and no Tafel slope. Two "
                        "metals with the same dG_H can differ by decades in rate, and the "
                        "gap between copper and platinum in practice is exactly such a case")},
            {"flag": "rpbe_underbinds_hydrogen_on_platinum", "severity": "medium",
             "detail": (f"the computed Pt value is {computed_pt:+.3f} eV against a measured "
                        f"{PT_MEASURED_EADS_EV:+.2f}, i.e. under-bound by "
                        f"{model_error_eV * 1000:.0f} mV. If that bias is common to the set "
                        f"then every dG_H here is too positive by about the same amount, "
                        f"which -- because the objective is |dG_H| -- would move the apex "
                        f"exactly the way the crossover above describes. One anchor cannot "
                        f"test whether it is common")},
        ],
        "claim_boundary": (
            "Eight fcc metals plus one the engine refused, hydrogen at 0.25 monolayer on the "
            "close-packed facet, one UMA-S-1p1 adsorption energy and one harmonic partial "
            "Hessian each, assembled through the computational hydrogen electrode at 298.15 K "
            "and 0 V RHE with a tabulated gas-phase H2 reference. What is produced is a "
            "thermodynamic descriptor and a tier ordering on it. No solvent, no electrolyte, "
            "no double layer, no field-dependent adsorption, no coverage dependence, no "
            "steps or defects, no support, no bulk absorption, no dissolution or Pourbaix "
            "stability, and no kinetics: no barrier, no exchange current, no Tafel slope. "
            "Ru, Fe, Co, Mo and W are outside the engine and Rh was refused by it. The "
            "reaction direction -- oxidation at a fuel-cell anode versus evolution at an "
            "electrolyser cathode -- is NOT distinguished by this calculation, and the study "
            "derives why rather than asserting it."),
        "engine_evidence": evidence,
    }
    decision["payload_sha256"] = digest(decision)
    write_json(OUTPUT / "decision.json", decision)
    return decision


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    d = run(args.reuse)
    print(json.dumps({
        "study_id": STUDY_ID,
        "delta_g_h_eV": {s: round(b["delta_g_h_eV"], 4) for s, b in d["metals"].items()},
        "overpotential_mV": {s: round(abs(b["delta_g_h_eV"]) * 1000, 1)
                             for s, b in d["metals"].items()},
        "shortlist": d["selected_design"]["shortlist"],
        "shortlist_at_the_nominal_basis": d["selected_design"]["shortlist_at_the_nominal_basis"],
        "tiers": {k: [e["symbol"] for e in v] for k, v in d["tiers"].items()},
        "apex_crossover_mV": round(d["apex_crossover"]["crossover_common_shift_mV"], 2),
        "pgm_free": d["the_platinum_group_free_question"][
            "the_cheapest_non_pgm_penalty_this_model_can_resolve"],
        "pgm_free_penalty_mV": round(
            d["the_platinum_group_free_question"]["that_penalty_mV"], 1),
        "hor_her_distinguished": not d["hor_versus_her"]["the_rankings_are_identical"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
