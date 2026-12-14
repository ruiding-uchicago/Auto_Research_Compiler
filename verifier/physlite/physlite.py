#!/usr/bin/env python3
"""PhysLite — a Tier -1 analytic gate. Zero dependencies, milliseconds, no solver.

The candidate lane answers "is this number consistent with the physics this solver
models", and it costs seconds to minutes per call. A great many proposed numbers can
be killed before any of that runs, using nothing but dimensional analysis and laws
that admit no exceptions. That is what this file does.

PhysLite has four verdicts, and one more is deliberately missing:

    refuted            a law with NO known physical exception is violated. The claim
                       cannot be right, and running a solver on it is a waste of time.
    implausible        a bound was crossed that holds for ordinary materials and devices
                       but has documented real exceptions. Reported loudly; never a
                       contradiction, because the exception may be exactly what the
                       caller is working on.
    admissible         nothing cheap refuted it. THIS IS NOT SUPPORT. It means the
                       claim survived a screen that costs a millisecond.
    insufficient_input nothing applicable could be checked, so nothing was learned.

The `implausible` tier exists because an independent review demonstrated that about half
of what this file originally called objective was not. EQE above 1 is real in singlet
fission (109 %, Congreve 2013) and multiple-exciton generation (114 %, Semonin 2011).
Absolute entropy is negative for tabulated aqueous ions under the H+ convention
(S(Mg2+,aq) = -138.1 J/mol/K). Pressure is negative in xylem and in Berthelot tubes
(-140 MPa, Zheng 1991). Activation energy is negative for 2NO + O2 (-4.7 kJ/mol).
Wall-plug efficiency above 1 was measured at 230 % for a thermoelectrically pumped LED
(Santhanam 2012). The Betz limit is beaten by tandem discs (16/25) and by ducted rotors.
Poisson's ratio is provably unbounded for anisotropic media (Ting 2005). Each of those was
being returned as physically impossible.

There is no `supported`. PhysLite cannot support anything; establishing support is
what the candidate lane and, above it, the accepted verifier set are for. Anyone who
reads `admissible` as endorsement has misread it, and the string was chosen to make
that misreading hard.

Every check here is objective. A bound that depends on a judgement call about the
system under study does not belong in this file — it belongs in an engine's envelope,
where it emits a warning rather than a refutation. The test for admission is: would
every competent physicist agree the violation is impossible, without knowing anything
further about the material? Carnot qualifies. "A liquid diffusivity above 1e-8 m^2/s
is suspicious" does not, and is not here.

Usage:
    python3 physlite.py dim "mAh/g"
    python3 physlite.py quantities [substring]
    python3 physlite.py laws
    python3 physlite.py screen '{"band_gap": [1.12, "eV"],
                                 "short_circuit_current_density": [48, "mA/cm^2"]}'
    python3 physlite.py screen --file claim.json

    from physlite import screen
    screen({"thermal_efficiency": [0.8, "-"],
            "hot_reservoir_temperature": [500, "K"],
            "cold_reservoir_temperature": [300, "K"]})
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from fractions import Fraction

__all__ = ["screen", "parse_unit", "to_si", "dimension_of", "QUANTITIES", "LAWS",
           "PhysLiteError", "UnitError"]

# --------------------------------------------------------------------------------------
# exact SI constants (CODATA / SI 2019 definitions)
# --------------------------------------------------------------------------------------

C_LIGHT = 2.99792458e8          # m/s        exact
H_PLANCK = 6.62607015e-34       # J s        exact
KB = 1.380649e-23               # J/K        exact
E_CHARGE = 1.602176634e-19      # C          exact
N_A = 6.02214076e23             # 1/mol      exact
R_GAS = KB * N_A                # J/(mol K)  exact by construction
F_FARADAY = E_CHARGE * N_A      # C/mol      exact by construction
SIGMA_SB = (2.0 * math.pi ** 5 * KB ** 4) / (15.0 * H_PLANCK ** 3 * C_LIGHT ** 2)
WIEN_B = 2.897771955e-3         # m K        CODATA
EPS_0 = 8.8541878128e-12        # F/m        CODATA 2018
BETZ = 16.0 / 27.0
FCC_PACKING = math.pi / (3.0 * math.sqrt(2.0))   # 0.74048..., densest equal spheres


class PhysLiteError(Exception):
    """A malformed claim. Distinct from a refuted one: nothing was tested."""


class UnitError(PhysLiteError):
    pass


# --------------------------------------------------------------------------------------
# dimensional algebra over the seven SI base quantities
# --------------------------------------------------------------------------------------

BASE = ("m", "kg", "s", "A", "K", "mol", "cd")
ZERO = (Fraction(0),) * 7


def _d(**kw) -> tuple:
    return tuple(Fraction(kw.get(name, 0)) for name in BASE)


def dim_mul(a: tuple, b: tuple) -> tuple:
    return tuple(x + y for x, y in zip(a, b))


def dim_div(a: tuple, b: tuple) -> tuple:
    return tuple(x - y for x, y in zip(a, b))


def dim_pow(a: tuple, n) -> tuple:
    f = Fraction(n).limit_denominator(1000)
    return tuple(x * f for x in a)


def dim_str(d: tuple) -> str:
    if all(x == 0 for x in d):
        return "1 (dimensionless)"
    parts = []
    for name, exp in zip(BASE, d):
        if exp == 0:
            continue
        parts.append(name if exp == 1 else f"{name}^{exp}")
    return " ".join(parts)


DIMENSIONLESS = ZERO
LENGTH = _d(m=1)
AREA = _d(m=2)
VOLUME = _d(m=3)
TIME = _d(s=1)
MASS = _d(kg=1)
TEMPERATURE = _d(K=1)
AMOUNT = _d(mol=1)
CURRENT = _d(A=1)
VELOCITY = _d(m=1, s=-1)
FORCE = _d(kg=1, m=1, s=-2)
PRESSURE = _d(kg=1, m=-1, s=-2)
ENERGY = _d(kg=1, m=2, s=-2)
POWER = _d(kg=1, m=2, s=-3)
CHARGE = _d(A=1, s=1)
VOLTAGE = _d(kg=1, m=2, s=-3, A=-1)
RESISTANCE = _d(kg=1, m=2, s=-3, A=-2)
CAPACITANCE = _d(kg=-1, m=-2, s=4, A=2)
DENSITY = _d(kg=1, m=-3)
CONCENTRATION = _d(mol=1, m=-3)
MOLAR_MASS = _d(kg=1, mol=-1)
MOLAR_ENERGY = _d(kg=1, m=2, s=-2, mol=-1)
MOLAR_ENTROPY = _d(kg=1, m=2, s=-2, mol=-1, K=-1)
DIFFUSIVITY = _d(m=2, s=-1)
VISCOSITY = _d(kg=1, m=-1, s=-1)
THERMAL_CONDUCTIVITY = _d(kg=1, m=1, s=-3, K=-1)
HEAT_CAPACITY = _d(kg=1, m=2, s=-2, K=-1)
SPECIFIC_HEAT = _d(m=2, s=-2, K=-1)
CURRENT_DENSITY = _d(A=1, m=-2)
IRRADIANCE = _d(kg=1, s=-3)
SPECIFIC_ENERGY = _d(m=2, s=-2)
SPECIFIC_CHARGE = _d(A=1, s=1, kg=-1)
CONDUCTIVITY = _d(kg=-1, m=-3, s=3, A=2)
PERMITTIVITY = _d(kg=-1, m=-3, s=4, A=2)
MOBILITY = _d(kg=-1, s=2, A=1)          # m^2/(V s)
NUMBER_DENSITY = _d(m=-3)
FREQUENCY = _d(s=-1)
SPECIFIC_SURFACE_AREA = _d(m=2, kg=-1)
INVERSE_LENGTH = _d(m=-1)

# --------------------------------------------------------------------------------------
# units
# --------------------------------------------------------------------------------------

PREFIXES = {
    "Y": 1e24, "Z": 1e21, "E": 1e18, "P": 1e15, "T": 1e12, "G": 1e9, "M": 1e6,
    "k": 1e3, "h": 1e2, "da": 1e1, "d": 1e-1, "c": 1e-2, "m": 1e-3,
    "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12,
    "f": 1e-15, "a": 1e-18, "z": 1e-21, "y": 1e-24,
}

# symbol -> (scale to SI, dimension, prefixable)
UNITS: dict[str, tuple[float, tuple, bool]] = {
    "1": (1.0, DIMENSIONLESS, False), "-": (1.0, DIMENSIONLESS, False),
    "": (1.0, DIMENSIONLESS, False), "%": (0.01, DIMENSIONLESS, False),
    "ppm": (1e-6, DIMENSIONLESS, False), "ppb": (1e-9, DIMENSIONLESS, False),
    "rad": (1.0, DIMENSIONLESS, False), "sr": (1.0, DIMENSIONLESS, False),
    "deg": (math.pi / 180.0, DIMENSIONLESS, False),

    "m": (1.0, LENGTH, True),
    "angstrom": (1e-10, LENGTH, False), "Å": (1e-10, LENGTH, False),
    "A_ngstrom": (1e-10, LENGTH, False),
    "bohr": (5.29177210903e-11, LENGTH, False),
    "in": (0.0254, LENGTH, False), "ft": (0.3048, LENGTH, False),

    "g": (1e-3, MASS, True), "t": (1e3, MASS, False),
    "Da": (1.66053906660e-27, MASS, True), "amu": (1.66053906660e-27, MASS, False),

    "s": (1.0, TIME, True), "min": (60.0, TIME, False), "h": (3600.0, TIME, False),
    "hr": (3600.0, TIME, False), "day": (86400.0, TIME, False),
    "yr": (31557600.0, TIME, False),

    "A": (1.0, CURRENT, True),
    "K": (1.0, TEMPERATURE, True),
    "mol": (1.0, AMOUNT, True),
    "cd": (1.0, _d(cd=1), True),

    "Hz": (1.0, FREQUENCY, True),
    "N": (1.0, FORCE, True),
    "Pa": (1.0, PRESSURE, True),
    "bar": (1e5, PRESSURE, True), "atm": (101325.0, PRESSURE, False),
    "torr": (101325.0 / 760.0, PRESSURE, False), "mmHg": (101325.0 / 760.0, PRESSURE, False),
    "psi": (6894.757293168, PRESSURE, False),

    "J": (1.0, ENERGY, True),
    "eV": (E_CHARGE, ENERGY, True),
    "cal": (4.184, ENERGY, True), "Cal": (4184.0, ENERGY, False),
    "Ha": (4.3597447222071e-18, ENERGY, False),
    "hartree": (4.3597447222071e-18, ENERGY, False),
    "Ry": (2.1798723611035e-18, ENERGY, False),
    "W": (1.0, POWER, True),
    "C": (1.0, CHARGE, True),
    "Ah": (3600.0, CHARGE, True),
    "Wh": (3600.0, ENERGY, True),
    "V": (1.0, VOLTAGE, True),
    "ohm": (1.0, RESISTANCE, True), "Ω": (1.0, RESISTANCE, True),
    "S": (1.0, _d(kg=-1, m=-2, s=3, A=2), True),
    "F": (1.0, CAPACITANCE, True),
    "T": (1.0, _d(kg=1, s=-2, A=-1), True),
    "Wb": (1.0, _d(kg=1, m=2, s=-2, A=-1), True),
    "H": (1.0, _d(kg=1, m=2, s=-2, A=-2), True),
    "P": (0.1, VISCOSITY, True), "St": (1e-4, DIFFUSIVITY, True),

    "L": (1e-3, VOLUME, True), "l": (1e-3, VOLUME, True),
    "M": (1000.0, CONCENTRATION, True),          # molar = mol/L = 1000 mol/m^3
    "molecule": (1.0 / N_A, AMOUNT, False),
    "molecules": (1.0 / N_A, AMOUNT, False),
    "particle": (1.0 / N_A, AMOUNT, False),
    "barn": (1e-28, AREA, False),
    # Counting denominators. `molecules/unit_cell` is an amount per repeat unit, and the
    # repeat unit is a pure count, so these are dimensionless by construction.
    "unit_cell": (1.0, DIMENSIONLESS, False), "uc": (1.0, DIMENSIONLESS, False),
    "site": (1.0, DIMENSIONLESS, False), "cell": (1.0, DIMENSIONLESS, False),
    "count": (1.0, DIMENSIONLESS, False), "pore": (1.0, DIMENSIONLESS, False),
    "poise": (0.1, VISCOSITY, False),
    "cP": (1e-3, VISCOSITY, False), "cSt": (1e-6, DIFFUSIVITY, False),
    "Darcy": (9.869233e-13, AREA, False),
}

# Units whose conversion has an additive offset. They are only meaningful on their own.
OFFSET_UNITS = {"degC": (1.0, 273.15), "°C": (1.0, 273.15),
                "degF": (5.0 / 9.0, 459.67 * 5.0 / 9.0)}


def _atom(symbol: str) -> tuple[float, tuple]:
    """Resolve one unit symbol, exact match first, then a single SI prefix."""
    if symbol in UNITS:
        scale, dim, _ = UNITS[symbol]
        return scale, dim
    for plen in (2, 1):
        if len(symbol) > plen:
            pre, rest = symbol[:plen], symbol[plen:]
            if pre in PREFIXES and rest in UNITS:
                scale, dim, prefixable = UNITS[rest]
                if prefixable:
                    return PREFIXES[pre] * scale, dim
    raise UnitError(f"unknown unit symbol {symbol!r}")


def _tokenise(text: str) -> list[str]:
    out, buf, depth = [], "", 0
    for index, ch in enumerate(text):
        if ch == "(":
            depth += 1
            buf += ch
        elif ch == ")":
            depth -= 1
            buf += ch
        elif ch == "." and buf and buf[-1].isdigit() \
                and index + 1 < len(text) and text[index + 1].isdigit():
            # A decimal point, not the multiplication dot some people write as `N.m`.
            # `ohm.s^0.5` must not tokenise into `ohm`, `s^0` and `5`.
            buf += ch
        elif depth == 0 and ch in "*/ ·.":
            if buf:
                out.append(buf)
                buf = ""
            if ch in "*/":
                out.append(ch)
        else:
            buf += ch
    if buf:
        out.append(buf)
    return out


def _factor(token: str) -> tuple[float, tuple]:
    if token.startswith("(") and token.endswith(")"):
        return parse_unit(token[1:-1])
    exponent = Fraction(1)
    body = token
    for sep in ("**", "^"):
        if sep in token:
            body, _, exp = token.partition(sep)
            exp = exp.strip()
            if exp.startswith("(") and exp.endswith(")"):
                exp = exp[1:-1]          # m^(1/2); the tokeniser keeps the parens intact
            try:
                exponent = Fraction(exp)
            except ValueError as exc:
                # A symbolic exponent (S s^alpha) is a unit PhysLite cannot read, not a crash.
                raise UnitError(f"non-numeric exponent {exp!r} in {token!r}") from exc
            break
    else:
        # trailing integer exponent written without a caret: m2, s-1, cm-3
        i = len(body)
        while i > 0 and (body[i - 1].isdigit() or (body[i - 1] == "-" and i > 1
                                                   and body[i - 2].isdigit() is False)):
            i -= 1
            if body[i] == "-":
                break
        tail = body[i:]
        if tail and tail not in ("-",) and body[:i] and not body[:i][-1].isdigit():
            try:
                exponent = Fraction(tail)
                body = body[:i]
            except (ValueError, ZeroDivisionError):
                exponent = Fraction(1)
    scale, dim = _atom(body)
    return scale ** float(exponent), dim_pow(dim, exponent)


def parse_unit(text: str) -> tuple[float, tuple]:
    """Parse a unit expression into (multiplicative scale to SI, dimension)."""
    if text is None:
        raise UnitError("no unit was given. A missing unit is unknown, not dimensionless; "
                        "write \"-\" or \"1\" to declare a quantity dimensionless")
    text = text.strip()
    if text in OFFSET_UNITS:
        raise UnitError(f"{text!r} has an additive offset and cannot be used in an "
                        f"expression; PhysLite converts it only as a standalone unit")
    if text == "":
        return 1.0, DIMENSIONLESS
    tokens = _tokenise(text)
    if not tokens:
        return 1.0, DIMENSIONLESS
    scale, dim = 1.0, ZERO
    op = "*"
    for tok in tokens:
        if tok in ("*", "/"):
            op = tok
            continue
        fscale, fdim = _factor(tok)
        if op == "*":
            scale *= fscale
            dim = dim_mul(dim, fdim)
        else:
            scale /= fscale
            dim = dim_div(dim, fdim)
        op = "*"
    return scale, dim


def to_si(value: float, unit: str) -> tuple[float, tuple]:
    """Convert a value to SI, handling the offset temperature units separately."""
    if unit is not None and unit.strip() in OFFSET_UNITS:
        gain, offset = OFFSET_UNITS[unit.strip()]
        return value * gain + offset, TEMPERATURE
    scale, dim = parse_unit(unit)
    return value * scale, dim


def dimension_of(unit: str) -> tuple:
    if unit is not None and unit.strip() in OFFSET_UNITS:
        return TEMPERATURE
    return parse_unit(unit)[1]


# --------------------------------------------------------------------------------------
# named quantities: expected dimension and bounds no material can escape
# --------------------------------------------------------------------------------------

class Quantity:
    __slots__ = ("name", "dim", "low", "high", "low_open", "high_open", "why", "aliases",
                 "severity", "exception", "hard_low", "hard_high")

    def __init__(self, name, dim, low=None, high=None, low_open=False, high_open=False,
                 why="", aliases=(), severity="hard", exception="",
                 hard_low=None, hard_high=None):
        # dim=None means the quantity is reported on several legitimate bases -- an
        # adsorbed amount is mol/kg or molecules per cell, a heat capacity is per mole or
        # per gram, a rate constant's units follow the reaction order. Fixing one basis
        # would refute correct claims, so the dimension is recorded rather than enforced,
        # and any law comparing two such quantities must first check they are commensurate.
        self.name = name
        self.dim = dim
        self.low = low
        self.high = high
        self.low_open = low_open
        self.high_open = high_open
        self.why = why
        self.aliases = tuple(aliases)
        # "hard": no known physical exception. "conditional": true for ordinary matter,
        # with documented exceptions named in `exception`.
        self.severity = severity
        self.exception = exception
        # A conditional bound may still have an outer limit that nothing escapes: a power
        # coefficient above the Betz value is a ducted or tandem rotor, but above one it is
        # energy from nowhere.
        self.hard_low = hard_low
        self.hard_high = hard_high


def _q(*a, **k) -> Quantity:
    return Quantity(*a, **k)


THIRD_LAW = "the third law fixes a non-negative absolute scale"
UNIT_FRACTION = "a fraction of a whole cannot leave [0, 1]"
SECOND_LAW = "a negative value would let the quantity carry heat or matter up its own gradient"

_QUANTITY_LIST = [
    _q("temperature", TEMPERATURE, low=0.0, low_open=True,
       why="absolute zero is unattainable and negative absolute temperature is defined "
           "only for bounded-energy spin systems, not for any of the media modelled here",
       aliases=("temperature_k", "cell_temperature", "reactor_temperature",
                "operating_temperature", "hot_reservoir_temperature",
                "cold_reservoir_temperature", "ambient_temperature")),
    _q("pressure", PRESSURE, low=0.0,
       why="an absolute pressure is a momentum flux and cannot be negative",
       severity="conditional", exception="a metastable stretched liquid is under genuine negative pressure -- xylem sap runs at -1.5 MPa and water in a Berthelot tube has been measured to -140 MPa (Zheng 1991) -- and inlet/outlet pressures in process data are commonly gauge, not absolute",
       aliases=("pressure_pa", "absolute_pressure", "partial_pressure",
                "inlet_pressure", "outlet_pressure", "feed_pressure")),
    _q("volume", VOLUME, low=0.0, severity="conditional",
       exception="a PARTIAL MOLAR volume is negative for a strongly hydrating ion: V(Mg2+,aq) = -21.2 cm^3/mol",
       why="a volume is positive",
       aliases=("cell_volume", "pore_volume", "reactor_volume")),
    _q("mass", MASS, low=0.0, why="a rest mass is non-negative"),
    _q("molar_mass", MOLAR_MASS, low=0.0, low_open=True,
       why="a molar mass is positive", aliases=("molecular_weight", "formula_weight")),
    _q("density", DENSITY, low=0.0, low_open=True, why="a mass density is positive",
       aliases=("mass_density", "bulk_density", "crystal_density")),
    _q("number_density", NUMBER_DENSITY, low=0.0, why="a count per volume is non-negative",
       aliases=("carrier_density", "electron_density", "hole_density",
                "intrinsic_carrier_density", "doping_density", "site_density")),
    _q("concentration", CONCENTRATION, low=0.0, why="an amount per volume is non-negative",
       aliases=("molar_concentration", "feed_concentration", "outlet_concentration",
                "inlet_concentration", "bulk_concentration")),

    _q("porosity", DIMENSIONLESS, low=0.0, high=1.0,
       why="a void fraction is a fraction of the total volume",
       aliases=("void_fraction", "bed_porosity", "total_porosity")),
    _q("packing_fraction", DIMENSIONLESS, low=0.0, high=FCC_PACKING, hard_low=0.0, hard_high=1.0,
       severity="conditional",
       exception="Hales proved the bound for CONGRUENT spheres only. Ellipsoids reach "
                 "0.7707 (Donev 2004), tetrahedra 0.8563 (Chen 2010), and binary hard "
                 "spheres exceed 0.85",
       why="no packing of equal spheres exceeds the face-centred-cubic density pi/(3 sqrt 2); "
           "Hales proved this, it is not an empirical observation"),
    _q("tortuosity", DIMENSIONLESS, low=1.0, severity="conditional",
       exception="two conventions are in use: the geometric tortuosity L_e/L is at least "
                 "one, but the tortuosity FACTOR in D_eff = D eps / tau is below one in "
                 "much of the soil-science and membrane literature (Epstein 1989)",
       why="a path through a porous solid cannot be shorter than the straight line"),
    _q("mole_fraction", DIMENSIONLESS, low=0.0, high=1.0, why=UNIT_FRACTION,
       aliases=("inlet_mole_fraction", "outlet_mole_fraction", "gas_mole_fraction",
                "vapour_mole_fraction")),
    _q("mass_fraction", DIMENSIONLESS, low=0.0, high=1.0, why=UNIT_FRACTION),
    _q("volume_fraction", DIMENSIONLESS, low=0.0, high=1.0, why=UNIT_FRACTION,
       aliases=("fill_factor_geometric", "solid_fraction")),
    _q("conversion", DIMENSIONLESS, low=0.0, high=1.0, hard_high=1.0,
       severity="conditional",
       exception="a REVERSIBLE reaction reported on a signed convention has negative "
                 "conversion whenever it runs backward and the species is produced rather "
                 "than consumed -- which is the ordinary case for a reactor operated past "
                 "its equilibrium composition -- and a reactive-separation or membrane "
                 "reactor exceeds the closed-system equilibrium conversion of the fed "
                 "reactant",
       why="conversion is the consumed fraction of what was fed",
       aliases=("fractional_conversion", "equilibrium_conversion")),
    _q("selectivity", None, low=0.0,
       why="a ratio of non-negative rates or loadings is non-negative",
       aliases=("iast_selectivity", "adsorption_selectivity", "product_selectivity")),
    _q("yield_fraction", DIMENSIONLESS, low=0.0, high=1.0, why=UNIT_FRACTION,
       aliases=("recovery", "purity")),

    _q("efficiency", DIMENSIONLESS, low=0.0, high=1.0,
       why="an output over an input of the same kind cannot exceed one without creating "
           "the difference from nothing",
       severity="conditional", hard_low=0.0,
       exception="a condensing boiler is quoted above 100 % on a lower-heating-value "
                 "basis, coulombic efficiency exceeds one on charge/discharge asymmetry, "
                 "and a thermoelectrically pumped LED reached 230 % wall-plug efficiency "
                 "by drawing ambient heat (Santhanam 2012). Only a negative efficiency is "
                 "impossible",
       aliases=("thermal_efficiency", "power_conversion_efficiency", "pce",
                "coulombic_efficiency", "faradaic_efficiency", "energy_efficiency",
                "collection_efficiency", "conversion_efficiency", "round_trip_efficiency")),
    _q("quantum_efficiency", DIMENSIONLESS, low=0.0, high=1.0,
       why="one absorbed photon cannot yield more than one collected carrier in a device "
           "without carrier multiplication, and even then the claim must be made explicitly",
       severity="conditional", hard_low=0.0, hard_high=10.0,
       exception="singlet fission gives EQE 109 % (Congreve 2013), multiple-exciton "
                 "generation 114 % (Semonin 2011), and quantum cutting 190 % (Wegh 1999)",
       aliases=("eqe", "iqe", "external_quantum_efficiency", "internal_quantum_efficiency")),
    _q("fill_factor", DIMENSIONLESS, low=0.0, high=1.0,
       why="the maximum-power rectangle is inscribed in the Voc-Jsc rectangle"),
    _q("reflectance", DIMENSIONLESS, low=0.0, high=1.0, why=UNIT_FRACTION,
       aliases=("reflectivity",)),
    _q("transmittance", DIMENSIONLESS, low=0.0, high=1.0, hard_low=0.0, severity="conditional",
       exception="an optical amplifier above threshold transmits more than it receives",
       aliases=("transmissivity",)),
    _q("absorptance", DIMENSIONLESS, low=0.0, high=1.0, hard_low=0.0, severity="conditional",
       exception="an absorption EFFICIENCY Q_abs, the cross-section over the geometric area, routinely exceeds one for a small particle (Bohren & Huffman); only a negative absorbed fraction is impossible",
       aliases=("absorbed_fraction", "absorptivity")),
    _q("emissivity", DIMENSIONLESS, low=0.0, high=1.0, hard_low=0.0, severity="conditional",
       exception="a sub-wavelength object emits above the blackbody limit in the far field (Thompson 2018) -- this file's own Stefan-Boltzmann law already names that exception and grades itself conditional",
       why="Kirchhoff's law ties emissivity to absorptivity, which is a fraction"),
    _q("power_coefficient", DIMENSIONLESS, low=0.0, high=BETZ, hard_low=-1.0, hard_high=1.0,
       severity="conditional",
       exception=f"the Betz value {BETZ:.4f} is the bound for a single unducted actuator "
                 f"disc in an unbounded stream. Tandem discs reach 16/25 = 0.64 (Newman "
                 f"1986), ducted rotors exceed it on rotor-swept area, and a turbine in a "
                 f"channel of blockage B reaches 16/27 (1-B)^-2 (Garrett 2007). Only a "
                 f"coefficient above one is impossible",
       why="Betz's limit: a stream-tube actuator disc cannot extract more than 16/27 of "
           "the kinetic flux without the air stopping behind it"),

    _q("band_gap", ENERGY, low=0.0, why="a gap is the distance between two bands",
       aliases=("bandgap", "eg", "optical_gap", "energy_gap")),
    _q("refractive_index", DIMENSIONLESS, low=0.0, low_open=True, severity="conditional",
       exception="negative-index metamaterials exist (Shelby 2001)",
       why="a real refractive index is positive for a passive medium", ),
    _q("extinction_coefficient", DIMENSIONLESS, low=0.0, severity="conditional",
       exception="a laser diode or optical amplifier above threshold has net modal gain, "
                 "which is a negative absorption coefficient",
       why="a negative imaginary index is gain, which a passive medium does not have",
       ),
    _q("absorption_coefficient", INVERSE_LENGTH, low=0.0, severity="conditional",
       exception="a gain medium above threshold has a negative absorption coefficient",
       why="a negative absorption coefficient is gain, which a passive medium does not have"),
    _q("relative_permittivity", DIMENSIONLESS, low=1.0, severity="conditional",
       exception="true at DC for a passive dielectric, false above any resonance: gold at "
                 "600 nm has eps' = -9.0 (Johnson & Christy 1972), and at X-ray energies "
                 "every solid has eps_r < 1, which is why total external reflection "
                 "exists",
       why="the static relative permittivity of a passive dielectric is at least one; "
           "values below one occur only above a resonance, not at DC",
       aliases=("dielectric_constant", "static_permittivity")),

    _q("open_circuit_voltage", VOLTAGE, aliases=("voc",),
       why="sign is free; the bound on this quantity is the band gap, checked by a law"),
    _q("short_circuit_current_density", CURRENT_DENSITY, low=0.0,
       why="a photocurrent flows in one direction", aliases=("jsc",)),
    _q("irradiance", IRRADIANCE, low=0.0, why="an incident power per area is non-negative",
       aliases=("incident_power_density", "solar_irradiance")),

    _q("diffusivity", DIFFUSIVITY, low=0.0, why=SECOND_LAW,
       aliases=("diffusion_coefficient", "molecular_diffusivity",
                "effective_diffusivity", "self_diffusivity", "axial_dispersion")),
    _q("viscosity", VISCOSITY, low=0.0, hard_low=0.0, severity="conditional",
       exception="superfluid helium II has exactly zero viscosity, and every inviscid model sets it to zero deliberately",
       why="a positive shear viscosity is required for the entropy production of a shear "
           "flow to be non-negative", aliases=("dynamic_viscosity",)),
    _q("thermal_conductivity", THERMAL_CONDUCTIVITY, low=0.0, why=SECOND_LAW,
       aliases=("conductivity",)),
    _q("electrical_conductivity", CONDUCTIVITY, low=0.0, severity="conditional",
       exception="negative DIFFERENTIAL conductivity is ordinary -- an Esaki diode and a Gunn domain both have it",
       why="a negative conductivity would dissipate negative Joule heat",
       aliases=("conductivity", "ionic_conductivity")),
    _q("mobility", MOBILITY, low=0.0, severity="conditional",
       exception="absolute negative mobility -- a particle drifting against the applied force -- is a measured nonequilibrium effect (Machura, PRL 2007)",
       why="the Einstein relation ties mobility to a non-negative diffusivity",
       aliases=("carrier_mobility", "electron_mobility", "hole_mobility")),
    _q("permeability", AREA, low=0.0, why="Darcy permeability is non-negative",
       aliases=("darcy_permeability", "intrinsic_permeability")),

    _q("heat_capacity", None, low=0.0, severity="conditional",
       exception="a partial molar or excess heat capacity is routinely negative -- "
                 "Cp(OH-,aq) = -148 J/(mol K) in the NBS tables -- because it is measured "
                 "against a convention, not against an absolute zero",
       why="thermodynamic stability requires a positive heat capacity at fixed volume for "
           "any system with an unbounded energy spectrum",
       aliases=("cp", "cv", "molar_heat_capacity")),
    _q("specific_heat", SPECIFIC_HEAT, low=0.0, why="stability, as for the heat capacity"),
    _q("entropy", None, low=0.0, why=THIRD_LAW, severity="conditional",
       exception="the third law bounds the entropy of a closed system. Tabulated partial "
                 "molar entropies of aqueous ions are negative under the S(H+,aq) = 0 "
                 "convention: -138.1 for Mg2+ and -321.7 J/(mol K) for Al3+",
       aliases=("molar_entropy", "standard_entropy", "absolute_entropy")),
    _q("activation_energy", None, low=0.0, severity="conditional",
       exception="2NO + O2 -> 2NO2 is elementary and termolecular with Ea = -4.7 kJ/mol; "
                 "barrierless radical recombinations and ion-molecule captures are also "
                 "negative, and Cantera and Chemkin mechanisms carry such entries as data",
       why="an elementary step's barrier is measured from the reactants upward; a negative "
           "apparent barrier is a composite rate, which must be declared as such",
       aliases=("ea", "barrier")),
    _q("equilibrium_constant", None, low=0.0, low_open=True,
       why="K = exp(-dG/RT) is strictly positive", aliases=("keq", "k_eq")),
    _q("rate_constant", None, low=0.0,
       why="a negative rate constant reverses the reaction without changing its direction "
           "of spontaneity"),

    _q("loading", None, low=0.0, why="an adsorbed amount is non-negative",
       aliases=("adsorbed_amount", "uptake", "absolute_loading", "excess_loading")),
    _q("saturation_loading", None, low=0.0, low_open=True,
       why="a saturation capacity is positive", aliases=("qsat", "q_sat")),
    _q("henry_constant", None, low=0.0,
       why="the low-pressure limit of a non-negative isotherm is non-negative",
       aliases=("henry_coefficient", "kh")),
    _q("surface_area", AREA, low=0.0, why="an area is non-negative"),
    _q("specific_surface_area", SPECIFIC_SURFACE_AREA, low=0.0, why="an area is non-negative",
       aliases=("bet_area", "bet_surface_area")),

    _q("specific_capacity", SPECIFIC_CHARGE, low=0.0,
       why="a delivered charge per mass is non-negative",
       aliases=("gravimetric_capacity", "discharge_capacity")),
    _q("specific_energy", SPECIFIC_ENERGY, low=0.0, why="a delivered energy per mass is "
       "non-negative", aliases=("gravimetric_energy_density",)),
    _q("cell_voltage", VOLTAGE, aliases=("nominal_voltage", "average_voltage"),
       why="sign is free; a cell voltage bound needs the electrode couple"),
    _q("electrons_transferred", DIMENSIONLESS, low=0.0, low_open=True,
       why="a redox step transfers a positive number of electrons", aliases=("n_electrons",)),

    _q("velocity", VELOCITY, low=-C_LIGHT, high=C_LIGHT, severity="conditional",
       exception="a PHASE velocity always exceeds c above a waveguide cutoff, and a group "
                 "velocity has been measured negative (Wang 2000). Neither carries a "
                 "signal, so neither violates relativity",
       why="no signal or matter velocity exceeds c",
       aliases=("speed", "interstitial_velocity", "superficial_velocity", "flow_velocity")),
    _q("poisson_ratio", DIMENSIONLESS, low=-1.0, high=0.5, severity="conditional",
       exception="the bound follows from positive-definiteness of the ISOTROPIC elastic "
                 "tensor. Ting & Chen (2005) proved Poisson's ratio is unbounded for "
                 "anisotropic media; a +-25 degree graphite/epoxy laminate reaches 1.5",
       why="positive-definiteness of the isotropic elastic tensor bounds nu to (-1, 1/2)"),
    _q("bulk_modulus", PRESSURE, low=0.0, severity="conditional",
       exception="negative-stiffness inclusions are stable when constrained (Lakes, Nature 2001)",
       why="mechanical stability requires a positive bulk modulus",
       aliases=()),
    # E and K are different quantities; aliasing them meant a Young's modulus was checked
    # against a bulk-modulus bound and reported under the wrong name.
    _q("youngs_modulus", PRESSURE, low=0.0, severity="conditional",
       exception="negative-stiffness constrained inclusions (Lakes, Nature 2001)",
       why="mechanical stability requires a positive Young's modulus",
       aliases=("young_modulus", "elastic_modulus")),
    # Separate, and the bound is CLOSED: the shear modulus of every liquid is exactly zero.
    _q("shear_modulus", PRESSURE, low=0.0,
       why="a negative shear modulus is a mechanical instability; zero is a liquid"),

    _q("reynolds_number", DIMENSIONLESS, low=0.0, why="a magnitude ratio is non-negative",
       aliases=("peclet_number", "schmidt_number", "prandtl_number", "sherwood_number",
                "nusselt_number", "knudsen_number", "damkohler_number")),
    _q("ionic_strength", CONCENTRATION, low=0.0,
       why="a sum of c_i z_i^2 over species is non-negative"),
    _q("debye_length", LENGTH, low=0.0, low_open=True, why="a screening length is positive"),
    _q("activity_coefficient", DIMENSIONLESS, low=0.0, low_open=True,
       why="an activity coefficient multiplies a concentration to give a positive activity"),
    _q("ph", DIMENSIONLESS, why="unbounded in principle; extreme values simply mean a "
       "concentrated strong acid or base and are not by themselves impossible"),
]

# A name may legitimately mean more than one quantity: bare `conductivity` is thermal in
# a heat solver and electrical in a device solver, and they differ by seven powers of the
# base units. Binding such a name to whichever quantity was declared first turned a
# perfectly good thermal conductivity into a dimension refutation. Names therefore map to
# a list of candidates, and the supplied unit picks between them.
QUANTITIES: dict[str, list[Quantity]] = {}
for _quantity in _QUANTITY_LIST:
    QUANTITIES.setdefault(_quantity.name, []).append(_quantity)
    for _alias in _quantity.aliases:
        QUANTITIES.setdefault(_alias, []).append(_quantity)


def normalise_name(raw: str) -> str:
    out = []
    for ch in str(raw).strip().lower():
        out.append(ch if (ch.isalnum() or ch == "_") else "_")
    name = "".join(out)
    while "__" in name:
        name = name.replace("__", "_")
    return name.strip("_")


# strip a trailing unit hint people habitually append to a key
# Segments that turn a quantity into a signed increment rather than the quantity itself.
_DELTA_MARKERS = ("difference", "change", "delta", "_drop", "_rise", "_shift",
                  "increment", "residual", "_error", "_deviation", "_offset")

_UNIT_SUFFIXES = ("_k", "_pa", "_m", "_s", "_j", "_ev", "_v", "_a", "_c", "_w",
                  "_mol", "_kg", "_m2", "_m3", "_per_m2", "_per_m3", "_per_s",
                  "_per_kg", "_fraction", "_value")


def candidates_for(name: str) -> tuple[list[Quantity], bool]:
    """Return (candidates, exact). `exact` is False when a suffix had to be stripped.

    Engines name things `effective_diffusivity_m2_per_s`, `debye_length_nm`,
    `entropy_J_per_mol_K`. A fixed suffix list missed all of those, and the consequence
    was that none of the twenty-six laws ever fired on a real lane result: across 672
    recorded runs `laws_applied` was zero every time, so every `admissible` had been
    earned by a couple of sign checks. Trailing segments are now stripped one at a time.

    The `exact` flag matters because a heuristic match must never produce a refutation.
    An exact name with the wrong dimension is a real error; a guessed name with the wrong
    dimension is just a bad guess, and the caller should not hear about it as physics.
    """
    key = normalise_name(name)
    if key in QUANTITIES:
        return QUANTITIES[key], True
    if key in _LAW_ONLY_DIMENSIONS:
        # A name the laws own outright. `entropy_change` is a signed delta, not the
        # absolute entropy that suffix stripping would resolve it to, and the third-law
        # bound would then refute every exothermic ordering reaction.
        return [], True
    parts = key.split("_")
    # Suffixes first: `debye_length_nm`, `entropy_J_per_mol_K`.
    for cut in range(1, len(parts)):
        stem = "_".join(parts[:-cut])
        if len(stem) < 2:
            break
        if stem in QUANTITIES:
            return QUANTITIES[stem], stem
    # Then prefixes. Engines qualify a quantity by its subject:
    # `water_relative_permittivity`, `spectral_Jsc`, `mean_absorptance`. Without this the
    # laws almost never fired: across every recorded run exactly one of twenty-five
    # multi-quantity laws was ever evaluated, and a claim with an effective diffusivity
    # 2.5 times the molecular one passed as `admissible`.
    for cut in range(1, len(parts)):
        stem = "_".join(parts[cut:])
        if len(stem) < 3:
            break
        if stem in QUANTITIES:
            return QUANTITIES[stem], stem
    # Finally an interior run of segments, e.g. `mean_absorber_absorptance_fraction`.
    for lo in range(1, len(parts)):
        for hi in range(len(parts) - 1, lo, -1):
            stem = "_".join(parts[lo:hi])
            if len(stem) >= 3 and stem in QUANTITIES:
                return QUANTITIES[stem], stem
    return [], True


def resolve_quantity(name: str, dim: tuple | None = None):
    """Pick the quantity a name refers to, using the supplied dimension to disambiguate.

    Returns (quantity, ambiguous). `ambiguous` is True when the name has several possible
    meanings and the unit matched none of them -- in that case the honest answer is that
    PhysLite does not know which quantity this is, not that the claim is impossible.
    """
    options, exact = candidates_for(name)
    stem = exact if isinstance(exact, str) else None
    exact = exact is True
    if not options:
        return None, False, True, None
    if dim is not None:
        matching = [o for o in options if o.dim is None or o.dim == dim]
        if matching:
            return matching[0], False, exact, stem
        if not exact:
            # A guessed name that does not fit the unit is simply the wrong guess.
            return None, False, exact, stem
        if len(options) > 1:
            return None, True, exact, stem
    return options[0], False, exact, stem


# --------------------------------------------------------------------------------------
# laws: relations between quantities that no material escapes
# --------------------------------------------------------------------------------------

class Law:
    __slots__ = ("name", "requires", "check", "statement", "severity", "exception")

    def __init__(self, name, requires, check, statement, severity="hard", exception=""):
        self.name = name
        self.requires = tuple(requires)
        self.check = check
        self.statement = statement
        self.severity = severity
        self.exception = exception


def _interp_table(x: float, xs, ys) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    span = xs[hi] - xs[lo]
    if span == 0:
        return ys[lo]
    return ys[lo] + (x - xs[lo]) / span * (ys[hi] - ys[lo])


_TABLES = None


def _tables():
    global _TABLES
    if _TABLES is None:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _tables as t  # noqa: PLC0415
        _TABLES = t
    return _TABLES


def _law_carnot(v):
    eta, tc, th = v["thermal_efficiency"], v["cold_reservoir_temperature"], v["hot_reservoir_temperature"]
    if th <= tc:
        return None, "the hot reservoir is not hotter than the cold one; no engine is defined"
    limit = 1.0 - tc / th
    return eta <= limit * (1.0 + 1e-9), (
        f"thermal efficiency {eta:.6g} against the Carnot limit 1 - {tc:.6g}/{th:.6g} = "
        f"{limit:.6g}")


def _law_optical_closure(v):
    r, t, a = v["reflectance"], v["transmittance"], v["absorptance"]
    total = r + t + a
    # Only the excess is impossible. A shortfall is ordinary: specular-only R and T miss
    # the diffuse scatter, a per-layer absorptance misses parasitic absorption elsewhere,
    # and RCWA diffraction sends power into non-zero orders.
    if total <= 1.0 + 1e-3:
        return (total >= 1.0 - 1e-3) or None, (
            f"R + T + A = {r:.6g} + {t:.6g} + {a:.6g} = {total:.6g}. The shortfall is not "
            f"a violation if these are specular or per-layer quantities rather than total "
            f"hemispherical ones; only a sum above one is impossible")
    return False, (
        f"R + T + A = {r:.6g} + {t:.6g} + {a:.6g} = {total:.6g}; energy conservation at an "
        f"interface requires exactly one")


def _law_sq_current(v):
    eg_j, jsc = v["band_gap"], v["short_circuit_current_density"]
    eg = eg_j / E_CHARGE
    t = _tables()
    if not (t.BANDGAP_eV[0] <= eg <= t.BANDGAP_eV[-1]):
        return None, f"band gap {eg:.4g} eV is outside the tabulated AM1.5G range"
    flux = _interp_table(eg, t.BANDGAP_eV, t.PHOTON_FLUX_ABOVE_GAP)
    limit = E_CHARGE * flux                      # A/m^2 at unity EQE, one sun
    scale = v.get("irradiance", t.TOTAL_IRRADIANCE_W_PER_M2) / t.TOTAL_IRRADIANCE_W_PER_M2
    limit *= scale
    return jsc <= limit * (1.0 + 1e-6), (
        f"Jsc {jsc / 10.0:.6g} mA/cm^2 against every AM1.5G photon above {eg:.4g} eV "
        f"collected with unit efficiency, {limit / 10.0:.6g} mA/cm^2"
        + ("" if scale == 1.0 else f" scaled to {scale:.4g} suns"))


def _law_sq_efficiency(v):
    if v.get("junctions", 1.0) > 1.0 or v.get("concentration_ratio", 1.0) > 1.0:
        return None, ("a multijunction stack or a concentrator was declared, and the "
                      "single-junction one-sun detailed-balance limit does not bound it")
    eg = v["band_gap"] / E_CHARGE
    eta = v["power_conversion_efficiency"]
    t = _tables()
    if not (t.BANDGAP_eV[0] <= eg <= t.BANDGAP_eV[-1]):
        return None, f"band gap {eg:.4g} eV is outside the tabulated range"
    limit = _interp_table(eg, t.BANDGAP_eV, t.SQ_EFFICIENCY_LIMIT)
    return eta <= limit * (1.0 + 1e-6), (
        f"efficiency {eta * 100:.4g} % against the single-junction detailed-balance limit "
        f"{limit * 100:.4g} % at {eg:.4g} eV. A multi-junction or concentrator claim must "
        f"say so; this bound is for one junction at one sun")


def _law_voc_below_gap(v):
    cells = v.get("cells_in_series", 1.0)
    if cells > 1.0:
        return None, (f"{cells:g} cells in series were declared, so the terminal voltage "
                      f"is a sum over cells and is not bounded by one band gap")
    eg = v["band_gap"] / E_CHARGE
    voc = v["open_circuit_voltage"]
    return voc <= eg * (1.0 + 1e-9), (
        f"Voc {voc:.6g} V against Eg/q = {eg:.6g} V; the splitting of the quasi-Fermi levels "
        f"cannot exceed the gap in a non-degenerate semiconductor")


def _law_pce_identity(v):
    jsc, voc, ff = v["short_circuit_current_density"], v["open_circuit_voltage"], v["fill_factor"]
    pin = v.get("irradiance", 1000.0)
    eta = v["power_conversion_efficiency"]
    implied = jsc * voc * ff / pin
    ok = abs(implied - eta) <= 0.02 * max(implied, eta, 1e-12) + 1e-6
    return ok, (f"the reported efficiency {eta * 100:.4g} % against Jsc*Voc*FF/Pin = "
                f"{implied * 100:.4g} %; these are the same quantity computed two ways")


def _law_effective_diffusivity(v):
    de, d = v["effective_diffusivity"], v["molecular_diffusivity"]
    return de <= d * (1.0 + 1e-9), (
        f"effective diffusivity {de:.6g} against the molecular {d:.6g} m^2/s; obstructing a "
        f"medium with solid cannot make a species diffuse faster than in free fluid")


def _law_bruggeman(v):
    de, d, eps = v["effective_diffusivity"], v["molecular_diffusivity"], v["porosity"]
    return de <= d * eps * (1.0 + 1e-9), (
        f"effective diffusivity {de:.6g} against D*porosity = {d * eps:.6g} m^2/s; only the "
        f"void fraction conducts, and tortuosity can only reduce it further")


def _law_capacity_faraday(v):
    cap, molar_mass, n = v["specific_capacity"], v["molar_mass"], v["electrons_transferred"]
    limit = n * F_FARADAY / molar_mass                     # C/kg
    return cap <= limit * 1.01, (
        f"specific capacity {cap / 3.6:.6g} mAh/g against the Faradaic maximum "
        f"n F / M = {limit / 3.6:.6g} mAh/g for {n:.6g} electrons and "
        f"{molar_mass * 1000:.6g} g/mol; you cannot move more charge than you have redox "
        f"electrons")


def _law_energy_density(v):
    e, cap, u = v["specific_energy"], v["specific_capacity"], v["cell_voltage"]
    limit = cap * abs(u)
    return e <= limit * (1.0 + 1e-6), (
        f"specific energy {e / 3600:.6g} Wh/kg against capacity x voltage = "
        f"{limit / 3600:.6g} Wh/kg; the energy is the integral of V dQ and cannot exceed the "
        f"maximum voltage times the total charge")


def _law_arrhenius(v):
    if v.dims["activation_energy"] != MOLAR_ENERGY:
        return None, ("the activation energy was not reported per mole, so Ea/(RT) is not "
                      "the exponent; report it in J/mol or kJ/mol to exercise this law")
    if not v.commensurate("rate_constant", "pre_exponential_factor"):
        return None, "the rate constant and the pre-exponential factor have different units"
    k, a, ea, t = v["rate_constant"], v["pre_exponential_factor"], v["activation_energy"], v["temperature"]
    # Modified Arrhenius. Almost every published mechanism -- GRI-Mech, and anything
    # Cantera or Chemkin reads -- carries a temperature exponent, and assuming b = 0
    # refuted them by orders of magnitude.
    b = v.get("temperature_exponent", 0.0)
    implied = a * (t ** b) * math.exp(-ea / (R_GAS * t))
    if implied <= 0:
        return None, "the implied rate constant underflowed"
    ratio = k / implied
    return 0.99 <= ratio <= 1.01, (
        f"rate constant {k:.6g} against A exp(-Ea/RT) = {implied:.6g}, ratio {ratio:.6g}; "
        f"these are the same number if Arrhenius parameters were reported for this rate")


def _law_van_t_hoff(v):
    keq, dg, t = v["equilibrium_constant"], v["gibbs_free_energy"], v["temperature"]
    implied = math.exp(-dg / (R_GAS * t))
    ratio = keq / implied if implied > 0 else float("inf")
    return 0.99 <= ratio <= 1.01, (
        f"K {keq:.6g} against exp(-dG/RT) = {implied:.6g} at {t:.6g} K, ratio {ratio:.6g}; "
        f"the equilibrium constant and the standard free energy are the same statement")


def _law_gibbs(v):
    dg, dh, ds, t = v["gibbs_free_energy"], v["enthalpy"], v["entropy_change"], v["temperature"]
    implied = dh - t * ds
    tol = 0.01 * max(abs(dh), abs(t * ds), 1.0)
    return abs(dg - implied) <= tol, (
        f"dG {dg:.6g} against dH - T dS = {implied:.6g} J/mol at {t:.6g} K; this is the "
        f"definition of G, not an approximation")


def _law_cp_ge_cv(v):
    if not v.commensurate("cp", "cv"):
        return None, "Cp and Cv were reported on different bases and cannot be compared"
    cp, cv = v["cp"], v["cv"]
    return cp >= cv * 0.99, (
        f"Cp {cp:.6g} against Cv {cv:.6g}; Cp - Cv = T V alpha^2 / kappa_T is non-negative "
        f"for every stable substance because kappa_T > 0")


def _law_debye(v):
    ld, ionic_strength, eps_r, t = v["debye_length"], v["ionic_strength"], v["relative_permittivity"], v["temperature"]
    if ionic_strength <= 0:
        return None, "zero ionic strength has no finite screening length"
    implied = math.sqrt(eps_r * EPS_0 * R_GAS * t / (2.0 * F_FARADAY ** 2 * ionic_strength))
    ratio = ld / implied
    return 0.95 <= ratio <= 1.05, (
        f"Debye length {ld * 1e9:.6g} nm against sqrt(eps R T / (2 F^2 I)) = "
        f"{implied * 1e9:.6g} nm, ratio {ratio:.6g}")


def _law_wien(v):
    if not v.get("blackbody"):
        return None, ("this law applies to a blackbody spectrum. A 1550 nm laser line "
                      "beside a 300 K ambient temperature is not one, and there are three "
                      "Wien constants (per wavelength, per frequency, per photon), so it "
                      "runs only when the claim carries blackbody = 1")
    lam, t = v["peak_wavelength"], v["temperature"]
    implied = WIEN_B / t
    ratio = lam / implied
    return 0.99 <= ratio <= 1.01, (
        f"peak wavelength {lam * 1e9:.6g} nm against Wien b/T = {implied * 1e9:.6g} nm")


def _law_stefan(v):
    p, t, e = v["emissive_power"], v["temperature"], v.get("emissivity", 1.0)
    limit = e * SIGMA_SB * t ** 4
    return p <= limit * (1.0 + 1e-6), (
        f"emissive power {p:.6g} W/m^2 against emissivity x sigma T^4 = {limit:.6g} W/m^2")


def _law_ideal_gas(v):
    if not v.get("gas_phase"):
        return None, ("this law applies to a gas. A 1 M aqueous electrolyte at 1 bar has "
                      "cRT = 2.5 MPa and would be refuted by it, so it runs only when the "
                      "claim carries gas_phase = 1")
    p, c, t = v["pressure"], v["concentration"], v["temperature"]
    implied = c * R_GAS * t
    ratio = p / implied if implied > 0 else float("inf")
    return 0.9 <= ratio <= 1.1, (
        f"pressure {p:.6g} Pa against cRT = {implied:.6g} Pa, ratio {ratio:.6g}; a 10 % "
        f"window is allowed for non-ideality, so a failure here is a unit or basis error, "
        f"not a compressibility effect")


def _law_loading_saturation(v):
    if not v.commensurate("loading", "saturation_loading"):
        return None, ("the loading and the saturation capacity were reported on different "
                      "bases, so they cannot be compared without a conversion this tool "
                      "will not guess")
    q, qsat = v["loading"], v["saturation_loading"]
    return q <= qsat * (1.0 + 1e-9), (
        f"loading {q:.6g} against the stated saturation capacity {qsat:.6g}; a Langmuir "
        f"monolayer cannot be more than full")


def _law_henry_upper_bound(v):
    q, kh, p = v["loading"], v["henry_constant"], v["pressure"]
    if dim_mul(v.dims["henry_constant"], v.dims["pressure"]) != v.dims["loading"]:
        return None, ("K_H times a pressure does not have the dimension of the reported "
                      "loading, so the Henry tangent cannot be formed from these inputs")
    limit = kh * p
    return q <= limit * (1.0 + 1e-6), (
        f"loading {q:.6g} against the Henry tangent K_H P = {limit:.6g}; a type-I isotherm "
        f"is concave, so it lies below its own initial slope at every pressure")


def _law_mole_fraction_sum(v):
    total = v["mole_fraction_sum"]
    return abs(total - 1.0) <= 1e-6, (
        f"the mole fractions sum to {total:.9g}; a complete composition sums to one")


def _law_conductivity_einstein(v):
    sigma, n, mu, z = v["electrical_conductivity"], v["number_density"], v["mobility"], v.get("charge_number", 1.0)
    implied = n * abs(z) * E_CHARGE * mu
    ratio = sigma / implied if implied > 0 else float("inf")
    return 0.95 <= ratio <= 1.05, (
        f"conductivity {sigma:.6g} S/m against n q mu = {implied:.6g} S/m, ratio {ratio:.6g}")


def _law_tst_unimolecular(v):
    k, t = v["unimolecular_rate_constant"], v["temperature"]
    limit = KB * t / H_PLANCK
    return k <= limit * (1.0 + 1e-6), (
        f"unimolecular rate constant {k:.6g} 1/s against the transition-state prefactor "
        f"kT/h = {limit:.6g} 1/s; a barrierless elementary unimolecular step cannot be "
        f"faster than the crossing frequency")


def _law_conversion_below_equilibrium(v):
    x, xe = v["conversion"], v["equilibrium_conversion"]
    return x <= xe * (1.0 + 1e-6), (
        f"conversion {x:.6g} against the equilibrium conversion {xe:.6g} at the same "
        f"temperature and pressure; a catalyst changes the rate, never the equilibrium")


def _law_charge_balance(v):
    residual, scale = v["charge_balance_residual"], v.get("ionic_strength", 1.0)
    return abs(residual) <= 1e-6 * max(scale, 1.0), (
        f"sum of z_i c_i = {residual:.6g} mol/m^3; an electrolyte is electroneutral")


LAWS = [
    Law("carnot_efficiency_limit",
        ("thermal_efficiency", "hot_reservoir_temperature", "cold_reservoir_temperature"),
        _law_carnot,
        "no heat engine between two reservoirs beats 1 - Tc/Th"),
    Law("optical_energy_closure", ("reflectance", "transmittance", "absorptance"),
        _law_optical_closure, "R + T + A = 1"),
    Law("shockley_queisser_current", ("band_gap", "short_circuit_current_density"),
        _law_sq_current, "Jsc cannot exceed the charge on every above-gap AM1.5G photon", severity="conditional",
        exception="the bound assumes the AM1.5G spectrum at the stated irradiance and one junction"),
    Law("shockley_queisser_efficiency", ("band_gap", "power_conversion_efficiency"),
        _law_sq_efficiency, "a single junction at one sun cannot beat the detailed-balance limit for its gap", severity="conditional",
        exception="the bound is for ONE junction at one sun. A multijunction stack or a concentrator legitimately exceeds it, and this claim carries no way to declare either"),
    Law("open_circuit_voltage_below_gap", ("band_gap", "open_circuit_voltage"),
        _law_voc_below_gap, "q Voc <= Eg", severity="conditional",
        exception="a module wires cells in series: a 60-cell silicon module has Voc = 37 V against a 1.12 eV gap, and this claim carries no cell count"),
    Law("photovoltaic_identity",
        ("short_circuit_current_density", "open_circuit_voltage", "fill_factor",
         "power_conversion_efficiency"),
        _law_pce_identity, "eta = Jsc Voc FF / Pin"),
    Law("effective_below_molecular_diffusivity",
        ("effective_diffusivity", "molecular_diffusivity"),
        _law_effective_diffusivity, "D_eff <= D"),
    Law("porosity_bounds_effective_diffusivity",
        ("effective_diffusivity", "molecular_diffusivity", "porosity"),
        _law_bruggeman, "D_eff <= D * porosity"),
    Law("faradaic_capacity_limit",
        ("specific_capacity", "molar_mass", "electrons_transferred"),
        _law_capacity_faraday, "specific capacity <= n F / M"),
    Law("energy_below_capacity_times_voltage",
        ("specific_energy", "specific_capacity", "cell_voltage"),
        _law_energy_density, "specific energy <= capacity x voltage"),
    Law("arrhenius_consistency",
        ("rate_constant", "pre_exponential_factor", "activation_energy", "temperature"),
        _law_arrhenius, "k = A exp(-Ea/RT)"),
    Law("equilibrium_free_energy_consistency",
        ("equilibrium_constant", "gibbs_free_energy", "temperature"),
        _law_van_t_hoff, "K = exp(-dG/RT)"),
    Law("gibbs_definition",
        ("gibbs_free_energy", "enthalpy", "entropy_change", "temperature"),
        _law_gibbs, "dG = dH - T dS"),
    Law("heat_capacity_ordering", ("cp", "cv"), _law_cp_ge_cv, "Cp >= Cv"),
    Law("debye_length_consistency",
        ("debye_length", "ionic_strength", "relative_permittivity", "temperature"),
        _law_debye, "lambda_D = sqrt(eps R T / (2 F^2 I))"),
    Law("wien_displacement", ("peak_wavelength", "temperature"), _law_wien,
        "lambda_max T = 2.8977719e-3 m K"),
    Law("stefan_boltzmann_limit", ("emissive_power", "temperature"), _law_stefan,
        "emitted power <= emissivity sigma T^4", severity="conditional",
        exception="near-field radiative flux exceeds the blackbody limit by three decades "
                  "at 30 nm gaps (Shen 2009), and sub-wavelength objects emit above it in "
                  "the far field (Thompson 2018)"),
    Law("ideal_gas_consistency", ("pressure", "concentration", "temperature"),
        _law_ideal_gas, "P = c R T within 10 %"),
    Law("loading_below_saturation", ("loading", "saturation_loading"),
        _law_loading_saturation, "q <= q_sat"),
    Law("loading_below_henry_tangent", ("loading", "henry_constant", "pressure"),
        _law_henry_upper_bound, "q <= K_H P for a concave isotherm", severity="conditional",
        exception="IUPAC Type III and Type V isotherms are convex at low pressure -- water "
                  "on hydrophobic carbons and on MOF-801 -- and gate-opening frameworks "
                  "such as MIL-53 and ZIF-8 take up far more than their initial slope"),
    Law("composition_sums_to_one", ("mole_fraction_sum",), _law_mole_fraction_sum,
        "sum of mole fractions = 1"),
    Law("drude_conductivity_consistency",
        ("electrical_conductivity", "number_density", "mobility"),
        _law_conductivity_einstein, "sigma = n q mu"),
    Law("transition_state_prefactor", ("unimolecular_rate_constant", "temperature"),
        _law_tst_unimolecular, "k_uni <= kT/h", severity="conditional",
        exception="the transition-state prefactor is kT/h times Q_ts/Q, which exceeds one "
                  "for a loose transition state: barrierless bond fissions such as "
                  "C2H6 -> 2CH3 have A-factors near 1e16.5 per second"),
    Law("conversion_below_equilibrium", ("conversion", "equilibrium_conversion"),
        _law_conversion_below_equilibrium, "X <= X_eq", severity="conditional",
        exception="removing a product moves the conversion of the fed reactant without "
                  "touching the equilibrium constant. A Pd-membrane steam reformer reaches "
                  "80 % against a 50 % closed-system equilibrium (Uemiya 1991), and "
                  "reactive distillation and sorption-enhanced reforming do the same"),
    Law("electroneutrality", ("charge_balance_residual",), _law_charge_balance,
        "sum z_i c_i = 0"),
]

# Quantities that appear only inside laws and need a dimension but no standalone bound.
_LAW_ONLY_DIMENSIONS = {
    "pre_exponential_factor": None,           # units follow the reaction order
    "gibbs_free_energy": MOLAR_ENERGY,
    "enthalpy": MOLAR_ENERGY,
    "entropy_change": MOLAR_ENTROPY,
    "cp": None, "cv": None,                   # molar or specific, checked pairwise instead
    "peak_wavelength": LENGTH,
    "emissive_power": IRRADIANCE,
    "speed_of_sound": VELOCITY,
    "charge_number": DIMENSIONLESS,
    "unimolecular_rate_constant": FREQUENCY,
    "equilibrium_conversion": DIMENSIONLESS,
    "charge_balance_residual": CONCENTRATION,
    "mole_fraction_sum": DIMENSIONLESS,
    # Declaration flags. A law that needs to know the phase, the spectrum shape or the
    # rate expression asks for one of these and abstains without it.
    "gas_phase": DIMENSIONLESS,
    "blackbody": DIMENSIONLESS,
    "temperature_exponent": DIMENSIONLESS,
    "junctions": DIMENSIONLESS,
    "cells_in_series": DIMENSIONLESS,
    "concentration_ratio": DIMENSIONLESS,
}


# --------------------------------------------------------------------------------------
# the screen
# --------------------------------------------------------------------------------------

class _SIValues(dict):
    """SI magnitudes, carrying each entry's dimension so laws can test commensurability."""

    def __init__(self):
        super().__init__()
        self.dims: dict[str, tuple] = {}

    def put(self, key: str, value: float, dim: tuple) -> None:
        self[key] = value
        self.dims[key] = dim

    def setdefault_q(self, key: str, value: float, dim: tuple) -> None:
        if key not in self:
            self.put(key, value, dim)

    def commensurate(self, *names: str) -> bool:
        seen = [self.dims[n] for n in names if n in self.dims]
        return len(seen) == len(names) and all(d == seen[0] for d in seen)


