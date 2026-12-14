#!/usr/bin/env python3
"""How negative a cathodic-protection set-point a plated high-strength fastener will take.

THE DECISION
------------
Buried and submerged steel is held at a negative potential so it cannot corrode. Push that
potential too far negative and the same current that protects the steel starts reducing
water to hydrogen, the hydrogen enters the metal, and a high-strength fastener cracks
without warning. NACE SP0169 draws the two edges of that window empirically -- protect at
about -0.85 V against a copper/copper-sulfate electrode, and do not go past about -1.10 V on
high-strength steel. Which barrier finish you plate the fastener with moves the second edge,
because it is the finish's surface, not the steel's, that the hydrogen has to adsorb onto
first. This study computes where that edge falls for seven platable metals.

WHAT MAKES IT WORTH DOING
--------------------------
It is the one case in this lane with a real external number to hit that nobody put there.
The -1.10 V limit is a purely empirical industry criterion assembled from field failures. It
is reproduced here from surface thermodynamics -- an adsorption energy, a partial Hessian,
and a Langmuir isotherm -- with no fitted parameter anywhere in the chain.

WHAT THE MODEL SETTLES, AND THE MUCH SMALLER LIST THAN IT FIRST APPEARED
-------------------------------------------------------------------------
It settles three eliminations and selects one finish, and an earlier version of this study
claimed considerably more than that.

Copper, nickel and platinum are eliminated by hundreds of millivolts and those calls are
safe. Palladium is excluded by rule as a hydride former, and the rule is recorded as doing
no work: palladium fails on its computed score anyway, by 586 mV at the nominal, so the rule
is a statement of principle here rather than a decision.

Gold sits inside the model's own error bar of the limit, and silver clears it by only 7 mV.
An earlier version tiered on point values at pH 7, where it reported gold as eliminated and
silver and aluminium as survivors; that was the error bar being published and then ignored.
It is now applied, at a pH that is defensible.

Aluminium is worse than unresolved: it is quoted at a site the engine's own site scan says
is not the minimum. The scan is in every retained record, and on aluminium it puts ontop
124.7 meV below the fcc hollow the study requested -- eight times the 16 meV gap the study
says it cannot resolve. Recomputed at ontop, aluminium's ceiling moves 92 mV and it stops
surviving at all. So the metal an earlier version recommended by name is the one metal here
whose number cannot be quoted.

FOUR CONSTANTS THAT WOULD OTHERWISE DECIDE THE ANSWER
------------------------------------------------------
Two are swept as axes and two are read back out of the engine's own records, where they had
been sitting unread.

The first is the surface pH. Converting a computed potential on the RHE scale to the CSE
scale the standard is written against costs 59.16 mV per pH unit, and cathodic protection
raises the pH at the very surface it is protecting -- that is what the protecting current
does. At a bulk-neutral pH 7 silver's ceiling lands 9 mV from the empirical limit, which
reads as a triumph; at the pH 9-11 an actively protected surface actually sits at, it lands
120-240 mV below it. The agreement is real but it is an agreement at one pH.

The nominal is therefore taken at pH 9, inside the range a protected surface actually
occupies, and NOT at pH 7 where the headline agreement is prettiest. The tier is published at
every pH regardless, because it changes: over the fifteen corners of the two sweeps, one
gives no survivors, two give silver and aluminium, and twelve give gold as well.

The second is the coverage called "charging". Hydrogen embrittlement has no threshold
coverage; 1 % is a convention. Sweeping it from 0.1 % to 10 % moves every ceiling by 121 mV
-- but moves them ALL by the same amount, because the threshold enters as a common additive
term. So the ordering is exactly independent of it and the absolute comparison to -1.10 V is
not, which is the general shape of what a model like this can and cannot support.

The third and fourth are the site and the coverage, and both were already measured. The
engine scans all four adsorption sites on every run and publishes each energy; it also runs
a 3x3 coverage probe. Reading those back is what exposed the aluminium site problem, and it
also shows that the silver-aluminium coverage differential is 19.7 meV against a 16 meV gap
-- so at 1/9 monolayer the two swap order. A ranking that reverses under a knob the engine
had already turned is not a ranking.

THE GAS-PHASE REFERENCE, AND AN ENGINE THAT CORRECTLY REFUSES
--------------------------------------------------------------
The computational hydrogen electrode references adsorbed H to half a gas-phase H2. This
lane's own `pmutt_thermo` refuses to supply that entropy at 298 K, and it is right to:
hydrogen's rotational temperature is 87.6 K, so T/theta_rot = 3.40 and the classical rigid
rotor has not switched on yet. Both records are retained -- the refusal at 298 K and a
supported run at 500 K that reproduces the tabulated entropy to 0.25 % -- so the reader can
see that the engine is accurate where it applies and declines where it does not, rather than
seeing a number appear from nowhere.

The assembly here is the common one, dG = dE + dZPE - T dS, which omits the gas-phase
thermal enthalpy H(298) - H(0) = 8.468 kJ/mol. Including it -- also defensible, and used by
plenty of careful work -- shifts every free energy by -44 meV and every ceiling by the same
amount in the other direction, which is five times the pH-7 agreement this study used to
headline. Both are computed and both are published, because a 9 mV agreement that a sibling
convention moves by 44 mV is not an agreement worth headlining.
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


STUDY_ID = _cfg("STUDY_ID", "cathodic_protection_setpoint")

BOLTZMANN_EV_PER_K = _cfg("BOLTZMANN_EV_PER_K", 8.617333262e-5)
TEMPERATURE_K = _cfg("TEMPERATURE_K", 298.15)
FARADAY = _cfg("FARADAY", 96485.33212)

# --- the finishes ------------------------------------------------------------------
# Every fcc metal the surface engine will build that anyone actually plates a fastener with,
# plus the three that anchor the hydrogen volcano. Iron and zinc are NOT here and cannot be:
# the engine refuses both (they are not fcc at room temperature), which is a real hole and is
# recorded as one rather than filled by substitution.
FINISHES = _cfg("FINISHES", {
    13: {"symbol": "Al", "name": "aluminium",
         "plated_as": "ion-vapour-deposited aluminium, AMS 2427 -- the qualified cadmium "
                      "replacement on aerospace fasteners",
         "hydride_former": False},
    28: {"symbol": "Ni", "name": "nickel",
         "plated_as": "electroless and sulfamate nickel, a common underplate",
         "hydride_former": False},
    29: {"symbol": "Cu", "name": "copper",
         "plated_as": "copper strike, usually an underlayer rather than a finish",
         "hydride_former": False},
    46: {"symbol": "Pd", "name": "palladium",
         "plated_as": "palladium and palladium-nickel on connector hardware",
         "hydride_former": True},
    47: {"symbol": "Ag", "name": "silver",
         "plated_as": "silver plate on high-temperature and anti-galling fasteners, AMS 2410",
         "hydride_former": False},
    78: {"symbol": "Pt", "name": "platinum",
         "plated_as": "not a fastener finish; carried because it is the only metal here "
                      "with a measured hydrogen adsorption energy",
         "hydride_former": False},
    79: {"symbol": "Au", "name": "gold",
         "plated_as": "gold plate on connector and space-hardware fasteners, MIL-DTL-45204",
         "hydride_former": False},
})

# --- the electrochemistry ------------------------------------------------------------
# Cu/CuSO4 (saturated) against the standard hydrogen electrode. Reported between +0.314 and
# +0.318 V depending on temperature and saturation; the spread is carried as an uncertainty
# on every CSE number rather than hidden in the point value.
CSE_VS_SHE_V = _cfg("CSE_VS_SHE_V", 0.316)
CSE_VS_SHE_SPREAD_V = _cfg("CSE_VS_SHE_SPREAD_V", 0.002)
# NACE SP0169. The protection criterion, and the over-protection caution for high-strength
# steel that this study is trying to reproduce.
NACE_PROTECTION_V_CSE = _cfg("NACE_PROTECTION_V_CSE", -0.850)
NACE_OVERPROTECTION_LIMIT_V_CSE = _cfg("NACE_OVERPROTECTION_LIMIT_V_CSE", -1.100)

# --- the two swept constants ---------------------------------------------------------
# 8.1 was a bisection probe left over from moving the nominal off 7.0; it produced the
# same survivor set as 8.0 at every threshold and is dropped.
SURFACE_PH = _cfg("SURFACE_PH", [7.0, 8.0, 9.0, 10.0, 11.0])
# Inside the range an ACTIVELY PROTECTED surface occupies, not the bulk-neutral value. The
# protecting current makes hydroxide at the surface; pH 7 is the one point in this sweep that
# cathodic protection guarantees is wrong, and it is also where the headline agreement looks
# best, which is why it is not the nominal.
NOMINAL_PH = _cfg("NOMINAL_PH", 9.0)
BULK_NEUTRAL_PH = _cfg("BULK_NEUTRAL_PH", 7.0)                # carried only for contrast
COVERAGE_THRESHOLDS = _cfg("COVERAGE_THRESHOLDS", [1.0e-3, 1.0e-2, 1.0e-1])
NOMINAL_COVERAGE = _cfg("NOMINAL_COVERAGE", 1.0e-2)

# --- the gas-phase half-H2 reference at 298.15 K --------------------------------------
# Not from a solver. `pmutt_thermo` refuses H2 at this temperature for a correct reason and
# the refusal is retained as evidence; these are the tabulated values, and the engine
# reproduces the 500 K entry of the same table to 0.25 % where its approximation does hold.
H2_ZPE_EV = _cfg("H2_ZPE_EV", 0.2728)                   # 1/2 h nu, nu = 4401.21 cm^-1
H2_ENTROPY_J_PER_MOL_K = _cfg("H2_ENTROPY_J_PER_MOL_K", 130.680)     # JANAF, 298.15 K, 1 bar
H2_ENTROPY_500K_J_PER_MOL_K = _cfg("H2_ENTROPY_500K_J_PER_MOL_K", 145.737)
# H(298.15) - H(0) for H2, JANAF. The common CHE assembly dG = dE + dZPE - T dS omits this;
# including it is equally defensible and shifts every free energy by half of it. Both are
# computed so the reader can see how much of any agreement is convention.
H2_THERMAL_ENTHALPY_J_PER_MOL = _cfg("H2_THERMAL_ENTHALPY_J_PER_MOL", 8468.0)

# The engine's own site-degeneracy threshold. Below this a site preference is not a result.
SITE_DEGENERACY_EV = _cfg("SITE_DEGENERACY_EV", 0.02)
SITE_NAMES = _cfg("SITE_NAMES", ("ontop", "bridge", "fcc", "hcp"))   # index == site_code on (111)

# --- the one measured anchor ----------------------------------------------------------
PT_MEASURED_EADS_EV = _cfg("PT_MEASURED_EADS_EV", -0.45)
PT_MEASURED_HALF_WIDTH_EV = _cfg("PT_MEASURED_HALF_WIDTH_EV", 0.10)

# --- fixed surface construction, shared by both engines --------------------------------
SLAB = _cfg("SLAB", {"facet_code": 0, "adsorbate_code": 1, "site_code": 2,
        "supercell_size": 2, "n_layers": 4, "free_layers": 2, "vacuum_angstrom": 10.0})
REQUESTED_SITE = SITE_NAMES[SLAB["site_code"]]
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 1800.0)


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
        "schema": "physroute.cathodic_protection_setpoint.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path, False


def run(reuse: bool) -> dict[str, Any]:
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
    nernst_slope = math.log(10.0) * kT          # 59.16 mV/pH at 298.15 K

    # ------------------------------------------- 1. the gas-phase reference ----------
    #
    # Retained as a PAIR: the refusal that sends the study to a table, and the supported
    # run that shows the same machinery is accurate where its approximation holds.
    h2_request = {"molecular_mass_amu": 2.016, "rotational_temperature_K": 87.6,
                  "vibrational_wavenumber_cm-1": 4401.0, "vibrational_mode_count": 1,
                  "linear_molecule": 1, "spin_degeneracy": 1,
                  "rotational_symmetry_number": 2}
    refused, path, reused = execute("pmutt_thermo", "h2_reference_298K",
                                    dict(h2_request, temperature_K=TEMPERATURE_K),
                                    reuse=reuse, want="out_of_scope")
    # A negative control in the portfolio's sense: a case that should not yield a number,
    # and does not. It is the reason the reference below comes from a table.
    note("pmutt_thermo", "h2_reference_298K", refused, path, reused,
         role="negative_control")
    validated, path, reused = execute("pmutt_thermo", "h2_reference_500K",
                                      dict(h2_request, temperature_K=500.0), reuse=reuse)
    note("pmutt_thermo", "h2_reference_500K", validated, path, reused,
         role="independent_validation")
    entropy_500 = secondary(validated, "entropy_J_per_mol_K")

    half_h2_correction = -(H2_ZPE_EV / 2.0
                           - TEMPERATURE_K * (H2_ENTROPY_J_PER_MOL_K / 2.0) / FARADAY)
    # The sibling convention, carried alongside rather than argued about.
    thermal_shift = -(H2_THERMAL_ENTHALPY_J_PER_MOL / 2.0) / FARADAY

    # --------------------------------------------- 2. the seven metals ---------------
    metals: dict[int, dict[str, Any]] = {}
    for z, meta in FINISHES.items():
        case = f"{meta['symbol']}_Eads"
        record, path, reused = execute("uma_surface", case, dict(SLAB, metal_atomic_number=z),
                                       reuse=reuse)
        note("uma_surface", case, record, path, reused)
        e_ads = float(record["observable"]["value"])
        surface_secondaries = {x["name"]: x["value"] for x in record["secondary_observables"]}
        surface_half_width = record["observable"]["uncertainty"].get("half_width")

        case = f"{meta['symbol']}_vib"
        record, path, reused = execute(
            "uma_vibrations", case,
            dict(SLAB, metal_atomic_number=z, temperature_K=TEMPERATURE_K,
                 vacuum_angstrom=10.0), reuse=reuse)
        note("uma_vibrations", case, record, path, reused)
        zpe = secondary(record, "zero_point_energy_eV")
        ts = secondary(record, "entropy_contribution_at_temperature_eV")

        delta_g = e_ads + zpe - ts + half_h2_correction
        # The engine scans all four sites on every run and publishes each energy. Reading it
        # back is the difference between comparing seven metals and comparing seven metals
        # at whichever site the study happened to request.
        site_energy = {name: surface_secondaries[f"adsorption_energy_at_{name}_site_eV"]
                       for name in SITE_NAMES}
        most_stable = min(site_energy, key=site_energy.get)
        # Derived from SLAB, not hardcoded. Writing site_energy["fcc"] here would make the
        # gap identically zero for every metal the moment anyone changed site_code, silently
        # deleting the whole unresolved_wrong_site tier with no error anywhere.
        site_gap = site_energy[REQUESTED_SITE] - site_energy[most_stable]
        metals[z] = dict(meta, **{
            "electronic_adsorption_energy_eV": e_ads,
            "zero_point_energy_eV": zpe,
            "entropy_term_at_298K_eV": ts,
            "delta_g_h_eV": delta_g,
            "delta_g_h_eV_with_gas_thermal_enthalpy": delta_g + thermal_shift,
            "softest_mode_cm-1": secondary(record, "softest_real_mode_cm-1"),
            "imaginary_modes": secondary(record, "imaginary_mode_count"),
            "softest_mode_hnu_over_kT": secondary(record, "softest_mode_hnu_over_kT"),
            "site_energies_eV": site_energy,
            "most_stable_site": most_stable,
            # NOT "is the minimum" -- it is "is within the engine's degeneracy
            # threshold of the minimum". Nickel's ontop is 0.6 meV lower than the
            # requested fcc, which is degenerate and fine, and the old name made that
            # entry read as its own contradiction.
            "requested_site_is_degenerate_with_the_minimum":
                site_gap <= SITE_DEGENERACY_EV,
            "requested_site_above_minimum_eV": site_gap,
            # The engine's own finite-size numbers, which are what actually bound a
            # difference between two metals computed the same way.
            "finite_size_half_width_eV": surface_half_width,
            "coverage_sensitivity_eV": surface_secondaries["coverage_sensitivity_eV"],
            "slab_thickness_spread_eV": surface_secondaries["slab_thickness_spread_eV"],
        })

    # -------------------- 2b. what the aluminium site error is actually worth ----------
    #
    # The site scan lives inside the uma_surface record, so no new surface run is needed --
    # only the vibrations at the site the engine prefers. Reporting the recomputed number is
    # what turns "the site is wrong" into "and here is what it costs".
    al = metals[13]
    record, path, reused = execute(
        "uma_vibrations", "Al_ontop_vib",
        dict(SLAB, metal_atomic_number=13, site_code=0, temperature_K=TEMPERATURE_K),
        reuse=reuse)
    note("uma_vibrations", "Al_ontop_vib", record, path, reused,
         role="independent_validation")
    al_ontop_dg = (al["site_energies_eV"][al["most_stable_site"]]
                   + secondary(record, "zero_point_energy_eV")
                   - secondary(record, "entropy_contribution_at_temperature_eV")
                   + half_h2_correction)
    # As FIELDS, not only inside a sentence. An earlier version computed this and then
    # rendered it to four decimals inside one prose string, so the recomputed ceiling and
    # margin were not derivable from the record by anything, and the only guard on the
    # number was a substring match against that sentence.
    al["delta_g_h_eV_at_the_minimum_site"] = al_ontop_dg
    al["zero_point_energy_eV_at_the_minimum_site"] = secondary(record, "zero_point_energy_eV")
    al["entropy_term_at_298K_eV_at_the_minimum_site"] = secondary(
        record, "entropy_contribution_at_temperature_eV")

    # -------------------------------------- 3. the one measured anchor ---------------
    computed_pt = metals[78]["electronic_adsorption_energy_eV"]
    model_error_eV = abs(computed_pt - PT_MEASURED_EADS_EV)

    # --------------------------------------- 4. the set-point ceilings ---------------
    #
    # Computational hydrogen electrode: H+ + e- + * -> H*, and at a potential U on the RHE
    # scale the electron's free energy shifts by -eU, so dG(U) = dG(0) + eU. Langmuir at
    # equilibrium: theta/(1-theta) = exp(-dG(U)/kT). Setting theta to the threshold and
    # solving for U gives the most negative potential the finish will take before it charges.
    def ceiling_rhe(delta_g: float, theta: float) -> float:
        return (kT * math.log((1.0 - theta) / theta) - delta_g)

    def to_cse(u_rhe: float, ph: float) -> float:
        return u_rhe - nernst_slope * ph - CSE_VS_SHE_V

    ladder = []
    for theta in COVERAGE_THRESHOLDS:
        for ph in SURFACE_PH:
            for z, body in metals.items():
                u_rhe = ceiling_rhe(body["delta_g_h_eV"], theta)
                ladder.append({
                    "symbol": body["symbol"], "coverage_threshold": theta, "surface_pH": ph,
                    "ceiling_V_RHE": u_rhe,
                    "ceiling_V_CSE": to_cse(u_rhe, ph),
                    "ceiling_half_width_V": CSE_VS_SHE_SPREAD_V + model_error_eV,
                })

    def at(theta: float, ph: float) -> dict[str, float]:
        return {row["symbol"]: row["ceiling_V_CSE"] for row in ladder
                if row["coverage_threshold"] == theta and row["surface_pH"] == ph}

    nominal = at(NOMINAL_COVERAGE, NOMINAL_PH)
    al_ontop_ceiling = (ceiling_rhe(al_ontop_dg, NOMINAL_COVERAGE)
                        - nernst_slope * NOMINAL_PH - CSE_VS_SHE_V)
    al["ceiling_V_CSE_at_nominal_at_the_minimum_site"] = al_ontop_ceiling
    al["ceiling_shift_from_the_site_mV"] = (al_ontop_ceiling
                                            - nominal[al["symbol"]]) * 1000.0

    # -------------------------------------------- 5. the elimination -----------------
    #
    # Four tiers, and the two new ones are both places an earlier version of this study put
    # metals it had no right to place.
    #
    # `unresolved_against_the_limit` exists because the error bar has to be APPLIED, not just
    # published. A ceiling 54 mV from the limit with a 121 mV half-width is not an
    # elimination; it is a number that happens to fall on one side.
    #
    # `unresolved_wrong_site` exists because the engine scans every site and the study
    # requested one. Where the requested site is not the minimum by more than the engine's
    # own degeneracy threshold, the free energy is not that metal's free energy.
    tiers: dict[str, list[dict[str, Any]]] = {"eliminated_on_computed_physics": [],
                                              "eliminated_by_declared_rule": [],
                                              "unresolved_against_the_limit": [],
                                              "unresolved_wrong_site": [],
                                              "survives": []}
    for z, body in sorted(metals.items(), key=lambda kv: kv[1]["delta_g_h_eV"]):
        ceiling = nominal[body["symbol"]]
        margin = ceiling - NACE_OVERPROTECTION_LIMIT_V_CSE
        # The band that has to clear the limit: the model-form error from the one measured
        # anchor, and the reference-electrode spread. The engine's own finite-size interval
        # is smaller and is reported beside it rather than substituted for it.
        half_width = model_error_eV + CSE_VS_SHE_SPREAD_V
        entry = {"symbol": body["symbol"], "name": body["name"],
                 "delta_g_h_eV": body["delta_g_h_eV"],
                 "ceiling_V_CSE_at_nominal": ceiling,
                 "margin_against_the_limit_mV": margin * 1000.0,
                 "half_width_mV": half_width * 1000.0,
                 "finite_size_half_width_mV": body["finite_size_half_width_eV"] * 1000.0,
                 "plated_as": body["plated_as"]}
        if body["hydride_former"]:
            # By RULE and before any score is looked at. The model sees a surface and a
            # Langmuir isotherm; bulk hydride formation is a different phase transition
            # entirely and this chain cannot see it at all. Scoring Pd mid-table would be a
            # WRONG answer rather than an incomplete one, so the rule fires first.
            #
            # It is recorded honestly that on THIS metal the rule changes nothing: palladium
            # fails on its computed score by a wide margin anyway. The rule is a statement of
            # principle that would matter for titanium or vanadium, not a decision made here.
            entry["reason"] = ("forms a bulk hydride. Nothing in this chain can see that: "
                               "it computes a surface coverage, and hydride formation is a "
                               "bulk phase change. Excluded before its score is consulted")
            entry["would_have_failed_on_score_anyway"] = margin > half_width
            entry["so_the_rule_changed_nothing_here"] = margin > half_width
            tiers["eliminated_by_declared_rule"].append(entry)
        elif not body["requested_site_is_degenerate_with_the_minimum"]:
            gap = body["requested_site_above_minimum_eV"]
            entry["reason"] = (
                f"quoted at the fcc hollow, which the engine's own site scan puts "
                f"{gap * 1000:.0f} mV ABOVE its {body['most_stable_site']} minimum. A site "
                f"error of that size moves the ceiling by more than this metal's entire "
                f"margin, so no number for it can be quoted from this slab")
            entry["most_stable_site"] = body["most_stable_site"]
            entry["requested_site_above_minimum_mV"] = gap * 1000.0
            tiers["unresolved_wrong_site"].append(entry)
        elif abs(margin) <= half_width:
            entry["reason"] = (
                f"lands {margin * 1000:+.0f} mV from the {NACE_OVERPROTECTION_LIMIT_V_CSE:+.3f} "
                f"V limit against a {half_width * 1000:.0f} mV half-width. Which side of the "
                f"limit it falls on is not resolved by this model")
            tiers["unresolved_against_the_limit"].append(entry)
        elif margin > 0.0:
            entry["reason"] = (
                f"charges hydrogen at {ceiling:+.3f} V CSE, {margin * 1000:.0f} mV ABOVE the "
                f"-1.100 V limit and outside the {half_width * 1000:.0f} mV half-width, so "
                f"it starts charging inside the window the standard permits")
            if ceiling > NACE_PROTECTION_V_CSE:
                entry["reason"] += (
                    f" -- and above the {NACE_PROTECTION_V_CSE:+.3f} V protection criterion "
                    f"as well, so it charges before the steel is even protected")
                entry["fails_before_protection_is_reached"] = True
            tiers["eliminated_on_computed_physics"].append(entry)
        else:
            entry["reason"] = (f"holds to {ceiling:+.3f} V CSE, {abs(margin) * 1000:.0f} mV "
                               f"below the limit and clear of the "
                               f"{half_width * 1000:.0f} mV half-width")
            tiers["survives"].append(entry)

    survivors = tiers["survives"]
    unsettled = (tiers["unresolved_against_the_limit"] + tiers["unresolved_wrong_site"]
                 + survivors)
    gaps = [{"pair": f"{a['symbol']}-{b['symbol']}",
             "gap_eV": abs(a["delta_g_h_eV"] - b["delta_g_h_eV"]),
             "inside_model_error": (abs(a["delta_g_h_eV"] - b["delta_g_h_eV"])
                                   < model_error_eV + CSE_VS_SHE_SPREAD_V)}
            for a, b in zip(sorted(unsettled, key=lambda e: e["delta_g_h_eV"]),
                            sorted(unsettled, key=lambda e: e["delta_g_h_eV"])[1:])]

    # ------------------------------------------- 6. what the sweeps do ---------------
    orderings = set()
    for theta in COVERAGE_THRESHOLDS:
        for ph in SURFACE_PH:
            row = at(theta, ph)
            orderings.add(tuple(sorted(row, key=lambda s: row[s])))
    survivor_sets = {}
    for theta in COVERAGE_THRESHOLDS:
        for ph in SURFACE_PH:
            row = at(theta, ph)
            survivor_sets[f"theta={theta:g},pH={ph:g}"] = sorted(
                s for s, v in row.items()
                if v <= NACE_OVERPROTECTION_LIMIT_V_CSE
                and not FINISHES[next(z for z in FINISHES
                                      if FINISHES[z]["symbol"] == s)]["hydride_former"])

    silver_by_ph = {f"pH {ph:g}": at(NOMINAL_COVERAGE, ph)["Ag"] for ph in SURFACE_PH}

    decision = {
        "schema": "physroute.cathodic_protection_setpoint.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        # A design IS selected: silver. What was withheld in an earlier version was a
        # ranking among survivors, and there are no longer several survivors to rank --
        # `ranking_status` below records what replaced it.
        # There is no tier left to rank inside: one metal clears the limit, one is
        # unresolved against it, one cannot be quoted at all.
        "ranking_status": "no_tier_to_rank__one_survivor_two_unresolved",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "what_is_selected": ("one finish, because only one clears the limit by more "
                                 "than the model's own error"),
            # Always a list, even with one element: a field that is sometimes a string
            # and sometimes a list makes every consumer defend against both.
            "finish": [e["symbol"] for e in survivors],
            "ceiling_V_CSE_at_nominal": {e["symbol"]: e["ceiling_V_CSE_at_nominal"]
                                         for e in survivors},
            "margin_over_the_half_width_mV": {
                e["symbol"]: abs(e["margin_against_the_limit_mV"]) - e["half_width_mV"]
                for e in survivors},
            "it_is_a_narrow_call": all(
                abs(e["margin_against_the_limit_mV"]) < 2.0 * e["half_width_mV"]
                for e in survivors),
            "what_is_NOT_selected": {
                "Au": ("unresolved: it lands inside the half-width of the limit, so this "
                       "model does not settle which side of it gold falls on"),
                "Al": ("cannot be quoted from this slab at all. The engine's own site scan "
                       "puts ontop below the requested fcc hollow by "
                       f"{al['requested_site_above_minimum_eV'] * 1000:.0f} mV; recomputed "
                       f"at ontop its free energy is {al_ontop_dg:+.4f} eV against the "
                       f"{al['delta_g_h_eV']:+.4f} eV published for fcc, a "
                       f"{abs(al_ontop_dg - al['delta_g_h_eV']) * 1000:.0f} mV shift in the "
                       "ceiling. An earlier version of this study recommended aluminium by "
                       "name on the fcc number"),
            },
            "why_no_manufacturing_recommendation_is_attached": (
                "an earlier version named ion-vapour-deposited aluminium (AMS 2427) as the "
                "qualified cadmium replacement, and that fact is still true -- but it was "
                "being used to break a tie between two metals, and there is no tie left to "
                "break, only a metal whose number this slab cannot produce"),
        },
        "selection_objective": {
            "quantity": "the most negative set-point at which the finish stays below the "
                        "charging coverage",
            "direction": "minimise -- the more negative the ceiling, the more of the NACE "
                         "window the finish tolerates",
            "constraint": (f"the ceiling must lie at or below {NACE_OVERPROTECTION_LIMIT_V_CSE:+.3f} "
                           f"V CSE, so the finish does not begin charging anywhere inside "
                           f"the window the standard permits"),
            "explicitly_not_the_objective": (
                "picking the best metal. The model's own error is larger than the gaps "
                "between the survivors, so it eliminates and does not rank"),
        },
        "the_external_number_this_reproduces": {
            "criterion": ("the commonly cited over-protection guidance for high-strength "
                          "steel under cathodic protection, about -1.10 V against a "
                          "copper/copper-sulfate electrode. UNVERIFIED AGAINST THE STANDARD "
                          "TEXT: this study could not reach NACE SP0169 itself, and numbers "
                          "in this region are also quoted as coating-disbondment limits "
                          "rather than embrittlement limits. Treat the agreement below as an "
                          "agreement with a widely repeated field number, not with a clause"),
            "a_second_thing_the_comparison_assumes": (
                "the -1.10 V figure is about hydrogen embrittling the STEEL. What is "
                "computed here is the potential at which the PLATING starts adsorbing "
                "hydrogen. The two coincide only if the plating is the rate-limiting gate, "
                "which is this study's premise and not a demonstrated fact"),
            "empirical_V_CSE": NACE_OVERPROTECTION_LIMIT_V_CSE,
            "computed_for_silver_V_CSE": nominal["Ag"],
            "difference_mV": (nominal["Ag"] - NACE_OVERPROTECTION_LIMIT_V_CSE) * 1000.0,
            "at": f"pH {NOMINAL_PH:g}, theta = {NOMINAL_COVERAGE:g}",
            "at_bulk_neutral_pH_7_V_CSE": at(NOMINAL_COVERAGE, BULK_NEUTRAL_PH)["Ag"],
            "difference_at_pH_7_mV": (at(NOMINAL_COVERAGE, BULK_NEUTRAL_PH)["Ag"]
                                      - NACE_OVERPROTECTION_LIMIT_V_CSE) * 1000.0,
            "with_the_gas_thermal_enthalpy_included_V_CSE": (
                at(NOMINAL_COVERAGE, NOMINAL_PH)["Ag"] - thermal_shift),
            "the_pH_7_agreement_was_the_old_headline": (
                "an earlier version reported the 9 mV agreement at pH 7 as the study's "
                "achievement. It is a real number and it is at the one pH cathodic "
                "protection guarantees is wrong, and a sibling gas-reference convention "
                "moves it by 44 mV, so it is not the headline any more"),
            "detail": ("an empirical field criterion recovered from an adsorption energy, a "
                       "partial Hessian and a Langmuir isotherm, with nothing fitted. It is "
                       "an agreement AT ONE pH -- see the pH sweep, which moves it by "
                       "120-240 mV over the range an actively protected surface spans"),
            "silver_ceiling_by_surface_pH_V_CSE": silver_by_ph,
        },
        "the_one_measured_anchor": {
            "system": "H on Pt(111), fcc hollow, 0.25 ML",
            "computed_eV": computed_pt,
            "measured_eV": PT_MEASURED_EADS_EV,
            "measured_half_width_eV": PT_MEASURED_HALF_WIDTH_EV,
            "deviation_eV": model_error_eV,
            "inside_the_measurement_interval":
                model_error_eV <= PT_MEASURED_HALF_WIDTH_EV,
            "what_this_error_bar_actually_is": (
                "not a spread the model is known to sit inside. It is a documented failure "
                "to reproduce the one number it can be checked against -- the deviation "
                "EXCEEDS the measurement's own stated uncertainty -- promoted to a symmetric "
                "half-width and then used to decide every tier. The surviving finish clears "
                "it by single-digit millivolts, so that verdict rests on a bar whose only "
                "calibration point the model missed"),
            "detail": ("the only metal in this set with a measured hydrogen adsorption "
                       "energy, from the dissociative heat of adsorption of H2 (Christmann, "
                       "Ertl & Pignet 1976). This deviation IS the study's error bar: it is "
                       "used to decide which differences between metals are real, and it "
                       "eliminates the ranking"),
        },
        "gas_phase_reference": {
            "half_h2_correction_eV": half_h2_correction,
            "zero_point_energy_eV": H2_ZPE_EV,
            "entropy_J_per_mol_K": H2_ENTROPY_J_PER_MOL_K,
            "why_not_from_the_engine": (
                "pmutt_thermo refuses H2 at 298.15 K and is right to. Hydrogen's rotational "
                "temperature is 87.6 K, so T/theta_rot = 3.40 and the classical rigid rotor "
                "has not switched on. The refusal is retained as a record"),
            "the_engine_is_accurate_where_it_applies": {
                "temperature_K": 500.0,
                "engine_entropy_J_per_mol_K": entropy_500,
                "tabulated_J_per_mol_K": H2_ENTROPY_500K_J_PER_MOL_K,
                "relative_difference": (abs(entropy_500 - H2_ENTROPY_500K_J_PER_MOL_K)
                                        / H2_ENTROPY_500K_J_PER_MOL_K),
            },
        },
        "metals": {body["symbol"]: body for body in metals.values()},
        "knobs_the_engine_had_already_turned": {
            "detail": ("neither of these was swept by this study and neither needed to be: "
                       "uma_surface measures both on every run and publishes them. They are "
                       "read back here because unlike pH and coverage threshold they are "
                       "NOT common-mode -- they differ metal by metal, so they can reorder"),
            "coverage": {
                "probe": "3x3 surface cell, 1/9 monolayer, against the 2x2 at 1/4 used here",
                "shift_mV": {b["symbol"]: b["coverage_sensitivity_eV"] * 1000.0
                             for b in metals.values()},
                "largest_differential_among_the_unsettled_mV": (
                    (max(b["coverage_sensitivity_eV"] for b in metals.values()
                         if b["symbol"] in {e["symbol"] for e in unsettled})
                     - min(b["coverage_sensitivity_eV"] for b in metals.values()
                           if b["symbol"] in {e["symbol"] for e in unsettled})) * 1000.0),
                "smallest_gap_among_the_unsettled_mV": (min(g["gap_eV"] for g in gaps) * 1000.0
                                                        if gaps else None),
                "so_the_ordering_reverses_under_coverage": (
                    bool(gaps) and
                    (max(b["coverage_sensitivity_eV"] for b in metals.values()
                         if b["symbol"] in {e["symbol"] for e in unsettled})
                     - min(b["coverage_sensitivity_eV"] for b in metals.values()
                           if b["symbol"] in {e["symbol"] for e in unsettled}))
                    > min(g["gap_eV"] for g in gaps)),
            },
            "slab_thickness": {
                "probe": "3, 4 and 5 metal layers; 4 is what this study used",
                "spread_mV": {b["symbol"]: b["slab_thickness_spread_eV"] * 1000.0
                              for b in metals.values()},
                "detail": ("the spread on the survivor is larger than the margin the "
                           "old pH-7 headline was claiming, which is the second reason that "
                           "headline is gone"),
            },
            "finite_size_half_width_mV": {b["symbol"]: b["finite_size_half_width_eV"] * 1000.0
                                          for b in metals.values()},
            "the_cheaper_argument_for_withholding_the_ranking": (
                "for the silver-aluminium pair the finite-size intervals alone forbid a "
                "ranking -- 14.5 and 27.3 meV combine in quadrature to 30.9 meV against "
                "their 16.1 meV gap -- with no appeal to the single-point platinum anchor "
                "needed. It does NOT extend to silver against gold, whose 63.1 meV gap is "
                "wider than their 18.1 meV combined interval; that pair is separated on "
                "finite-size grounds and is withheld only because both sit inside the "
                "model-form half-width of the limit"),
        },
        "gas_reference_convention": {
            "used": "dG = dE + dZPE - T dS, the common CHE assembly",
            "omits": "the gas-phase thermal enthalpy H(298) - H(0) = 8.468 kJ/mol for H2",
            "sibling_shift_eV": thermal_shift,
            "sibling_shift_mV_on_every_ceiling": -thermal_shift * 1000.0,
            "delta_g_under_the_sibling_eV": {
                b["symbol"]: b["delta_g_h_eV_with_gas_thermal_enthalpy"]
                for b in metals.values()},
            "detail": ("both conventions are in use. The shift is common to every metal, so "
                       "it cannot change the ordering or the eliminations that clear the "
                       "half-width -- but it is five times the pH-7 agreement an earlier "
                       "version headlined, which is why that headline is gone"),
        },
        "tiers": tiers,
        "survivor_gaps": gaps,
        "setpoint_ladder": ladder,
        "what_the_sweeps_do": {
            "surface_pH_swept": SURFACE_PH,
            "coverage_thresholds_swept": COVERAGE_THRESHOLDS,
            "distinct_orderings_over_the_whole_sweep": len(orderings),
            "the_ordering_is_invariant": len(orderings) == 1,
            "this_invariance_is_an_identity_not_a_finding": (
                "both swept constants enter as terms COMMON to every metal, so the ordering "
                "is invariant for any set of free energies whatever -- feed the loop random "
                "numbers and it still reports one ordering. It is published because it "
                "bounds what the sweeps can do, not because it is evidence about these "
                "metals. The half of the pair that CAN fail, and does, is who clears the "
                "absolute limit"),
            "why_the_ordering_cannot_move": (
                "both constants enter as terms common to every metal -- the threshold as "
                "kT ln((1-theta)/theta) and the pH as -59.16 mV per unit -- so they shift "
                "every ceiling by the same amount and cannot reorder them. What they move "
                "is the comparison against -1.100 V, which is an absolute claim"),
            "coverage_threshold_span_mV": (
                (kT * math.log((1.0 - COVERAGE_THRESHOLDS[0]) / COVERAGE_THRESHOLDS[0])
                 - kT * math.log((1.0 - COVERAGE_THRESHOLDS[-1]) / COVERAGE_THRESHOLDS[-1]))
                * 1000.0),
            "surface_pH_span_mV": nernst_slope * (SURFACE_PH[-1] - SURFACE_PH[0]) * 1000.0,
            "who_survives_at_each_corner": survivor_sets,
        },
        "risk_flags": [
            {"flag": "iron_and_zinc_are_outside_the_engine", "severity": "high",
             "detail": ("the substrate is steel and the classic sacrificial finish is zinc, "
                        "and uma_surface refuses both -- neither is fcc at room temperature, "
                        "and both were probed and returned out_of_scope. So this study is "
                        "about BARRIER finishes on a fastener and says nothing about bare "
                        "steel or about galvanised hardware, which is a large part of what "
                        "SP0169 governs")},
            {"flag": "the_agreement_is_at_one_pH", "severity": "high",
             "detail": (f"silver lands "
                        f"{abs(at(NOMINAL_COVERAGE, BULK_NEUTRAL_PH)['Ag'] - NACE_OVERPROTECTION_LIMIT_V_CSE) * 1000:.0f} "
                        f"mV from the empirical limit at pH {BULK_NEUTRAL_PH:g} and "
                        f"{abs(at(NOMINAL_COVERAGE, max(SURFACE_PH))['Ag'] - NACE_OVERPROTECTION_LIMIT_V_CSE) * 1000:.0f} "
                        f"mV from it at pH {max(SURFACE_PH):g}. Cathodic protection RAISES the surface pH -- "
                        f"that is what the protecting current does -- so pH 7 is the least "
                        f"defensible point in the swept range and is exactly where the "
                        f"agreement looks best")},
            {"flag": "a_clean_slab_is_not_a_plated_surface", "severity": "high",
             "detail": ("these are ideal close-packed single-crystal facets at 0.25 ML. A "
                        "plated finish is polycrystalline, has steps, grain boundaries and "
                        "porosity, and hydrogen adsorbs more strongly at every one of those. "
                        "The real ceiling on a real fastener is less negative than any "
                        "number here, so these are upper bounds on how much set-point a "
                        "finish tolerates")},
            {"flag": "coverage_is_not_absorption", "severity": "high",
             "detail": ("what embrittles is hydrogen INSIDE the metal, and this computes "
                        "hydrogen ON it. The two are linked by an absorption step with its "
                        "own barrier that is not computed anywhere here. That step is why "
                        "the study reports a set-point ceiling at fixed finish, where the "
                        "absorption rate constant is common to the comparison and cancels, "
                        "rather than a hydrogen flux or a time to failure, where it "
                        "would not")},
            {"flag": "the_requested_site_was_not_checked_against_the_engines_own_scan",
             "severity": "high",
             "detail": ("uma_surface scans all four sites on every run and publishes each "
                        "energy, and an earlier version of this study read none of them. On "
                        "aluminium the requested fcc hollow is 125 mV above the ontop "
                        "minimum, which is eight times the gap the study says it cannot "
                        "resolve. Every metal is now checked against its own scan and "
                        "aluminium is withdrawn")},
            {"flag": "the_survivors_cannot_be_ranked", "severity": "medium",
             "detail": (f"the gaps between them are "
                        + ", ".join(f"{g['gap_eV'] * 1000:.0f} mV" for g in gaps)
                        + f" and the model's error on its one measured anchor is "
                        f"{model_error_eV * 1000:.0f} mV. The tier is the result; the choice "
                        f"inside it is not")},
            {"flag": "rpbe_underbinds_hydrogen_on_platinum", "severity": "medium",
             "detail": (f"the computed Pt value is {computed_pt:+.3f} eV against a measured "
                        f"{PT_MEASURED_EADS_EV:+.2f}, i.e. under-bound. If that bias is "
                        f"common to the set, every ceiling here is too negative and every "
                        f"finish is flattered by about the same amount -- which again "
                        f"leaves the ordering alone and moves the absolute")},
        ],
        "claim_boundary": (
            "Seven fcc metals, hydrogen at a single fcc-hollow site on the close-packed "
            "facet at quarter monolayer, one UMA-S-1p1 adsorption energy and one harmonic "
            "partial Hessian each, assembled through the computational hydrogen electrode "
            "and an ideal Langmuir isotherm. No solvent, no electrolyte, no double layer, no "
            "field-dependent adsorption, no coverage-dependent binding, no steps or grain "
            "boundaries, no absorption into the bulk, and no kinetics of any kind. Iron and "
            "zinc are outside the engine. What is produced is the potential at which a clean "
            "ideal facet of each finish reaches a stated hydrogen coverage, and a tier "
            "ordering among finishes that is invariant to both swept constants."),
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
        "selected": d["selected_design"]["finish"],
        "ceiling_V_CSE_at_nominal": d["selected_design"]["ceiling_V_CSE_at_nominal"],
        "tiers": {k: [e["symbol"] for e in v] for k, v in d["tiers"].items()},
        "vs_NACE": d["the_external_number_this_reproduces"]["difference_mV"],
        "ordering_invariant": d["what_the_sweeps_do"]["the_ordering_is_invariant"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
