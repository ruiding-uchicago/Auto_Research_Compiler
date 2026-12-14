#!/usr/bin/env python3
"""The gate capacitance of a two-dimensional FET channel in an electrolyte.

WHY THIS ENGINE EXISTS
----------------------
`chemfet_transduction` turns bound charge into a gate voltage shift by dividing by an
interfacial capacitance, and that capacitance arrives as a declared scalar: 0.2 F/m^2 in
`studies/pfos_bcd_rgfet_audit`, 0.10 in `studies/electrochemical_sensor_codesign`. For a
metal gate in an electrolyte that is the right order -- the double layer is the only term.

For a TWO-DIMENSIONAL channel it is not, and the error is not small. A 2-D sheet has a
finite density of states, so charging it costs chemical potential as well as electrostatic
potential, and the measured capacitance is the SERIES combination

    1/C_total = 1/C_dl + 1/C_q

with C_q the quantum capacitance of the sheet. Near the Dirac point of graphene C_q is the
SMALLER of the two, so it dominates -- and an rGO FET is biased near the Dirac point on
purpose, because that is where the response per carrier is largest. On the declared numbers
this engine returns 0.020-0.034 F/m^2 where the studies assume 0.20, which makes their
published gate shift six to seventeen times too small, in the direction that flatters
nothing: it makes the device look worse than it is.

The independent check is that the measured graphene/aqueous interfacial capacitance is
2-4 uF/cm^2, which is what the series formula gives, not the 20 uF/cm^2 the scalar implies.

WHAT IT ALSO DECIDES
--------------------
Channel material, with a number. A semiconducting monolayer has a parabolic band and a much
larger density of states than graphene at the same carrier density: MoS2 comes out near
60 uF/cm^2 and WS2 near 42, both far above C_dl, so on a TMD the series total collapses back
onto the double layer and the same bound charge yields roughly five times less gate shift
than on graphene. That is a channel-selection criterion the stack cannot express while the
capacitance is one declared scalar.

WHAT IS COMPUTED AND WHAT IS DECLARED
-------------------------------------
Computed: C_q from the sheet's own band structure, C_dl from Gouy-Chapman-Stern at the
caller's ionic strength, and their series combination.

Declared: the Stern-layer capacitance (a molecular-scale property no continuum model
predicts, taken at 25 uF/cm^2, the usual aqueous value), the Fermi level offset from the
Dirac point or band edge, and for a semiconductor the effective mass and valley degeneracy.
Those last are material constants read from a table, not fitted.

NOT computed: any faradaic or pseudo-capacitance, surface-state capacitance, or the
frequency dependence of any of it. This is the equilibrium small-signal series capacitance.

WHEN THE TABLE IS PARTIAL
-------------------------
The channel table is now seven thousand entries, nearly all of them imported from C2DB, and
the imported ones carry an effective mass with no valley degeneracy beside it -- no source
publishes one, because g_v is the size of the orbit of the band-edge k-point under the point
group and that k-point is not in anything downloadable in bulk.

Such an entry is USED, not refused. g_v = 1 is declared, a warning gate names the default
and says which direction it errs in, and the secondary observables carry C_q and the series
total at g_v = 6 as well, so the record shows the whole range the unknown spans instead of
implying there is none. The reasoning is beside `DEFAULT_VALLEY_DEGENERACY` below.

An entry that DOES establish its valley degeneracy -- the five built-ins and the nine
hand-transcribed channels -- produces exactly what it produced before that branch existed:
the same five gates, the same nine secondaries, no extra diagnostic. That is deliberate and
is asserted by a test, because `studies/rgo_fet_channel_selection` hashes the full result of
channel 2 and a new field would break it while the number stayed the same.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _wire import emit, gate, guard_main, read_params  # noqa: E402

# ------------------------------------------------------------------------- constants
ELEMENTARY_CHARGE_C = 1.602176634e-19
BOLTZMANN_J_PER_K = 1.380649e-23
VACUUM_PERMITTIVITY_F_PER_M = 8.8541878128e-12
HBAR_J_S = 1.054571817e-34
ELECTRON_MASS_KG = 9.1093837015e-31
AVOGADRO = 6.02214076e23

# Stern (compact) layer capacitance in aqueous electrolyte. This is a molecular-scale
# property: it is the capacitance of the layer of water and ions that cannot approach
# closer than their own radius, and no continuum theory predicts it. 25 uF/cm^2 is the
# value that reproduces measured double-layer capacitance on carbon and on mercury across
# a wide concentration range, which is what it is used for here.
STERN_CAPACITANCE_F_PER_M2 = 0.25

# Relative permittivity of water in the diffuse layer. The bulk value is 78.4; the layer
# nearest the surface is lower because the field aligns the dipoles, but the diffuse layer
# this term describes is far enough out that the bulk value is the right one.
WATER_RELATIVE_PERMITTIVITY = 78.4

# ------------------------------------------------------------------------- channels
#
# Two families, because they need different physics and the difference is the point.
#
#   * A LINEAR (Dirac) band: C_q = 2 e^2 |E_F| / (pi (hbar v_F)^2). It vanishes at the
#     Dirac point, which is exactly where these devices are biased.
#   * A PARABOLIC band: C_q = e^2 g_s g_v m* / (2 pi hbar^2), independent of carrier
#     density above the band edge, and large.
#   * A METALLIC one: infinite, so the quantum term drops out entirely.
#
# The Fermi velocities and effective masses are material constants from the literature, not
# fitted quantities, and each carries its source. The table itself now lives in
# `workers/_sheet_library.py` next to the structures, so that the same file answers "what
# does this sheet look like" and "what does its band do" -- and so that adding a candidate
# channel is a data change rather than a code change, which is the arrangement
# `_complex_library` and `_raspa_library` already have here.
#
# Codes 0-4 are unchanged and are asserted unchanged by `tests/test_sheet_library.py`:
# study `rgo_fet_channel_selection` runs codes 0, 1 and 2 and hashes their results into its
# decision record.
from _sheet_library import BUILTIN_CHANNEL_CODES, CHANNELS    # noqa: E402


def engine_version() -> str:
    return "analytic Gouy-Chapman-Stern in series with a 2-D quantum capacitance"


# What a parabolic channel's valley degeneracy is taken to be when the table does not
# establish one, and why it is a DECLARED DEFAULT rather than a refusal or a guess.
#
# C2DB publishes a density-of-states effective mass for thousands of monolayers and a
# valley degeneracy for none of them: g_v is the number of symmetry-equivalent copies of
# the band edge, which is the size of the orbit of the CBM k-point under the point group,
# and the CBM k-point is not in any bulk-downloadable form of that database. So most of
# the imported channels arrive with a mass and no g_v.
#
# The choice was between refusing those entries and declaring a default. Refusing them
# would have made the effective mass -- which IS established, and which C_q is linear in --
# unusable because one integer beside it is not, and it would have left the library able to
# name a material it could not evaluate. So: g_v = 1 is assumed, a WARNING gate says so by
# name, and the secondary observables carry C_q and the series total at g_v = 6 as well, so
# the whole range the unknown spans is visible in the record rather than implied by it.
#
# One is not a neutral choice and is not presented as one. C_q is linear in g_v, so g_v = 1
# is the SMALLEST quantum capacitance the entry can have, hence the smallest series total
# and the LARGEST gate shift -- the optimistic end for a sensor, which is the direction a
# reader has to be told about. It is chosen because it is the only value that is certainly
# achieved by some band edge (a non-degenerate Gamma-point minimum), because six bounds the
# other end for any two-dimensional layer group, and because a wrong g_v moves a parabolic
# channel's series total very little in practice: for every entry here C_q at g_v = 1 is
# already far above C_dl, so the series total is pinned by the double layer either way. The
# gate says which of those two regimes the answer is in.
DEFAULT_VALLEY_DEGENERACY = 1
VALLEY_DEGENERACY_UPPER_BOUND = 6


def valley_degeneracy_of(channel: dict) -> tuple[int, bool]:
    """(the number used, whether the table established it)."""
    declared = channel.get("valley_degeneracy")
    if isinstance(declared, int) and not isinstance(declared, bool) and declared >= 1:
        return declared, True
    return DEFAULT_VALLEY_DEGENERACY, False


def quantum_capacitance(channel: dict, fermi_level_eV: float,
                        valley_degeneracy: int | None = None,
                        temperature_K: float = 298.15) -> tuple[float, str]:
    """C_q in F/m^2, and the closed form it came from."""
    if channel["band"] == "metallic":
        return math.inf, "infinite: a metal's density of states is not a limiting term"
    if channel["band"] == "linear":
        v_f = channel["fermi_velocity_m_per_s"]
        # FINITE temperature. The T = 0 form 2 e^2 |E_F| / (pi (hbar v_F)^2) is the one
        # everybody quotes, and it is wrong exactly where a Dirac channel is interesting:
        # it goes to ZERO at the Dirac point, which then divides by zero in the series
        # combination below, and it is 1.97x too small at E_F = 0.02 eV -- inside this
        # engine's own declared parameter range. Graphene's measured minimum quantum
        # capacitance is a few tenths of a uF/cm^2, not zero.
        #
        # The thermal form integrates the linear density of states against the Fermi
        # derivative and is exact for a Dirac band:
        #     C_q = (2 e^2 kT / (pi (hbar v_F)^2)) * ln[2 (1 + cosh(E_F / kT))]
        # It reduces to the T = 0 expression for |E_F| >> kT (1.0 % at 0.1 eV, 0.01 % at
        # 0.2 eV) and to (2 e^2 kT ln4) / (pi (hbar v_F)^2) at the Dirac point.
        thermal_eV = BOLTZMANN_J_PER_K * temperature_K / ELEMENTARY_CHARGE_C
        ratio = abs(fermi_level_eV) / thermal_eV
        # cosh overflows for a cold, heavily doped channel; there ln[2(1+cosh x)] -> x.
        log_term = (ratio if ratio > 300.0
                    else math.log(2.0 * (1.0 + math.cosh(ratio))))
        value = (2.0 * ELEMENTARY_CHARGE_C ** 2
                 * BOLTZMANN_J_PER_K * temperature_K * log_term
                 / (math.pi * (HBAR_J_S * v_f) ** 2))
        return value, ("C_q = 2 e^2 kT ln[2(1 + cosh(E_F/kT))] / (pi (hbar v_F)^2), linear "
                       "(Dirac) band at finite temperature; -> 2 e^2 |E_F| / "
                       "(pi (hbar v_F)^2) for |E_F| >> kT")
    mass = channel["effective_mass_m_e"] * ELECTRON_MASS_KG
    if valley_degeneracy is None:
        valley_degeneracy = valley_degeneracy_of(channel)[0]
    degeneracy = 2 * valley_degeneracy                     # spin x valley
    value = ELEMENTARY_CHARGE_C ** 2 * degeneracy * mass / (2.0 * math.pi * HBAR_J_S ** 2)
    return value, ("C_q = e^2 g_s g_v m* / (2 pi hbar^2), parabolic band, constant above "
                   "the band edge")


def diffuse_capacitance(ionic_strength_mol_per_L: float, surface_potential_V: float,
                        temperature_K: float) -> float:
    """Gouy-Chapman diffuse-layer capacitance in F/m^2, for a symmetric 1:1 electrolyte."""
    n_bulk = ionic_strength_mol_per_L * 1000.0 * AVOGADRO           # per m^3
    thermal_V = BOLTZMANN_J_PER_K * temperature_K / ELEMENTARY_CHARGE_C
    permittivity = WATER_RELATIVE_PERMITTIVITY * VACUUM_PERMITTIVITY_F_PER_M
    debye_m = math.sqrt(permittivity * BOLTZMANN_J_PER_K * temperature_K /
                        (2.0 * n_bulk * ELEMENTARY_CHARGE_C ** 2))
    # The cosh factor is the nonlinear Gouy-Chapman correction; at zero surface potential
    # it is 1 and this reduces to the familiar eps/lambda_D.
    return (permittivity / debye_m) * math.cosh(
        surface_potential_V / (2.0 * thermal_V))


def body() -> None:
    p = read_params()
    channel_code = int(round(p["channel_code"]))
    fermi_level = float(p["fermi_level_eV"])
    ionic_strength = float(p["ionic_strength_mol_per_L"])
    surface_potential = float(p["surface_potential_V"])
    temperature = float(p["temperature_K"])

    channel = CHANNELS.get(channel_code)
    if channel is None:
        emit({
            "ok": True,
            "engine_version": engine_version(),
            "observable": {"name": "series_interfacial_capacitance_F_per_m2",
                           "value": None, "unit": "F/m^2",
                           "uncertainty": {"kind": "not_established",
                                           "basis": "the solver was not invoked"}},
            # Listing the whole accepted set was useful at five channels and is a 300 kB
            # string at seven thousand. The pinned five are named; the rest are found by
            # formula rather than by reading them all out.
            "gates": [gate("channel_is_in_the_accepted_set", "envelope", False,
                           f"channel_code={channel_code} is not in the library, which "
                           f"carries {len(CHANNELS)} channels on codes 0-{max(CHANNELS)}. "
                           f"The pinned ones are " + ", ".join(
                               f"{code}={CHANNELS[code]['name']}"
                               for code in sorted(BUILTIN_CHANNEL_CODES))
                           + ". The rest are imported band parameters; look one up with "
                             "`_sheet_library.find` on the structure side or read "
                             "workers/_sheet_library_channels.tsv")],
            "diagnostics": {"solver_invoked": False},
        })
        return

    valleys, valleys_established = valley_degeneracy_of(channel)
    c_q, c_q_form = quantum_capacitance(channel, fermi_level, valleys, temperature)
    c_diffuse = diffuse_capacitance(ionic_strength, surface_potential, temperature)
    # The double layer is itself a series pair: the compact Stern layer and the diffuse one.
    c_dl = 1.0 / (1.0 / c_diffuse + 1.0 / STERN_CAPACITANCE_F_PER_M2)
    c_total = c_dl if math.isinf(c_q) else 1.0 / (1.0 / c_dl + 1.0 / c_q)

    thermal_V = BOLTZMANN_J_PER_K * temperature / ELEMENTARY_CHARGE_C
    permittivity = WATER_RELATIVE_PERMITTIVITY * VACUUM_PERMITTIVITY_F_PER_M
    n_bulk = ionic_strength * 1000.0 * AVOGADRO
    debye_nm = 1e9 * math.sqrt(permittivity * BOLTZMANN_J_PER_K * temperature /
                               (2.0 * n_bulk * ELEMENTARY_CHARGE_C ** 2))

    limiting = "quantum" if (not math.isinf(c_q) and c_q < c_dl) else "double layer"
    declared_scalar = 0.2

    gates = [
        gate("channel_is_in_the_accepted_set", "envelope", True,
             f"{channel['name']}: {channel['note']}"),
        # A series capacitance is smaller than either term. This is arithmetic, but it is
        # the arithmetic the declared scalar violates.
        gate("the_series_total_is_below_both_terms", "physical",
             c_total <= c_dl + 1e-12 and (math.isinf(c_q) or c_total <= c_q + 1e-12),
             f"C_total = {c_total:.4g} F/m^2 against C_dl = {c_dl:.4g} and C_q = "
             f"{'infinite' if math.isinf(c_q) else f'{c_q:.4g}'}. Two capacitors in series "
             f"are always smaller than the smaller of them, and the {limiting} term is the "
             f"limiting one here"),
        # The metallic branch is the engine's own check that it reproduces what the studies
        # currently assume, rather than merely disagreeing with it.
        gate("the_metallic_limit_reproduces_the_declared_scalar", "numerical",
             channel["band"] != "metallic" or abs(c_total - declared_scalar) < 0.5 * declared_scalar,
             f"on a metallic gate this engine returns {c_total:.4g} F/m^2 against the "
             f"{declared_scalar} F/m^2 that `chemfet_transduction` declares by default. The "
             f"existing studies are recovered as the infinite-density-of-states limit, not "
             f"contradicted. On a 2-D channel the same calculation returns much less, and "
             f"that difference is this engine's entire content"),
        gate("the_debye_length_matches_the_solution_chemistry_engine", "numerical",
             abs(debye_nm - 0.304 / math.sqrt(max(ionic_strength, 1e-12))) <
             0.05 * max(debye_nm, 1e-12),
             f"lambda_D = {debye_nm:.4f} nm against the 0.304/sqrt(I) rule for a 1:1 "
             f"electrolyte, {0.304 / math.sqrt(max(ionic_strength, 1e-12)):.4f} nm. This is "
             f"the same quantity `solution_chemistry` publishes, computed independently "
             f"here, so a disagreement between the two engines is visible"),
        gate("the_quantum_term_is_physically_sized", "physical",
             math.isinf(c_q) or 1e-4 < c_q < 10.0,
             f"C_q = {'infinite' if math.isinf(c_q) else f'{c_q:.4g}'} F/m^2. Measured "
             f"graphene quantum capacitance is 1-10 uF/cm^2 near the Dirac point and a "
             f"semiconducting monolayer is tens; outside 1e-4 to 10 F/m^2 the band "
             f"parameters are not describing a monolayer"),
    ]

    # Everything below is added ONLY when the table did not establish a valley degeneracy.
    # An entry that carries one produces exactly the gates, secondaries and diagnostics it
    # produced before this branch existed, byte for byte, which is what lets the retained
    # records of `studies/rgo_fet_channel_selection` still verify.
    bounded = None
    if channel["band"] == "parabolic" and not valleys_established:
        bounded, _ = quantum_capacitance(channel, fermi_level,
                                         VALLEY_DEGENERACY_UPPER_BOUND)
        bounded_total = 1.0 / (1.0 / c_dl + 1.0 / bounded)
        gates.append({
            "name": "the_valley_degeneracy_is_established_by_the_table",
            "kind": "envelope", "status": "warning",
            "detail": (
                f"{channel['name']} carries an effective mass and no valley degeneracy, so "
                f"g_v = {DEFAULT_VALLEY_DEGENERACY} is DECLARED here, not read. The source "
                f"of the mass publishes no valley count -- that number is the size of the "
                f"orbit of the band-edge k-point under the point group, and the k-point is "
                f"not in the bulk table the mass came from -- so it is recorded as unknown "
                f"rather than guessed. C_q is LINEAR in g_v: at the assumed 1 it is "
                f"{c_q:.4g} F/m^2 and the series total {c_total:.4g}; at the largest value "
                f"a two-dimensional layer group admits, {VALLEY_DEGENERACY_UPPER_BOUND}, "
                f"they are {bounded:.4g} and {bounded_total:.4g}. The series total moves by "
                f"{abs(bounded_total - c_total) / max(c_total, 1e-30) * 100:.1f} % across "
                f"that whole range, because the double layer is the limiting term at both "
                f"ends. Assuming 1 is the OPTIMISTIC end for a sensor: it gives the "
                f"smallest capacitance and so the largest gate shift"),
        })

    if channel["band"] == "linear" and abs(fermi_level) < 1e-6:
        gates.append({
            "name": "the_fermi_level_is_off_the_dirac_point",
            "kind": "numerical", "status": "warning",
            "detail": ("E_F is at the Dirac point exactly, where a linear band has zero "
                       "density of states and C_q vanishes, so the series total is zero and "
                       "the gate shift diverges. Real devices sit tens of meV away because "
                       "of disorder-induced electron-hole puddles; supply that offset "
                       "rather than the ideal zero"),
        })

    secondary = [
        {"name": "quantum_capacitance_F_per_m2",
         "value": None if math.isinf(c_q) else c_q, "unit": "F/m^2"},
        {"name": "double_layer_capacitance_F_per_m2", "value": c_dl, "unit": "F/m^2"},
        {"name": "diffuse_layer_capacitance_F_per_m2", "value": c_diffuse, "unit": "F/m^2"},
        {"name": "stern_capacitance_F_per_m2", "value": STERN_CAPACITANCE_F_PER_M2,
         "unit": "F/m^2"},
        {"name": "debye_length_nm", "value": debye_nm, "unit": "nm"},
        {"name": "capacitance_in_uF_per_cm2", "value": c_total * 100.0, "unit": "uF/cm^2"},
        {"name": "ratio_to_the_declared_scalar", "value": c_total / declared_scalar,
         "unit": "-"},
        {"name": "gate_shift_multiplier_versus_declared",
         "value": declared_scalar / c_total if c_total > 0 else None, "unit": "-"},
        {"name": "thermal_voltage_V", "value": thermal_V, "unit": "V"},
    ]
    if bounded is not None:
        secondary.extend([
            {"name": "quantum_capacitance_at_valley_degeneracy_6_F_per_m2",
             "value": bounded, "unit": "F/m^2"},
            {"name": "series_capacitance_at_valley_degeneracy_6_F_per_m2",
             "value": 1.0 / (1.0 / c_dl + 1.0 / bounded), "unit": "F/m^2"},
        ])

    diagnostics = {
        "secondary_observables": secondary,
        "solver_invoked": True,
        "solver": engine_version(),
        "channel": channel["name"],
        "band_model": channel["band"],
        "quantum_capacitance_closed_form": c_q_form,
        "limiting_term": limiting,
    }
    if bounded is not None:
        diagnostics["valley_degeneracy"] = {
            "used": valleys,
            "source": "declared default; the table does not establish one",
            "upper_bound_reported": VALLEY_DEGENERACY_UPPER_BOUND,
        }

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "series_interfacial_capacitance_F_per_m2",
            "value": c_total,
            "unit": "F/m^2",
            "uncertainty": {
                "kind": "not_established",
                "basis": (
                    "this is a closed-form series combination, so it has no discretization "
                    "or sampling error to bound. What it does carry is the declared Stern "
                    "capacitance at 25 uF/cm^2, which is a molecular-scale property no "
                    "continuum model predicts and which published values place between 20 "
                    "and 40; that spans the double-layer term by about a third and the "
                    "series total by less, because on a 2-D channel the quantum term is the "
                    "limiting one. The band parameters carry their own literature spread, "
                    "and the engine publishes C_q separately so a caller can see how much "
                    "of the answer is theirs"),
            },
        },
        "gates": gates,
        "diagnostics": diagnostics,
    })


if __name__ == "__main__":
    guard_main(body)