def _coerce(entry):
    """Accept [value, unit], {"value":..,"unit":..}, or a bare number (dimensionless)."""
    if isinstance(entry, dict):
        if "value" not in entry:
            raise PhysLiteError("a quantity object must carry a 'value'")
        # A MISSING unit is unknown, not dimensionless. Substituting "-" turned a
        # data-completeness gap into a dimension refutation.
        return float(entry["value"]), entry.get("unit", None)
    if isinstance(entry, (list, tuple)):
        if len(entry) != 2:
            raise PhysLiteError("a quantity pair must be exactly [value, unit]")
        return float(entry[0]), str(entry[1])
    if isinstance(entry, bool):
        raise PhysLiteError("a boolean is not a physical quantity")
    if isinstance(entry, (int, float)):
        return float(entry), "-"
    raise PhysLiteError(f"cannot read {entry!r} as a quantity")


def screen(claim: dict, strict_units: bool = None) -> dict:
    """Screen a claim against dimensions and hard laws. See the module docstring.

    `strict_units` is accepted and ignored. It used to make an unparseable unit a
    refutation, which conflated "this file has no entry for that symbol" with "this
    number is impossible". Unparseable units are now always reported under
    `unparsed_units` and never contribute to a verdict.
    """
    del strict_units
    started = time.perf_counter()
    if not isinstance(claim, dict):
        raise PhysLiteError("a claim is a mapping from quantity name to [value, unit]")

    checks: list[dict] = []
    si = _SIValues()
    unrecognised: list[str] = []
    unparsed: list[dict] = []
    fractions: list[float] = []

    for raw_name, entry in claim.items():
        try:
            value, unit = _coerce(entry)
        except PhysLiteError as exc:
            checks.append({"check": f"read:{raw_name}", "kind": "input",
                           "status": "malformed", "detail": str(exc)})
            continue

        if not math.isfinite(value):
            checks.append({"check": f"finite:{raw_name}", "kind": "input",
                           "status": "refuted",
                           "detail": f"{raw_name} is {value!r}; a physical quantity is finite"})
            continue

        try:
            si_value, dim = to_si(value, unit)
        except (UnitError, ValueError, ZeroDivisionError, OverflowError,
                ArithmeticError, TypeError) as exc:
            # A unit PhysLite cannot parse means PhysLite learned nothing about this
            # quantity. It emphatically does not mean the physics is contradicted, and
            # reporting it as a refutation would let a gap in this file's unit table
            # masquerade as a discovery about the world. It is recorded loudly instead,
            # because silently skipping a quantity is the false-negative channel here.
            unparsed.append({"quantity": raw_name, "unit": unit, "reason": str(exc)})
            checks.append({"check": f"unit:{raw_name}", "kind": "dimension",
                           "status": "malformed", "detail": str(exc)})
            continue

        quantity, ambiguous, exact_name, stem_name = resolve_quantity(raw_name, dim)
        key = normalise_name(raw_name)
        if ambiguous:
            names = sorted({o.name for o in candidates_for(raw_name)[0]})
            unrecognised.append(raw_name)
            checks.append({
                "check": f"ambiguous:{key}", "kind": "dimension", "status": "not_applicable",
                "detail": (f"{raw_name} could be any of {names}, and the unit {unit!r} "
                           f"([{dim_str(dim)}]) matches none of them. PhysLite will not "
                           f"guess which quantity this is, so nothing was checked."),
            })
            si.put(key, si_value, dim)
            continue
        if quantity is None and key not in _LAW_ONLY_DIMENSIONS:
            unrecognised.append(raw_name)
            si.put(key, si_value, dim)
            continue

        expected = quantity.dim if quantity is not None else _LAW_ONLY_DIMENSIONS.get(key)
        if expected is not None and dim != expected and not exact_name:
            unrecognised.append(raw_name)
            si.put(key, si_value, dim)
            continue
        if expected is not None and dim != expected:
            checks.append({
                "check": f"dimension:{key}", "kind": "dimension", "status": "refuted",
                "detail": (f"{raw_name} was given as {value:g} {unit}, whose dimension is "
                           f"[{dim_str(dim)}], but {(quantity.name if quantity else key)} "
                           f"is [{dim_str(expected)}]. This is not a tolerance question: "
                           f"the two cannot be the same quantity."),
            })
            continue

        checks.append({"check": f"dimension:{key}", "kind": "dimension", "status": "passed",
                       "detail": f"{value:g} {unit} = {si_value:.6g} SI, [{dim_str(dim)}]"})

        if quantity is not None:
            canonical = quantity.name
            si.setdefault_q(canonical, si_value, dim)
            si.put(key, si_value, dim)
            # Also register the stripped stem, so a law that asks for
            # `effective_diffusivity` finds a parameter named
            # `effective_diffusivity_m2_per_s`. Without this the suffix stripping resolves
            # the quantity but the law still cannot see it.
            if stem_name:
                si.setdefault_q(stem_name, si_value, dim)
            lo, hi = quantity.low, quantity.high
            # A closed bound gets a floating-point tolerance: a solver that returns
            # -2.7e-15 for an absorbed fraction has computed zero, and calling that a
            # violation of energy conservation would be a false accusation. An open bound
            # stays exact, because "strictly above zero" is precisely the statement that
            # a value of zero breaks.
            # The floor of 1.0 let every quantity whose natural SI magnitude is below
            # 1e-9 escape its bound entirely -- a band gap of -3 eV is -4.8e-19 J, and a
            # NEGATIVE BAND GAP was admissible. The tolerance is now relative to the
            # quantity's own scale, with an absolute floor only where the bound itself is
            # at zero and the value is denormal.
            scale = max(abs(lo or 0.0), abs(hi or 0.0), abs(si_value), 1e-300)
            tol = 1e-9 * scale
            bad = None
            hard_bad = None
            if quantity.hard_low is not None and si_value < quantity.hard_low - tol:
                hard_bad = f"below {quantity.hard_low:g} SI"
            if quantity.hard_high is not None and si_value > quantity.hard_high + tol:
                hard_bad = f"above {quantity.hard_high:g} SI"
            if lo is not None:
                if quantity.low_open and si_value <= lo:
                    bad = f"at or below {lo:g} SI"
                elif not quantity.low_open and si_value < lo - tol:
                    bad = f"below {lo:g} SI by more than floating-point round-off"
            if hi is not None:
                if quantity.high_open and si_value >= hi:
                    bad = f"at or above {hi:g} SI"
                elif not quantity.high_open and si_value > hi + tol:
                    bad = f"above {hi:g} SI by more than floating-point round-off"
            if not exact_name and any(mark in key for mark in _DELTA_MARKERS):
                # A name that turns a quantity into a signed INCREMENT keeps the
                # dimension and loses the bound: `temperature_difference_K` stems to
                # `temperature`, and a -15 K difference is ordinary, but refuting it
                # reached the lane as `contradicted` -- discard the candidate. A merely
                # decorated name such as `porosity_fraction` is still the quantity itself
                # and keeps its bound.
                bad = hard_bad = None
            if hard_bad is not None:
                checks.append({
                    "check": f"hard_bound:{canonical}", "kind": "bound",
                    "status": "refuted", "severity": "hard",
                    "detail": (f"{raw_name} = {value:g} {unit} = {si_value:.6g} SI is "
                               f"{hard_bad}. Every documented exception to the ordinary "
                               f"bound on this quantity still lies inside this one."),
                })
            elif bad is not None:
                checks.append({
                    "check": f"bound:{canonical}", "kind": "bound",
                    "status": "refuted" if quantity.severity == "hard" else "implausible",
                    "severity": quantity.severity,
                    "detail": (f"{raw_name} = {value:g} {unit} = {si_value:.6g} SI is {bad}. "
                               f"{quantity.why}."
                               + (f" This bound has documented exceptions and is therefore "
                                  f"not a refutation: {quantity.exception}."
                                  if quantity.severity == "conditional" else "")),
                })
            elif lo is not None or hi is not None:
                span = ("[" + ("-inf" if lo is None else f"{lo:g}") + ", "
                        + ("inf" if hi is None else f"{hi:g}") + "] SI")
                checks.append({"check": f"bound:{canonical}", "kind": "bound",
                               "status": "passed",
                               "detail": f"{si_value:.6g} lies in {span}. {quantity.why}."})
            if canonical in ("mole_fraction", "mass_fraction", "volume_fraction"):
                fractions.append(si_value)
        else:
            si.put(key, si_value, dim)

    # Only sum fractions that are EXPLICITLY indexed components of one stream on one
    # basis: keys like mole_fraction_1, mole_fraction_2. Summing every fraction in sight
    # added a mole fraction to a mass fraction, and an inlet composition to an outlet
    # composition, and then refuted ordinary two-stream process data. For O2 in air the
    # mole fraction and the volume fraction are both 0.21 and both correct; their sum is
    # not a composition.
    indexed: dict[str, list[float]] = {}
    for raw_name, entry in claim.items():
        key = normalise_name(raw_name)
        for base in ("mole_fraction", "mass_fraction", "volume_fraction"):
            if key.startswith(base + "_") and key[len(base) + 1:].isdigit():
                try:
                    indexed.setdefault(base, []).append(_coerce(entry)[0])
                except PhysLiteError:
                    pass
    for base, values in indexed.items():
        if len(values) >= 2:
            si.put("mole_fraction_sum", sum(values), DIMENSIONLESS)
            break

    for law in LAWS:
        if not all(name in si for name in law.requires):
            continue
        try:
            outcome, detail = law.check(si)
        except (ZeroDivisionError, ValueError, OverflowError) as exc:
            checks.append({"check": law.name, "kind": "law", "status": "malformed",
                           "detail": f"{law.statement}: {exc}"})
            continue
        if outcome is None:
            checks.append({"check": law.name, "kind": "law", "status": "not_applicable",
                           "detail": detail})
        else:
            if outcome:
                status = "passed"
            else:
                status = "refuted" if law.severity == "hard" else "implausible"
            checks.append({"check": law.name, "kind": "law", "status": status,
                           "severity": law.severity,
                           "detail": f"{law.statement}. {detail}"
                                     + (f" This law has documented exceptions and is "
                                        f"therefore not a refutation: {law.exception}."
                                        if (law.severity == "conditional"
                                            and status == "implausible") else "")})

    refutations = [c for c in checks if c["status"] == "refuted"]
    implausible = [c for c in checks if c["status"] == "implausible"]
    tested = [c for c in checks if c["status"] in ("passed", "refuted", "implausible")]
    if refutations:
        verdict = "refuted"
    elif implausible:
        verdict = "implausible"
    elif tested:
        verdict = "admissible"
    else:
        verdict = "insufficient_input"

    return {
        "tool": "physlite",
        "version": "1.0",
        "verdict": verdict,
        "verdict_meaning": {
            "refuted": "a law with no known physical exception is violated; this claim "
                       "cannot be right and no solver should be run on it",
            "implausible": "a bound was crossed that holds for ordinary materials and "
                           "devices but has documented real exceptions, which are named "
                           "in the check detail. This is a flag for a human, never a "
                           "contradiction",
            "admissible": "nothing here refuted it. This is NOT support. It only means the "
                          "claim survived a screen that costs a millisecond",
            "insufficient_input": "no applicable check could run, so nothing was learned",
        }[verdict],
        "refuted_by": [c["check"] for c in refutations],
        "implausible_by": [c["check"] for c in implausible],
        "checks_run": len(tested),
        "laws_applied": len([c for c in checks if c["kind"] == "law"
                             and c["status"] in ("passed", "refuted", "implausible")]),
        "unrecognised_quantities": unrecognised,
        "unparsed_units": unparsed,
        "checks": checks,
        "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


# --------------------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------------------

def _cmd_dim(argv) -> int:
    if not argv:
        print("usage: physlite.py dim '<unit expression>'", file=sys.stderr)
        return 2
    for text in argv:
        try:
            scale, dim = parse_unit(text)
        except UnitError as exc:
            print(json.dumps({"unit": text, "error": str(exc)}))
            return 3
        print(json.dumps({"unit": text, "si_scale": scale, "dimension": dim_str(dim),
                          "exponents": {b: str(e) for b, e in zip(BASE, dim) if e != 0}},
                         indent=2))
    return 0


def _cmd_quantities(argv) -> int:
    needle = argv[0].lower() if argv else ""
    seen = []
    for quantity in _QUANTITY_LIST:
        names = (quantity.name,) + quantity.aliases
        if needle and not any(needle in n for n in names):
            continue
        seen.append({
            "quantity": quantity.name,
            "dimension": dim_str(quantity.dim),
            "hard_low": quantity.low,
            "hard_high": quantity.high,
            "why": quantity.why,
            "aliases": list(quantity.aliases),
        })
    print(json.dumps({"count": len(seen), "quantities": seen}, indent=2))
    return 0


def _cmd_laws(argv) -> int:
    print(json.dumps({
        "count": len(LAWS),
        "laws": [{"law": law.name, "statement": law.statement,
                  "requires": list(law.requires)} for law in LAWS],
    }, indent=2))
    return 0


def _cmd_screen(argv) -> int:
    if argv and argv[0] == "--file":
        if len(argv) < 2:
            print("usage: physlite.py screen --file <path>", file=sys.stderr)
            return 2
        with open(argv[1], encoding="utf-8") as fh:
            claim = json.load(fh)
    elif argv:
        claim = json.loads(argv[0])
    else:
        claim = json.load(sys.stdin)
    try:
        result = screen(claim)
    except PhysLiteError as exc:
        print(json.dumps({"tool": "physlite", "verdict": "malformed_claim",
                          "detail": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"refuted": 3, "implausible": 5, "admissible": 0,
            "insufficient_input": 1}[result["verdict"]]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    command, rest = argv[0], argv[1:]
    table = {"dim": _cmd_dim, "quantities": _cmd_quantities, "laws": _cmd_laws,
             "screen": _cmd_screen}
    if command not in table:
        print(f"unknown command {command!r}; try dim, quantities, laws, screen",
              file=sys.stderr)
        return 2
    return table[command](rest)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
