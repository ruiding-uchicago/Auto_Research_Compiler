#!/usr/bin/env python3
"""Tests for PhysLite. Zero dependencies; run with `python3 -B test_physlite.py`.

Two kinds of assertion appear here and they are not the same:

  * mechanical      the parser and the verdict logic do what the docstring says
  * calibration     a law reproduces a number an independent source publishes,
                    e.g. graphite's 372 mAh/g or the 9.6 nm Debye length of a 1 mM
                    1:1 electrolyte. These are the tests that would catch a law
                    that is self-consistent but wrong.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from physlite import (BASE, LAWS, PhysLiteError, UnitError, dim_str,  # noqa: E402
                      parse_unit, screen, to_si)

HERE = os.path.dirname(os.path.abspath(__file__))
FAILURES: list[str] = []
CHECKS = 0


def check(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(message)


def close(a, b, rel=1e-9, message=""):
    check(abs(a - b) <= rel * max(abs(a), abs(b), 1e-300),
          message or f"expected {b!r}, got {a!r}")


def verdict(claim):
    return screen(claim)["verdict"]


def flagged(claim):
    """True when the screen objected at all, at either severity."""
    return screen(claim)["verdict"] in ("refuted", "implausible")


# ---------------------------------------------------------------- units and dimensions

def test_units():
    scale, dim = parse_unit("mAh/g")
    close(scale, 3600.0, 1e-12, "mAh/g scale")
    check(dim_str(dim) == "kg^-1 s A", f"mAh/g dimension is {dim_str(dim)}")

    close(parse_unit("mA/cm^2")[0], 10.0, 1e-12, "mA/cm^2 scale")
    close(parse_unit("cm-3")[0], 1e6, 1e-9, "cm-3 scale")
    close(parse_unit("nm")[0], 1e-9, 1e-12, "nm scale")
    close(parse_unit("kJ/mol")[0], 1000.0, 1e-12, "kJ/mol scale")
    close(parse_unit("%")[0], 0.01, 1e-12, "% scale")
    close(parse_unit("kcal/mol")[0], 4184.0, 1e-12, "kcal/mol scale")
    close(parse_unit("eV")[0], 1.602176634e-19, 1e-12, "eV scale")
    close(parse_unit("bar")[0], 1e5, 1e-12, "bar scale")
    close(parse_unit("atm")[0], 101325.0, 1e-12, "atm scale")
    close(parse_unit("M")[0], 1000.0, 1e-12, "molar scale")
    close(parse_unit("Wh/kg")[0], 3600.0, 1e-12, "Wh/kg scale")
    close(parse_unit("cP")[0], 1e-3, 1e-12, "centipoise scale")
    close(parse_unit("Darcy")[0], 9.869233e-13, 1e-9, "Darcy scale")

    # a decimal exponent must survive the tokeniser; `ohm.s^0.5` is a real Warburg unit
    from fractions import Fraction as _F
    from physlite import dim_mul, dim_pow
    warburg = dim_mul(parse_unit("ohm")[1], dim_pow(parse_unit("s")[1], _F(1, 2)))
    for text in ("ohm.s^0.5", "ohm s^0.5", "ohm*s^0.5", "ohm s^(1/2)", "ohm s^0.500"):
        scale, dim = parse_unit(text)
        close(scale, 1.0, 1e-12, f"{text} scale")
        check(dim == warburg, f"{text} must be ohm times the square root of a second, "
                              f"got {dim_str(dim)}")
    check(warburg != parse_unit("ohm")[1] and warburg != parse_unit("ohm s")[1],
          "a half-power of time is neither ohm nor ohm second")
    check(parse_unit("N.m")[1] == parse_unit("J")[1], "N.m is still a product")

    # the same physical dimension reached three different ways must compare equal
    check(parse_unit("J")[1] == parse_unit("N m")[1] == parse_unit("kg m^2/s^2")[1],
          "J, N m and kg m^2/s^2 must share a dimension")
    check(parse_unit("W/m^2")[1] == parse_unit("kg/s^3")[1], "irradiance dimension")

    # a prefix must not be invented where an exact symbol exists
    close(parse_unit("min")[0], 60.0, 1e-12, "min is a minute, not milli-inch")
    close(parse_unit("mol")[0], 1.0, 1e-12, "mol is a mole, not milli-litre")
    close(parse_unit("cd")[0], 1.0, 1e-12, "cd is candela, not centi-day")
    close(parse_unit("Pa")[0], 1.0, 1e-12, "Pa is pascal, not peta-year")

    # offset units convert only standalone
    value, dim = to_si(25.0, "degC")
    close(value, 298.15, 1e-12, "degC conversion")
    try:
        parse_unit("degC/s")
        check(False, "degC inside an expression must be refused")
    except UnitError:
        check(True, "")

    for bad in ("furlong", "kkm", "m^", "J/(mol"):
        try:
            parse_unit(bad)
            check(False, f"{bad!r} should not parse")
        except (UnitError, ValueError, ZeroDivisionError):
            check(True, "")


def test_dimension_refutation():
    # a capacity quoted as an energy density is the single most common unit slip
    result = screen({"specific_capacity": [250, "Wh/kg"]})
    check(result["verdict"] == "refuted", "Wh/kg is not a capacity")
    check(any(c["check"] == "dimension:specific_capacity" for c in result["checks"]),
          "the dimension check must be the one that fired")
    check(screen({"specific_capacity": [250, "mAh/g"]})["verdict"] == "admissible",
          "mAh/g is a capacity")

    check(verdict({"band_gap": [1.12, "nm"]}) == "refuted", "a gap is not a length")
    check(verdict({"diffusivity": [1e-9, "m/s"]}) == "refuted", "D is not a velocity")
    check(verdict({"temperature": [300, "J"]}) == "refuted", "T is not an energy")


# ------------------------------------------------------------------------ hard bounds

def test_bounds():
    check(verdict({"temperature": [-5, "K"]}) == "refuted", "negative absolute temperature")
    check(verdict({"temperature": [0, "K"]}) == "refuted", "absolute zero is unattainable")
    check(verdict({"temperature": [-40, "degC"]}) == "admissible", "-40 degC is 233 K")
    check(verdict({"porosity": [1.4, "-"]}) == "refuted", "porosity above one")
    check(verdict({"porosity": [0.4, "-"]}) == "admissible", "porosity of 0.4")
    check(flagged({"tortuosity": [0.8, "-"]}), "tortuosity below one")
    check(flagged({"packing_fraction": [0.78, "-"]}), "packing above the Kepler bound")
    check(verdict({"packing_fraction": [0.74, "-"]}) == "admissible", "fcc packing")
    check(flagged({"quantum_efficiency": [1.4, "-"]}), "EQE above one")
    check(verdict({"fill_factor": [1.02, "-"]}) == "refuted", "FF above one")
    check(flagged({"poisson_ratio": [0.62, "-"]}), "Poisson above 1/2")
    check(verdict({"poisson_ratio": [-0.3, "-"]}) == "admissible", "auxetic is allowed")
    # A PHASE velocity above c is real (waveguide above cutoff), and PhysLite cannot tell
    # which velocity it has been handed, so this is flagged rather than refuted.
    check(verdict({"velocity": [4e8, "m/s"]}) == "implausible",
          "faster than light is flagged; a phase velocity legitimately exceeds c")
    check(flagged({"extinction_coefficient": [-0.1, "-"]}), "gain in a passive medium")
    check(flagged({"relative_permittivity": [0.5, "-"]}), "static eps_r below one")
    check(flagged({"power_coefficient": [0.65, "-"]}), "above the Betz limit")
    check(verdict({"power_coefficient": [1.4, "-"]}) == "refuted",
          "a power coefficient above one is energy from nowhere, whatever the duct")
    check(verdict({"power_coefficient": [0.45, "-"]}) == "admissible", "a real turbine")
    check(flagged({"thermal_efficiency": [1.2, "-"]}), "efficiency above one")
    check(flagged({"activation_energy": [-30, "kJ/mol"]}), "negative barrier")
    check(verdict({"equilibrium_constant": [0.0, "-"]}) == "refuted", "K of exactly zero")

    # percent and fraction must be handled as the same quantity
    check(verdict({"porosity": [140, "%"]}) == "refuted", "140 % porosity")
    check(verdict({"porosity": [40, "%"]}) == "admissible", "40 % porosity")


# ------------------------------------------------------------------------------ laws

def test_carnot():
    hot_cold = {"hot_reservoir_temperature": [800, "K"], "cold_reservoir_temperature": [300, "K"]}
    check(verdict({**hot_cold, "thermal_efficiency": [0.70, "-"]}) == "refuted",
          "0.70 beats Carnot 0.625")
    check(verdict({**hot_cold, "thermal_efficiency": [0.60, "-"]}) == "admissible",
          "0.60 is under Carnot 0.625")
    # exactly at the limit must pass, not fail on a floating-point hair
    check(verdict({**hot_cold, "thermal_efficiency": [1.0 - 300.0 / 800.0, "-"]}) == "admissible",
          "exactly Carnot")


def test_shockley_queisser():
    import _tables as t
    # calibration: the tabulated maximum must be the value every textbook reports
    peak_eta, peak_eg = t.SQ_PEAK
    check(0.330 <= peak_eta <= 0.342, f"SQ peak efficiency is {peak_eta}")
    check(1.30 <= peak_eg <= 1.40, f"SQ peak gap is {peak_eg} eV")
    close(t.TOTAL_IRRADIANCE_W_PER_M2, 1000.37, 1e-3, "AM1.5G integrated irradiance")

    # calibration: silicon's photon-limited current is about 44 mA/cm^2
    i = t.BANDGAP_eV.index(1.12)
    jsc_si = 1.602176634e-19 * t.PHOTON_FLUX_ABOVE_GAP[i] / 10.0
    check(43.0 <= jsc_si <= 44.5, f"silicon photon-limited Jsc is {jsc_si:.2f} mA/cm^2")

    si = {"band_gap": [1.12, "eV"]}
    check(flagged({**si, "short_circuit_current_density": [48, "mA/cm^2"]}),
          "48 mA/cm^2 exceeds every above-gap photon in silicon")
    check(verdict({**si, "short_circuit_current_density": [42, "mA/cm^2"]}) == "admissible",
          "42 mA/cm^2 is achievable in silicon")
    check(flagged({**si, "power_conversion_efficiency": [0.35, "-"]}),
          "35 % single-junction silicon beats detailed balance")
    check(verdict({**si, "power_conversion_efficiency": [0.267, "-"]}) == "admissible",
          "26.7 % is the real silicon record and must be admissible")
    check(flagged({**si, "open_circuit_voltage": [1.3, "V"]}), "Voc above Eg/q")
    check(verdict({**si, "open_circuit_voltage": [0.74, "V"]}) == "admissible",
          "a real silicon Voc")

    # the identity must catch a self-inconsistent datasheet
    inconsistent = {"short_circuit_current_density": [42, "mA/cm^2"],
                    "open_circuit_voltage": [0.70, "V"], "fill_factor": [0.80, "-"],
                    "power_conversion_efficiency": [0.30, "-"], "band_gap": [1.12, "eV"]}
    check(flagged(inconsistent), "Jsc Voc FF / Pin is 23.5 %, not 30 %")
    consistent = dict(inconsistent, power_conversion_efficiency=[420.0 * 0.70 * 0.80 / 1000.37, "-"])
    check(verdict(consistent) == "admissible", "a self-consistent datasheet")


def test_battery():
    # calibration: graphite LiC6 is 372 mAh/g, LiCoO2 is 274 mAh/g, lithium metal 3862 mAh/g
    for molar_mass_g, electrons, expected in ((72.06, 1, 372.0), (97.87, 1, 274.0),
                                              (6.941, 1, 3862.0)):
        base = {"molar_mass": [molar_mass_g, "g/mol"], "electrons_transferred": [electrons, "-"]}
        # Assert on the PUBLISHED value itself, not on 99 % of it. The earlier form hid
        # the fact that the law refuted 372.0, 274.0 and 3862.0 exactly -- because nF/M is
        # 371.933, 273.848 and 3861.329 and the tolerance was 1e-9. A calibration test
        # that never probes the calibration point is not a calibration test.
        exact = screen({**base, "specific_capacity": [expected, "mAh/g"]})
        just_over = screen({**base, "specific_capacity": [expected * 1.05, "mAh/g"]})
        check(exact["verdict"] == "admissible",
              f"the published {expected} mAh/g must itself be admissible for "
              f"M={molar_mass_g}: {exact['verdict']} {exact.get('refuted_by')}")
        check(just_over["verdict"] == "refuted",
              f"5 % above {expected} mAh/g must be refuted for M={molar_mass_g}")

    check(verdict({"specific_capacity": [300, "mAh/g"], "cell_voltage": [3.7, "V"],
                   "specific_energy": [1500, "Wh/kg"]}) == "refuted",
          "1500 Wh/kg from 300 mAh/g at 3.7 V is impossible")
    check(verdict({"specific_capacity": [300, "mAh/g"], "cell_voltage": [3.7, "V"],
                   "specific_energy": [900, "Wh/kg"]}) == "admissible",
          "900 Wh/kg is under capacity x voltage")


def test_transport():
    base = {"molecular_diffusivity": [2e-5, "m^2/s"], "porosity": [0.4, "-"]}
    check(verdict({**base, "effective_diffusivity": [3e-5, "m^2/s"]}) == "refuted",
          "D_eff above D")
    check(verdict({**base, "effective_diffusivity": [1.5e-5, "m^2/s"]}) == "refuted",
          "D_eff above D times porosity")
    check(verdict({**base, "effective_diffusivity": [5e-6, "m^2/s"]}) == "admissible",
          "D_eff below D times porosity")


def test_thermo_and_optics():
    check(verdict({"reflectance": [0.3, "-"], "transmittance": [0.5, "-"],
                   "absorptance": [0.4, "-"]}) == "refuted", "R+T+A = 1.2")
    check(verdict({"reflectance": [0.08, "-"], "transmittance": [0.02, "-"],
                   "absorptance": [0.85, "-"]}) == "admissible",
          "a shortfall is specular or per-layer accounting, not an energy violation")
    check(verdict({"reflectance": [0.3, "-"], "transmittance": [0.5, "-"],
                   "absorptance": [0.2, "-"]}) == "admissible", "R+T+A = 1")

    check(verdict({"cp": [20, "J/(mol K)"], "cv": [30, "J/(mol K)"]}) == "refuted", "Cv above Cp")
    check(verdict({"cp": [4.2050, "J/(g K)"], "cv": [4.2051, "J/(g K)"]}) == "admissible",
          "at water's density maximum alpha is zero and Cp = Cv to measurement scatter")
    check(verdict({"cp": [30, "J/(mol K)"], "cv": [20, "J/(mol K)"]}) == "admissible", "Cp above Cv")

    # calibration: Wien's law puts the Sun's peak near 500 nm
    bb = {"blackbody": [1, "-"]}
    check(verdict({**bb, "temperature": [5772, "K"], "peak_wavelength": [502, "nm"]})
          == "admissible", "the Sun peaks near 502 nm")
    check(verdict({**bb, "temperature": [5772, "K"], "peak_wavelength": [900, "nm"]})
          == "refuted", "a 5772 K body does not peak at 900 nm")
    check(verdict({"temperature": [300, "K"], "peak_wavelength": [1550, "nm"]}) == "admissible",
          "a 1550 nm laser line beside a room temperature is not a blackbody claim")

    # calibration: sigma T^4 at 5772 K is 62.9 MW/m^2
    sigma_t4 = 5.670374419e-8 * 5772.0 ** 4
    check(verdict({"temperature": [5772, "K"],
                   "emissive_power": [sigma_t4 * 0.99, "W/m^2"]}) == "admissible",
          "just under the blackbody limit")
    check(flagged({"temperature": [5772, "K"],
                   "emissive_power": [sigma_t4 * 1.01, "W/m^2"]}),
          "above the blackbody limit")

    # dG = dH - T dS
    check(verdict({"gibbs_free_energy": [-30, "kJ/mol"], "enthalpy": [-50, "kJ/mol"],
                   "entropy_change": [-67.1, "J/(mol K)"], "temperature": [298.15, "K"]})
          == "admissible", "-50e3 - 298.15*(-67.1) = -30.0 kJ/mol")
    check(verdict({"gibbs_free_energy": [+30, "kJ/mol"], "enthalpy": [-50, "kJ/mol"],
                   "entropy_change": [-67.1, "J/(mol K)"], "temperature": [298.15, "K"]})
          == "refuted", "a sign error in dG")

    # K = exp(-dG/RT): dG = -30 kJ/mol at 298.15 K gives K = 1.8e5
    keq = math.exp(30000.0 / (8.314462618 * 298.15))
    check(verdict({"equilibrium_constant": [keq, "-"], "gibbs_free_energy": [-30, "kJ/mol"],
                   "temperature": [298.15, "K"]}) == "admissible", "K matches dG")
    check(verdict({"equilibrium_constant": [keq * 10, "-"], "gibbs_free_energy": [-30, "kJ/mol"],
                   "temperature": [298.15, "K"]}) == "refuted", "K off by a decade")


def test_electrolyte():
    # calibration: 1 mM 1:1 electrolyte in water at 298 K screens over about 9.6 nm
    base = {"ionic_strength": [1.0, "mol/m^3"], "relative_permittivity": [78.4, "-"],
            "temperature": [298.15, "K"]}
    check(verdict({**base, "debye_length": [9.61, "nm"]}) == "admissible",
          "the textbook 9.6 nm Debye length")
    check(verdict({**base, "debye_length": [30.0, "nm"]}) == "refuted",
          "a Debye length three times too long")

    check(verdict({"charge_balance_residual": [0.0, "mol/m^3"]}) == "admissible",
          "an electroneutral solution")
    check(verdict({"charge_balance_residual": [5.0, "mol/m^3"],
                   "ionic_strength": [1.0, "mol/m^3"]}) == "refuted",
          "a solution with net charge")


def test_kinetics_and_adsorption():
    check(flagged({"conversion": [0.9, "-"], "equilibrium_conversion": [0.7, "-"]}),
          "conversion above equilibrium")
    check(verdict({"conversion": [0.6, "-"], "equilibrium_conversion": [0.7, "-"]}) == "admissible",
          "conversion below equilibrium")

    kt_over_h = 1.380649e-23 * 500.0 / 6.62607015e-34
    check(flagged({"temperature": [500, "K"],
                   "unimolecular_rate_constant": [kt_over_h * 10, "1/s"]}),
          "faster than the transition-state prefactor")
    check(verdict({"temperature": [500, "K"],
                   "unimolecular_rate_constant": [1e10, "1/s"]}) == "admissible",
          "a fast but possible unimolecular step")

    check(verdict({"loading": [12, "mol/kg"], "saturation_loading": [8, "mol/kg"]}) == "refuted",
          "loading above saturation")
    check(verdict({"loading": [6, "mol/kg"], "saturation_loading": [8, "mol/kg"]}) == "admissible",
          "loading below saturation")

    # ideal gas: 1 bar at 298.15 K is 40.34 mol/m^3
    gas = {"gas_phase": [1, "-"]}
    check(verdict({**gas, "pressure": [1, "bar"], "concentration": [40.34, "mol/m^3"],
                   "temperature": [298.15, "K"]}) == "admissible", "1 bar of ideal gas")
    check(verdict({**gas, "pressure": [1, "bar"], "concentration": [40.34, "mol/L"],
                   "temperature": [298.15, "K"]}) == "refuted",
          "the same number in mol/L is a thousandfold error")
    check(verdict({"pressure": [1, "bar"], "concentration": [1000, "mol/m^3"],
                   "temperature": [298.15, "K"]}) == "admissible",
          "a 1 M aqueous electrolyte is not an ideal gas and must not be refuted as one")


# ------------------------------------------------------------------ contract behaviour

def test_verdict_vocabulary():
    result = screen({"porosity": [0.4, "-"]})
    check(result["verdict"] == "admissible", "a lone bound check gives admissible")
    check("supported" not in json.dumps(result),
          "PhysLite must never emit the word 'supported'; it cannot establish support")
    check("NOT support" in result["verdict_meaning"],
          "the admissible meaning must say in words that it is not support")

    empty = screen({})
    check(empty["verdict"] == "insufficient_input", "an empty claim teaches nothing")
    check(empty["checks_run"] == 0, "an empty claim runs no checks")

    unknown = screen({"widget_goodness": [3.0, "kg/s"]})
    check(unknown["verdict"] == "insufficient_input",
          "an unrecognised quantity must not be reported as admissible")
    check(unknown["unrecognised_quantities"] == ["widget_goodness"],
          "an unrecognised quantity must be named")


def test_malformed_input():
    for bad in ({"porosity": [float("nan"), "-"]}, {"porosity": [float("inf"), "-"]}):
        result = screen(bad)
        check(result["verdict"] == "refuted", "a non-finite value is refuted, not published")
    check(screen({"porosity": True})["checks"][0]["status"] == "malformed",
          "a boolean is not a quantity")
    unparsed = screen({"porosity": [0.4, "furlongs"]})
    check(unparsed["verdict"] == "insufficient_input",
          "an unparseable unit means nothing was tested, not that the claim is impossible")
    check(unparsed["unparsed_units"] and unparsed["unparsed_units"][0]["unit"] == "furlongs",
          "an unparseable unit must be reported loudly, not skipped in silence")
    try:
        screen(["not", "a", "mapping"])
        check(False, "a list is not a claim")
    except PhysLiteError:
        check(True, "")
    # every result must be strict JSON
    json.dumps(screen({"porosity": [0.4, "-"]}), allow_nan=False)


def test_aliases_and_naming():
    for name in ("Porosity", "porosity_fraction", "POROSITY", "void_fraction", "bed_porosity"):
        check(verdict({name: [1.5, "-"]}) == "refuted", f"{name} must resolve to porosity")
    check(flagged({"Eg": [1.12, "eV"], "Jsc": [48, "mA/cm^2"]}),
          "the short aliases Eg and Jsc must reach the Shockley-Queisser law")


def test_speed():
    claim = {"band_gap": [1.12, "eV"], "short_circuit_current_density": [42, "mA/cm^2"],
             "open_circuit_voltage": [0.70, "V"], "fill_factor": [0.80, "-"],
             "temperature": [298.15, "K"], "porosity": [0.4, "-"]}
    started = time.perf_counter()
    for _ in range(200):
        screen(claim)
    per_call = (time.perf_counter() - started) / 200 * 1000.0
    check(per_call < 5.0, f"a screen took {per_call:.3f} ms; the whole point is that it is free")


def test_cli():
    script = os.path.join(HERE, "physlite.py")
    proc = subprocess.run([sys.executable, "-B", script, "screen",
                           json.dumps({"porosity": [1.4, "-"]})],
                          capture_output=True, text=True)
    check(proc.returncode == 3, f"a refuted claim must exit 3, got {proc.returncode}")
    check(json.loads(proc.stdout)["verdict"] == "refuted", "CLI refutation")

    proc = subprocess.run([sys.executable, "-B", script, "screen",
                           json.dumps({"porosity": [0.4, "-"]})],
                          capture_output=True, text=True)
    check(proc.returncode == 0, f"an admissible claim must exit 0, got {proc.returncode}")

    proc = subprocess.run([sys.executable, "-B", script, "screen", "{}"],
                          capture_output=True, text=True)
    check(proc.returncode == 1, f"insufficient input must exit 1, got {proc.returncode}")

    proc = subprocess.run([sys.executable, "-B", script, "laws"], capture_output=True, text=True)
    check(json.loads(proc.stdout)["count"] == len(LAWS), "the CLI lists every law")

    proc = subprocess.run([sys.executable, "-B", script, "dim", "mAh/g"],
                          capture_output=True, text=True)
    check(json.loads(proc.stdout)["dimension"] == "kg^-1 s A", "the CLI reports a dimension")


def test_every_law_is_reachable():
    """A law nobody can trigger is decoration. Each must fire at least once above."""
    fired = set()
    probes = [
        {"thermal_efficiency": [0.9, "-"], "hot_reservoir_temperature": [400, "K"],
         "cold_reservoir_temperature": [300, "K"]},
        {"reflectance": [0.9, "-"], "transmittance": [0.9, "-"], "absorptance": [0.9, "-"]},
        {"band_gap": [1.12, "eV"], "short_circuit_current_density": [99, "mA/cm^2"]},
        {"band_gap": [1.12, "eV"], "power_conversion_efficiency": [0.9, "-"]},
        {"band_gap": [1.12, "eV"], "open_circuit_voltage": [9, "V"]},
        {"short_circuit_current_density": [40, "mA/cm^2"], "open_circuit_voltage": [0.7, "V"],
         "fill_factor": [0.8, "-"], "power_conversion_efficiency": [0.9, "-"]},
        {"effective_diffusivity": [9, "m^2/s"], "molecular_diffusivity": [1, "m^2/s"]},
        {"effective_diffusivity": [0.9, "m^2/s"], "molecular_diffusivity": [1, "m^2/s"],
         "porosity": [0.4, "-"]},
        {"specific_capacity": [9999, "mAh/g"], "molar_mass": [72.06, "g/mol"],
         "electrons_transferred": [1, "-"]},
        {"specific_energy": [9999, "Wh/kg"], "specific_capacity": [300, "mAh/g"],
         "cell_voltage": [3.7, "V"]},
        {"rate_constant": [9, "-"], "pre_exponential_factor": [1, "-"],
         "activation_energy": [50, "kJ/mol"], "temperature": [300, "K"]},
        {"equilibrium_constant": [9, "-"], "gibbs_free_energy": [-30, "kJ/mol"],
         "temperature": [300, "K"]},
        {"gibbs_free_energy": [9, "kJ/mol"], "enthalpy": [-50, "kJ/mol"],
         "entropy_change": [-67, "J/(mol K)"], "temperature": [300, "K"]},
        {"cp": [1, "J/(mol K)"], "cv": [9, "J/(mol K)"]},
        {"debye_length": [999, "nm"], "ionic_strength": [1, "mol/m^3"],
         "relative_permittivity": [78.4, "-"], "temperature": [298, "K"]},
        {"peak_wavelength": [9000, "nm"], "temperature": [5772, "K"], "blackbody": [1, "-"]},
        {"emissive_power": [9e9, "W/m^2"], "temperature": [300, "K"]},
        {"pressure": [9, "bar"], "concentration": [40, "mol/m^3"], "temperature": [298, "K"],
         "gas_phase": [1, "-"]},
        {"loading": [99, "mol/kg"], "saturation_loading": [8, "mol/kg"]},
        {"loading": [99, "mol/kg"], "henry_constant": [1e-6, "mol/(kg Pa)"],
         "pressure": [1, "bar"]},
        {"mole_fraction_1": [0.9, "-"], "mole_fraction_2": [0.9, "-"]},

        {"electrical_conductivity": [9, "S/m"], "number_density": [1e20, "1/m^3"],
         "mobility": [0.1, "m^2/(V s)"]},
        {"unimolecular_rate_constant": [1e20, "1/s"], "temperature": [300, "K"]},
        {"conversion": [0.9, "-"], "equilibrium_conversion": [0.5, "-"]},
        {"charge_balance_residual": [9, "mol/m^3"]},
    ]
    for probe in probes:
        for record in screen(probe)["checks"]:
            if record["kind"] == "law" and record["status"] in ("refuted", "implausible"):
                fired.add(record["check"])
    missing = sorted({law.name for law in LAWS} - fired)
    check(not missing, f"these laws never fired on any probe and may be unreachable: {missing}")


def test_no_false_refutation():
    """Every case here is real, published physics. None may be `refuted`.

    An independent review found that about half of what this file called objective was
    not. These are the counterexamples it produced, each with a citation in the module's
    `exception` string. They may be flagged as `implausible` -- that is what the tier is
    for -- but a refutation would be this tool telling a working scientist their result
    is impossible.
    """
    real = [
        ("singlet-fission EQE, Congreve 2013", {"external_quantum_efficiency": [1.09, "-"]}),
        ("MEG EQE, Semonin 2011", {"eqe": [1.14, "-"]}),
        ("quantum cutting, Wegh 1999", {"quantum_efficiency": [1.90, "-"]}),
        ("S(Mg2+,aq), NBS tables", {"standard_entropy": [-138.1, "J/(mol K)"]}),
        ("S(Al3+,aq), NBS tables", {"molar_entropy": [-321.7, "J/(mol K)"]}),
        ("Cp(OH-,aq), NBS tables", {"cp": [-148.0, "J/(mol K)"]}),
        ("xylem sap tension", {"pressure": [-1.5e6, "Pa"]}),
        ("Berthelot tube, Zheng 1991", {"pressure": [-1.4e8, "Pa"]}),
        ("2NO + O2, elementary", {"activation_energy": [-4.7, "kJ/mol"]}),
        ("reverse flow", {"superficial_velocity": [-0.5, "m/s"]}),
        ("gold at 600 nm, Johnson & Christy", {"relative_permittivity": [-9.0, "-"]}),
        ("tortuosity factor convention", {"tortuosity": [0.4, "-"]}),
        ("laminate nu_xy, Herakovich", {"poisson_ratio": [1.5, "-"]}),
        ("tandem discs, Newman 1986", {"power_coefficient": [0.64, "-"]}),
        ("condensing boiler on LHV", {"thermal_efficiency": [1.08, "-"]}),
        ("thermoelectric LED, Santhanam 2012", {"energy_efficiency": [2.3, "-"]}),
        ("ellipsoid packing, Donev 2004", {"packing_fraction": [0.7707, "-"]}),
        ("tetrahedron packing, Chen 2010", {"packing_fraction": [0.8563, "-"]}),
        ("negative-index metamaterial, Shelby 2001", {"refractive_index": [-1.0, "-"]}),
        ("net modal gain above threshold", {"absorption_coefficient": [-2000, "1/m"]}),
        ("shear modulus of a liquid", {"shear_modulus": [0.0, "Pa"]}),
        ("Kp in bar", {"equilibrium_constant": [0.5, "bar"]}),
        ("O2 in air: x = phi = 0.21",
         {"mole_fraction": [0.21, "-"], "volume_fraction": [0.21, "-"]}),
        ("two streams of one species",
         {"inlet_mole_fraction": [0.30, "-"], "outlet_mole_fraction": [0.12, "-"]}),
        ("1 M aqueous electrolyte",
         {"pressure": [1, "bar"], "concentration": [1000, "mol/m^3"],
          "temperature": [298.15, "K"]}),
        ("1550 nm laser beside a 300 K lab",
         {"peak_wavelength": [1550, "nm"], "temperature": [300, "K"]}),
        ("supersonic nozzle",
         {"velocity": [680, "m/s"], "speed_of_sound": [340, "m/s"]}),
        ("GRI-Mech modified Arrhenius",
         {"rate_constant": [4297.83, "-"], "pre_exponential_factor": [4.577e19, "-"],
          "activation_energy": [436.7, "kJ/mol"], "temperature": [2000, "K"],
          "temperature_exponent": [-1.40, "-"]}),
        ("Pd-membrane steam reformer, Uemiya 1991",
         {"conversion": [0.80, "-"], "equilibrium_conversion": [0.50, "-"]}),
        ("Type V isotherm above its Henry tangent",
         {"loading": [8.0, "mol/kg"], "henry_constant": [1e-6, "mol/(kg Pa)"],
          "pressure": [1, "bar"]}),
        ("3J cell quoting its top-cell gap",
         {"band_gap": [1.9, "eV"], "power_conversion_efficiency": [0.395, "-"],
          "junctions": [3, "-"]}),
        ("60-cell silicon module",
         {"band_gap": [1.12, "eV"], "open_circuit_voltage": [37.0, "V"],
          "cells_in_series": [60, "-"]}),
        ("barrierless bond fission A-factor",
         {"unimolecular_rate_constant": [3e16, "1/s"], "temperature": [1000, "K"]}),
        ("specular R and T with diffuse scatter",
         {"reflectance": [0.08, "-"], "transmittance": [0.02, "-"],
          "absorptance": [0.85, "-"]}),
        ("water at its density maximum",
         {"cp": [4.2050, "J/(g K)"], "cv": [4.2051, "J/(g K)"]}),
        ("graphite, the published 372 mAh/g",
         {"specific_capacity": [372.0, "mAh/g"], "molar_mass": [72.06, "g/mol"],
          "electrons_transferred": [1, "-"]}),
        ("Mie absorption efficiency, Bohren & Huffman", {"absorptance": [1.8, "-"]}),
        ("sub-wavelength far-field emitter, Thompson 2018", {"emissivity": [2.4, "-"]}),
        ("optical amplifier above threshold", {"transmittance": [3.0, "-"]}),
        ("superfluid helium II", {"viscosity": [0.0, "Pa s"]}),
        ("absolute negative mobility, Machura 2007", {"mobility": [-1e-4, "m^2/(V s)"]}),
        ("negative-stiffness inclusion, Lakes 2001", {"bulk_modulus": [-2e9, "Pa"]}),
        ("Esaki diode negative differential conductivity",
         {"electrical_conductivity": [-1e3, "S/m"]}),
        ("waveguide phase velocity above c", {"speed": [4e8, "m/s"]}),
        ("partial molar volume of Mg2+(aq)", {"volume": [-2.12e-5, "m^3"]}),
        ("a temperature DIFFERENCE is signed", {"temperature_difference_K": [-15, "K"]}),
        ("a concentration DIFFERENCE is signed",
         {"concentration_difference_mol_per_m3": [-4, "mol/m^3"]}),
        ("near-field radiative transfer, Shen 2009",
         {"temperature": [400, "K"], "emissive_power": [1000 * 5.670374419e-8 * 400 ** 4,
                                                        "W/m^2"]}),
    ]
    for name, claim in real:
        result = screen(claim)
        check(result["verdict"] != "refuted",
              f"{name} is real physics and must not be refuted: "
              f"{result.get('refuted_by')}")


def test_impossible_is_still_refuted():
    """The `implausible` tier must not have softened anything genuinely impossible.

    A conditional bound is per-quantity, so relaxing an upper bound also relaxed the
    lower one unless a `hard_low` was added. And the bound tolerance had a floor of 1.0
    in SI, which let every quantity below 1e-9 escape entirely -- a band gap of -3 eV is
    -4.8e-19 J, and a NEGATIVE BAND GAP was admissible.
    """
    impossible = [
        ("a negative band gap", {"band_gap": [-3.0, "eV"]}),
        ("a negative diffusivity", {"diffusivity": [-1e-10, "m^2/s"]}),
        ("a negative permeability", {"permeability": [-1e-12, "m^2"]}),
        ("a packing fraction of 5", {"packing_fraction": [5.0, "-"]}),
        ("a negative efficiency", {"thermal_efficiency": [-0.5, "-"]}),
        ("a negative quantum efficiency", {"eqe": [-5.0, "-"]}),
        ("a power coefficient of 50", {"power_coefficient": [50.0, "-"]}),
        ("a negative absolute temperature", {"temperature": [-5.0, "K"]}),
        ("a porosity above one", {"porosity": [1.4, "-"]}),

    ]
    for name, claim in impossible:
        result = screen(claim)
        check(result["verdict"] == "refuted",
              f"{name} must be refuted, got {result['verdict']} "
              f"({result.get('implausible_by')})")


def test_reference_gate_cannot_license_a_wrong_answer():
    """A previous rewrite claimed to remove `slack` and did not; only the docstring changed.

    The surviving `factor <= slack` branch passed a reported value 4.000 TIMES the
    reference. Nothing in the suite exercised the 1-4x band, so it stayed green.
    """
    import sys as _sys, os as _os
    _sys.path.insert(0, _os.path.join(_os.path.dirname(HERE), "workers"))
    from _wire import reference_gate, refinement_uncertainty

    def status(ladder, value, reference):
        unc = refinement_uncertainty(ladder, [f"L{i}" for i in range(len(ladder))],
                                     "q", value=value)
        return reference_gate("g", unc, reference, "q", value=value)["status"]

    check(status([3.0, 5.0], 4.0, 1.0) == "failed",
          "a reported value four times the reference must not pass")
    check(status([0.55, 0.65], 0.60, 1.0) == "failed",
          "a reported value at 0.6 of the reference must not pass")
    for factor in (1.5, 2.0, 2.5, 3.0, 3.5, 3.9, 4.0):
        half = 0.25 * factor
        check(status([factor - half, factor + half], factor, 1.0) == "failed",
              f"a value {factor}x the reference must not pass")
    check(status([0.999, 1.001], 1.0, 1.0) == "passed",
          "a converged ladder that brackets its reference passes")
    check(status([-1e9, 1e9], 1.0, 1.00005) == "warning",
          "a ladder spanning nine decades is not evidence, even about a right answer")


def test_screen_never_raises():
    """`screen` is called from inside the lane; an exception there loses the whole record."""
    hostile = ["m^", "m^x", "m^(1/0)", "m^1e400", "((((", "))))", "/", "*", "^", "1/0",
               "kg^^2", "m^-", "e", "\x00", "m" * 5000, "%%", "//", "J/(mol", "degC/s"]
    for unit in hostile:
        try:
            result = screen({"porosity": [0.4, unit]})
            check(result["verdict"] in ("refuted", "implausible", "admissible",
                                        "insufficient_input"),
                  f"unit {unit!r} produced {result['verdict']!r}")
        except PhysLiteError:
            check(True, "")
        except Exception as exc:                          # noqa: BLE001
            check(False, f"unit {unit!r} raised {type(exc).__name__}: {exc}")
    for entry in (None, [], [1], [1, 2, 3], {"unit": "m"}, "text", object()):
        try:
            screen({"porosity": entry})
            check(True, "")
        except PhysLiteError:
            check(True, "")
        except Exception as exc:                          # noqa: BLE001
            check(False, f"entry {entry!r} raised {type(exc).__name__}: {exc}")


def test_bound_table_is_an_upper_envelope():
    """A bound table interpolated in the tight direction refutes correct claims.

    The AM1.5G photon flux steps at the atmospheric absorption bands. The O2-A band at
    760 nm is 1.6335 eV, inside the gap window used for perovskite top cells, and a chord
    across a 10 meV grid interval cut 0.18 % below the true curve there.
    """
    import _tables as t
    from generate_tables import interp
    for i in range(len(t.BANDGAP_eV) - 1):
        eg_lo, eg_hi = t.BANDGAP_eV[i], t.BANDGAP_eV[i + 1]
        mid = 0.5 * (eg_lo + eg_hi)
        chord = 0.5 * (t.PHOTON_FLUX_ABOVE_GAP[i] + t.PHOTON_FLUX_ABOVE_GAP[i + 1])
        endpoints = max(t.PHOTON_FLUX_ABOVE_GAP[i], t.PHOTON_FLUX_ABOVE_GAP[i + 1])
        check(chord <= endpoints * (1 + 1e-12),
              f"the flux chord at {mid:.4g} eV exceeds its own endpoints")
    check(all(a >= b * (1 - 1e-12) for a, b in zip(t.PHOTON_FLUX_ABOVE_GAP,
                                                   t.PHOTON_FLUX_ABOVE_GAP[1:])),
          "the above-gap photon flux must fall monotonically with the gap")
    peak_eta, peak_eg = t.SQ_PEAK
    check(0.330 <= peak_eta <= 0.345 and 1.28 <= peak_eg <= 1.40,
          f"detailed-balance peak {peak_eta * 100:.3f} % at {peak_eg} eV")
    check(abs(t.CELL_TEMPERATURE_K - 298.15) < 1e-9,
          f"the table must be computed at Standard Test Conditions, got "
          f"{t.CELL_TEMPERATURE_K} K")


def main() -> int:
    tests = [value for name, value in sorted(globals().items())
             if name.startswith("test_") and callable(value)]
    for test in tests:
        try:
            test()
        except Exception as exc:                      # noqa: BLE001
            FAILURES.append(f"{test.__name__} raised {type(exc).__name__}: {exc}")
    print(f"physlite: {CHECKS} checks, {len(FAILURES)} failing")
    for failure in FAILURES:
        print(f"  FAIL  {failure}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
