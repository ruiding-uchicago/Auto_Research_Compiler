#!/usr/bin/env python3
"""How thick a membrane a differential-pressure PEM water electrolyser may use, and how coarse
a titanium porous transport layer it can be paired with.

THE DECISION
------------
A PEM water-electrolyser membrane-electrode assembly is the mirror image of a fuel cell: liquid
water goes IN at the anode and oxygen gas comes OUT, the anode current collector is sintered
titanium rather than carbon paper because carbon corrodes at anodic potentials, and the machine
runs at 1-3 A/cm^2 rather than 1. It is also usually run with a PRESSURISED cathode -- hydrogen
delivered at tens of bar with the anode near ambient -- which is what makes the membrane a real
design decision rather than a catalogue choice.

Thin is cheap ohmically. The membrane is by far the largest ohmic term in a PEMWE: at 2 A/cm^2 a
180 um PFSA membrane of 10 S/m costs 360 mV, and a 100 um one costs 200 mV. Nothing else on the
anode side comes close -- the titanium PTL's own electronic resistance is provably negligible,
which this study computes rather than assumes.

Thin is dangerous. Hydrogen permeates the membrane from the pressurised cathode into the anode
oxygen, and the crossover flux goes as 1/thickness. The anode gas is oxygen, so what accumulates
is an H2/O2 mixture whose lower flammability limit is 4 vol%. Worse, the dilution improves with
current: at high load there is plenty of oxygen to dilute the hydrogen, and the dangerous
condition is TURNDOWN. So the real question is not "what is the crossover" but "how far down can
this MEA be throttled before the anode gas becomes flammable", and the membrane thickness is set
by that floor and not by the rated point.

So the decision is: at a DECLARED 2.0 A/cm^2 rating and a DECLARED 30 bar cathode, how thick
should the membrane be, how deep a turndown may the MEA be certified for, and how coarse may the
titanium PTL's surface openings be before the anode catalyst layer can no longer collect the
current across them?

WHY THE ANSWER IS SET BY A REFUSAL, AND WHY THE MEASURED INTERVAL IS PART OF IT
-------------------------------------------------------------------------------
The thin membranes are not eliminated by a computed loss. They are eliminated because at the
certified minimum load their crossover puts the anode gas past the declared safety ceiling, and
past that point NO ohmic loss and no PTL pairing is published for them at all. That matters
because the withheld numbers flatter them twice over: a thinner membrane has a LOWER ohmic loss
AND leaves more of the anode allowance for a coarser, cheaper PTL. A study that reported only the
candidates that produced an answer would have shown a loss curve falling monotonically towards
the thin end, with the minimum in exactly the wrong place.

And one refusal is made by the UNCERTAINTY rather than by the number. At a 0.5 A/cm^2 minimum
load the 200 um membrane clears the safety ceiling -- 1.59 vol% against 1.60 -- by 0.34 %, which
is a fifth of its own measured discretisation interval of 1.41 %. The study refuses it as
unresolved rather than admitting it, and that single refusal is the difference between certifying
a 2:1 turndown and claiming a 4:1 one. The interval is not decoration here; it is the reason the
answer is what it is.

WHERE THE UNCERTAINTY COMES FROM, AND WHY THIS ENGINE HAS ONE AT ALL
--------------------------------------------------------------------
The transport engine reduces to the closed-form identity D_eff = D*porosity/tortuosity when its
volumetric sink is switched off, and then publishes a discretisation interval of about 1e-14 that
bounds arithmetic rather than physics -- the engine says so itself in a warning gate. This study
does not run it that way. A differential-pressure PEMWE membrane carries a distributed platinum
recombination catalyst, which is a first-order sink on dissolved hydrogen, so the engine is
solving a genuine reaction-diffusion problem at a Thiele modulus of about two. Its refinement
ladder is then INFORMATIVE: a real, non-degenerate, three-rung interval of 0.05 % to 1.8 %
depending on thickness, which is what the safety rule is applied to. The no-recombination limit
is retained as a negative control, and it is the case where the interval collapses to round-off
and the rule could not be applied honestly at all.

WHAT THE ENGINES ARE DOING
--------------------------
Crossover is one-dimensional Fickian permeation of dissolved hydrogen through a dense slab with a
first-order homogeneous sink -- exactly the equation the pore-network engine solves. The membrane
is dense, so the engine's porous reduction is set to unity, and that is the one envelope warning
this study accepts; a rescaling that puts the porosity back inside the recommended range while
dividing the diffusivity by the same factor is bit-for-bit identical, which is measured rather
than asserted.

Current collection in the anode catalyst layer is a thin-sheet Poisson problem. A sintered
titanium PTL touches the catalyst layer only over its solid fraction; the current generated over
each uncontacted opening has to travel sideways through a 1.7 um iridium-oxide layer to the
nearest titanium contact, and that penalty grows as the square of the opening. The physical
source density, 1.2e10 W/m^3, is outside the engine's HARD domain, so the problem is solved in a
declared rescaled form -- lengths multiplied by a thousand, source divided by a million -- which
leaves the peak exactly invariant because Poisson depends only on the group q*L^2/sigma. That
rescaling puts every parameter inside its recommended range, so the field arms carry no envelope
warning at all, and a second scale measures that the invariance is exact.

WHAT IS NOT BUILT, AND ONE ARM THAT IS REFUSED RATHER THAN OMITTED
------------------------------------------------------------------
No OER kinetics, no iridium loading, no cell voltage, no polarisation curve, no efficiency and no
hydrogen production rate. The lane's `hydrogen_electrode_catalyst` study handles catalyst-surface
descriptors on the hydrogen side and nothing here touches or contradicts it; an oxygen-evolution
analogue would face the problem the lane's unregistered ORR pilot already found, that a
two-intermediate descriptor establishes neither an overpotential nor an activity ranking.

No two-phase flow. Two transport arms that a reader would reasonably expect are refused with the
arithmetic that refuses them rather than omitted. Oxygen evacuation through the anode PTL cannot
be modelled as Fickian diffusion at all: the anode gas is oxygen over liquid water, so its oxygen
partial pressure is pinned at the total pressure minus the vapour pressure everywhere and there
is no diffusive headroom -- gas leaves convectively, as bubbles. And hydrogen permeation cannot
be modelled as diffusion through the membrane's hydrated water domain either: the product of
hydrogen's diffusivity and solubility in water, reduced by the water volume fraction and the
tortuosity of that domain under either of the two closures normally used for it, lands about
three orders of magnitude below a measured PFSA permeability. Permeation runs through the
fluorocarbon free volume, so the permeability is entered as the declared measured property it is
rather than decomposed into a geometry that would be wrong by a factor of a thousand.

No mechanics. This is the arm the study wanted and could not have, and the refusal is retained as
evidence rather than written as a sentence: three elasticity runs -- the membrane bridging a PTL
opening, the titanium PTL bridging a flow-field channel, and the hydrated membrane in uniaxial
compression under a stack clamping load -- all return out_of_scope, on the engine's own
slenderness and small-strain envelope gates. A 180 um membrane over a 200 um pore is not a thin
plate, and titanium is far too stiff to leave the linear small-strain regime at stack pressures.
So no compression limit, no intrusion and no PTL stiffness requirement is claimed.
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


STUDY_ID = _cfg("STUDY_ID", "pemwe_mea_membrane_ptl")
TRANSPORT_ENGINE = _cfg("TRANSPORT_ENGINE", "openpnm_transport")
FIELD_ENGINE = _cfg("FIELD_ENGINE", "skfem_poisson")
MECHANICAL_ENGINE = _cfg("MECHANICAL_ENGINE", "skfem_elasticity")

# --- physical constants (CODATA; declared, not fitted) -------------------------------------
FARADAY = _cfg("FARADAY", 96485.33212)                 # C/mol
ELECTRONS_PER_O2 = _cfg("ELECTRONS_PER_O2", 4)
ELECTRONS_PER_H2 = _cfg("ELECTRONS_PER_H2", 2)

# --- the operating environment, DECLARED --------------------------------------------------
TEMPERATURE_K = _cfg("TEMPERATURE_K", 353.15)                                  # 80 C
# The rated current density is an INPUT and is not selected. Every ohmic number below is
# evaluated here; the safety rule is evaluated at the minimum load, which IS selected.
RATED_CURRENT_DENSITY_A_PER_M2 = _cfg("RATED_CURRENT_DENSITY_A_PER_M2", 2.0e4)                  # 2.0 A/cm^2
# Differential-pressure operation: hydrogen delivered at 30 bar, anode near ambient. This is
# the pressure that drives the crossover and it is declared, not selected.
CATHODE_H2_PRESSURE_PA = _cfg("CATHODE_H2_PRESSURE_PA", 30.0e5)

# --- the membrane, as three declared measured properties ----------------------------------
# Hydrogen permeability of a hydrated PFSA membrane at 80 C. This single number divides every
# crossover flux in the study, so a sensitivity ladder over it is retained and the selection is
# re-derived on each rung. Decomposed as P = D*S because the engine wants a diffusivity and a
# concentration; only the product matters to the flux and that is measured below.
MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA = _cfg("MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA", 3.0e-14)
MEMBRANE_H2_SOLUBILITY_MOL_PER_M3_PA = _cfg("MEMBRANE_H2_SOLUBILITY_MOL_PER_M3_PA", 2.0e-5)
MEMBRANE_H2_DIFFUSIVITY_M2_PER_S = (MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA
                                    / MEMBRANE_H2_SOLUBILITY_MOL_PER_M3_PA)
# Through-plane proton conductivity of a fully hydrated PFSA membrane at 80 C. A single declared
# number that divides every membrane ohmic loss here; it is NOT decomposed into a water-domain
# conductivity and a tortuosity closure, because two named closures for that disagree by a
# factor of five and would put the ohmic loss between 0.09 and 0.43 ohm cm^2, which is a wider
# claim than this study needs or can defend. Every loss is published beside it and rescalable.
MEMBRANE_PROTON_CONDUCTIVITY_S_PER_M = _cfg("MEMBRANE_PROTON_CONDUCTIVITY_S_PER_M", 10.0)
# Distributed platinum recombination activity, first order in dissolved hydrogen. Declared, not
# selected: this study does not derive a platinum loading, which would need real kinetics.
RECOMBINATION_RATE_CONSTANT_PER_S = _cfg("RECOMBINATION_RATE_CONSTANT_PER_S", 0.2)

# --- the anode catalyst layer, as two declared properties ----------------------------------
# 1 mg/cm^2 of iridium oxide at about half porosity. The sheet conductance sigma*t is what
# resists in-plane current collection across an uncontacted PTL opening.
CATALYST_LAYER_THICKNESS_M = _cfg("CATALYST_LAYER_THICKNESS_M", 1.7e-6)
CATALYST_LAYER_CONDUCTIVITY_S_PER_M = _cfg("CATALYST_LAYER_CONDUCTIVITY_S_PER_M", 2.0e3)

# --- the safety rule ------------------------------------------------------------------------
# Lower flammability limit of hydrogen in oxygen, the standard 4 vol%. The declared design limit
# is half of it, the usual alarm threshold, and a further margin is required on top.
LFL_H2_IN_O2_VOL_FRACTION = _cfg("LFL_H2_IN_O2_VOL_FRACTION", 0.04)
SAFETY_LIMIT_VOL_FRACTION = 0.5 * LFL_H2_IN_O2_VOL_FRACTION
REQUIRED_SAFETY_MARGIN = _cfg("REQUIRED_SAFETY_MARGIN", 1.25)
CROSSOVER_CEILING_VOL_FRACTION = SAFETY_LIMIT_VOL_FRACTION / REQUIRED_SAFETY_MARGIN

# The anode-side ohmic allowance in a 2 A/cm^2 loss breakdown: membrane through-plane plus
# catalyst-layer in-plane current collection.
ANODE_OHMIC_ALLOWANCE_V = _cfg("ANODE_OHMIC_ALLOWANCE_V", 0.450)

# --- the axes -------------------------------------------------------------------------------
MEMBRANE_THICKNESSES_M = _cfg("MEMBRANE_THICKNESSES_M", [25.0e-6, 50.0e-6, 100.0e-6, 125.0e-6, 180.0e-6, 200.0e-6, 250.0e-6])
MINIMUM_LOADS_A_PER_M2 = _cfg("MINIMUM_LOADS_A_PER_M2", [5.0e3, 1.0e4, 1.5e4, 2.0e4])
PTL_OPENINGS_M = _cfg("PTL_OPENINGS_M", [100.0e-6, 200.0e-6, 300.0e-6, 400.0e-6, 600.0e-6, 700.0e-6, 800.0e-6])
PTL_OPENING_ASPECT_RATIOS = _cfg("PTL_OPENING_ASPECT_RATIOS", [1.0, 2.0, 4.0, 10.0])
PERMEABILITY_SCALES = _cfg("PERMEABILITY_SCALES", [0.5, 1.0, 2.0])
RECOMBINATION_ACTIVITIES_PER_S = _cfg("RECOMBINATION_ACTIVITIES_PER_S", [0.0, 0.05, 0.2, 0.8])

# --- solver settings ------------------------------------------------------------------------
TRANSPORT_AREA_M2 = _cfg("TRANSPORT_AREA_M2", 1.0e-4)                              # 1 cm^2
NOMINAL_N_PORES = _cfg("NOMINAL_N_PORES", 41)
CROSS_CHECK_N_PORES = _cfg("CROSS_CHECK_N_PORES", 81)
NOMINAL_REFINEMENT_LEVEL = _cfg("NOMINAL_REFINEMENT_LEVEL", 5)
CROSS_CHECK_REFINEMENT_LEVEL = _cfg("CROSS_CHECK_REFINEMENT_LEVEL", 6)
# The Poisson problem depends only on q*L^2/sigma, so the whole problem may be restated at a
# different length scale with the source divided by its square. LENGTH_SCALE puts every
# parameter inside the engine's recommended range; the control scale measures that it is exact.
LENGTH_SCALE = _cfg("LENGTH_SCALE", 1.0e3)
CONTROL_LENGTH_SCALE = _cfg("CONTROL_LENGTH_SCALE", 5.0e2)
# The dense-membrane setting: no porous reduction at all. The rescaling control divides the
# porosity and multiplies the diffusivity, which cannot change D*porosity/tortuosity.
DENSE_POROSITY = _cfg("DENSE_POROSITY", 1.0)
DENSE_TORTUOSITY = _cfg("DENSE_TORTUOSITY", 1.0)
RESCALE_POROSITY = _cfg("RESCALE_POROSITY", 0.8)
WORKER_TIMEOUT_S = _cfg("WORKER_TIMEOUT_S", 1200.0)

# The one envelope warning this study accepts, and the reason it is inert. A dense polymer
# membrane is the engine's own documented "porosity 1 is an open channel" configuration: there
# is no porous reduction to apply, so a warning that the porosity is above the range recommended
# for porous MEDIA is a statement about the intended application and not about validity. It is
# identical on every transport arm, it cancels from every comparison, and a rescaling control
# that puts the porosity back inside the recommended range measures that it does. Every OTHER
# envelope warning or failure disqualifies a candidate and no derived number is published for it.
ACCEPTED_ENVELOPE_WARNINGS = _cfg("ACCEPTED_ENVELOPE_WARNINGS", ("porosity_within_recommended_range",))

LADDER_GATE = _cfg("LADDER_GATE", "the_refinement_ladder_measured_something")


# ------------------------------------------------------------------ the declared derivations
def thiele_modulus(thickness_m: float, rate_constant_per_s: float,
                   diffusivity_m2_per_s: float) -> float:
    """L*sqrt(k/D): how far a permeating hydrogen molecule gets before it is recombined."""
    return thickness_m * math.sqrt(rate_constant_per_s / diffusivity_m2_per_s)


def cathode_face_concentration(scale: float = 1.0) -> float:
    """Dissolved hydrogen concentration at the cathode face of the membrane, Henry's law."""
    return MEMBRANE_H2_SOLUBILITY_MOL_PER_M3_PA * CATHODE_H2_PRESSURE_PA * scale


def anode_flux_from_primary_observable(apparent_diffusivity: float, thickness_m: float,
                                      phi: float, concentration: float) -> float:
    """Hydrogen flux reaching the ANODE face, in mol/(m^2 s), from the engine's observable.

    The engine's primary observable is defined by the INLET flux, N_in = D_app*c0/L. For the
    reaction-diffusion slab with c(0)=c0 and c(L)=0 the exact ratio of the two faces is
    N_out/N_in = 1/cosh(phi), which is what converts the observable into the quantity the safety
    rule needs while carrying the observable's own measured interval with it. The engine also
    publishes the outlet flux directly as a secondary and the two are required to agree.
    """
    return apparent_diffusivity * concentration / (thickness_m * math.cosh(phi))


def exact_anode_flux(thickness_m: float, rate_constant_per_s: float,
                     diffusivity_m2_per_s: float, concentration: float) -> float:
    """Closed-form N_out = D*c0*phi/(L*sinh(phi)) for the same slab. An exact-solution control."""
    phi = thiele_modulus(thickness_m, rate_constant_per_s, diffusivity_m2_per_s)
    if phi <= 0.0:
        return diffusivity_m2_per_s * concentration / thickness_m
    return diffusivity_m2_per_s * concentration * phi / (thickness_m * math.sinh(phi))


def exact_apparent_diffusivity(thickness_m: float, rate_constant_per_s: float,
                              diffusivity_m2_per_s: float) -> float:
    """Closed-form D_app = D*phi*coth(phi), the engine's own observable, computed here."""
    phi = thiele_modulus(thickness_m, rate_constant_per_s, diffusivity_m2_per_s)
    if phi <= 0.0:
        return diffusivity_m2_per_s
    return diffusivity_m2_per_s * phi / math.tanh(phi)


def anode_h2_volume_fraction(anode_h2_flux: float, current_density: float) -> float:
    """Hydrogen fraction of the dry anode gas: crossover flux over crossover plus evolved O2."""
    oxygen_flux = current_density / (ELECTRONS_PER_O2 * FARADAY)
    return anode_h2_flux / (anode_h2_flux + oxygen_flux)


def membrane_ohmic_loss_V(thickness_m: float,
                          current_density: float = RATED_CURRENT_DENSITY_A_PER_M2) -> float:
    """Through-plane proton ohmic drop, i*t/sigma. A declared-property derivation."""
    return current_density * thickness_m / MEMBRANE_PROTON_CONDUCTIVITY_S_PER_M


def catalyst_layer_source_density(current_density: float
                                  = RATED_CURRENT_DENSITY_A_PER_M2) -> float:
    """The thin-sheet source: -sigma*t*grad^2 V = i becomes -sigma*grad^2 V = i/t."""
    return current_density / CATALYST_LAYER_THICKNESS_M


def square_poisson_coefficient(terms: int = 199) -> float:
    """Peak of -grad^2 u = 1 on the unit square with zero Dirichlet edges, by Fourier series.

    Computed rather than tabulated so that the field engine is confronted with a closed form
    this file owns. The engine publishes its own exact series as a secondary and the two are
    required to agree.
    """
    total = 0.0
    for m in range(1, terms + 1, 2):
        for n in range(1, terms + 1, 2):
            sign = (-1.0) ** (((m - 1) // 2) + ((n - 1) // 2))
            total += sign / (m * n * (m * m + n * n))
    return (16.0 / math.pi ** 4) * total


SQUARE_POISSON_COEFFICIENT = square_poisson_coefficient()
STRIP_POISSON_COEFFICIENT = _cfg("STRIP_POISSON_COEFFICIENT", 0.125)          # exact 1-D limit, q*L^2/(8*sigma)


def exact_spreading_loss_V(opening_m: float, aspect_ratio: float = 1.0,
                           current_density: float
                           = RATED_CURRENT_DENSITY_A_PER_M2) -> float | None:
    """Closed-form peak in-plane potential rise over an uncontacted PTL opening.

    Only the square and the long strip have closed forms this file computes; the intermediate
    aspect ratios are reported from the engine and are not confronted with one.
    """
    coefficient = (SQUARE_POISSON_COEFFICIENT if aspect_ratio == 1.0
                   else STRIP_POISSON_COEFFICIENT if aspect_ratio >= 10.0 else None)
    if coefficient is None:
        return None
    return (coefficient * catalyst_layer_source_density(current_density) * opening_m * opening_m
            / CATALYST_LAYER_CONDUCTIVITY_S_PER_M)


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


def disqualifying_envelope_gates(record: dict[str, Any]) -> list[str]:
    """Envelope gates breached and not on the declared allowlist. These block a candidate."""
    return sorted(
        g["name"] for g in record.get("gates", [])
        if g.get("kind") == "envelope"
        and g.get("status") in ("warning", "failed")
        and g["name"] not in ACCEPTED_ENVELOPE_WARNINGS
    )


# ---------------------------------------------------------------------- the engine requests
def transport_request(thickness_m: float, *,
                      rate_constant_per_s: float = RECOMBINATION_RATE_CONSTANT_PER_S,
                      permeability_scale: float = 1.0,
                      porosity: float = DENSE_POROSITY,
                      n_pores: int = NOMINAL_N_PORES) -> dict[str, Any]:
    """One-dimensional permeation with a first-order recombination sink.

    `porosity` below 1 is used only by the rescaling control, which multiplies the diffusivity
    by the same factor so that D*porosity/tortuosity -- and therefore every flux -- is unchanged.
    """
    diffusivity = (MEMBRANE_H2_DIFFUSIVITY_M2_PER_S * permeability_scale
                   * (DENSE_POROSITY / porosity))
    return {
        "area_m2": TRANSPORT_AREA_M2,
        "diffusivity_m2_per_s": diffusivity,
        "inlet_concentration_mol_per_m3": cathode_face_concentration(),
        "outlet_concentration_mol_per_m3": 0.0,
        "length_m": thickness_m,
        "n_pores": n_pores,
        "porosity": porosity,
        "rate_constant_per_s": rate_constant_per_s,
        "tortuosity": DENSE_TORTUOSITY,
    }


def transport_case_name(thickness_m: float, *,
                        rate_constant_per_s: float = RECOMBINATION_RATE_CONSTANT_PER_S,
                        permeability_scale: float = 1.0,
                        porosity: float = DENSE_POROSITY,
                        n_pores: int = NOMINAL_N_PORES) -> str:
    name = f"membrane_t{thickness_m * 1e6:g}um_k{rate_constant_per_s:g}"
    if permeability_scale != 1.0:
        name += f"_perm{permeability_scale:g}x"
    if porosity != DENSE_POROSITY:
        name += f"_phi{porosity:g}rescaled"
    if n_pores != NOMINAL_N_PORES:
        name += f"_npores{n_pores}"
    return name


def field_request(opening_m: float, *, aspect_ratio: float = 1.0,
                  refinement_level: int = NOMINAL_REFINEMENT_LEVEL,
                  length_scale: float = LENGTH_SCALE) -> dict[str, Any]:
    """In-plane current collection in the anode catalyst layer across one PTL opening.

    -sigma*t*grad^2 V = i  ->  -sigma*grad^2 V = i/t, then restated at `length_scale` with the
    source divided by its square, which leaves q*L^2/sigma and hence the peak invariant.
    """
    return {
        "width_m": opening_m * length_scale,
        "height_m": opening_m * aspect_ratio * length_scale,
        "refinement_level": refinement_level,
        "source_density": float(f"{catalyst_layer_source_density() / length_scale ** 2:.12e}"),
        "thermal_conductivity_W_per_m_K": CATALYST_LAYER_CONDUCTIVITY_S_PER_M,
    }


def field_case_name(opening_m: float, *, aspect_ratio: float = 1.0,
                    refinement_level: int = NOMINAL_REFINEMENT_LEVEL,
                    length_scale: float = LENGTH_SCALE) -> str:
    name = (f"spreading_d{opening_m * 1e6:g}um_ar{aspect_ratio:g}"
            f"_level{refinement_level}")
    return name if length_scale == LENGTH_SCALE else name + f"_scale{length_scale:g}"


# The three mechanical geometries a reader would reasonably expect, each of which the engine
# refuses. Retained so that "no mechanics is claimed" is evidence and not a sentence.
MECHANICAL_PROBES = (
    ("membrane_over_ptl_opening",
     {"case_code": 2, "load_Pa": CATHODE_H2_PRESSURE_PA, "mesh_level": 2,
      "poisson_ratio": 0.40, "span_m": 200.0e-6, "width_m": 200.0e-6,
      "thickness_m": 180.0e-6, "youngs_modulus_Pa": 7.5e7},
     "the selected membrane bridging one 200 um titanium PTL surface opening under the full 30 "
     "bar differential, as a clamped plate. A 180 um sheet over a 200 um hole is not a thin "
     "plate and the engine says so: no membrane extrusion limit is claimed"),
    ("titanium_ptl_over_channel",
     {"case_code": 2, "load_Pa": CATHODE_H2_PRESSURE_PA, "mesh_level": 2,
      "poisson_ratio": 0.34, "span_m": 2.0e-3, "width_m": 6.0e-3,
      "thickness_m": 250.0e-6, "youngs_modulus_Pa": 4.65e10},
     "a 250 um sintered titanium PTL of Gibson-Ashby effective modulus at porosity 0.35 "
     "bridging a 2 mm flow-field channel under the full differential, as a clamped plate: the "
     "arm that would have bounded PTL thickness from below. Refused on slenderness"),
    ("membrane_uniaxial_clamping_compression",
     {"case_code": 0, "load_Pa": 2.0e6, "mesh_level": 2, "poisson_ratio": 0.40,
      "span_m": 180.0e-6, "width_m": 1.0e-3, "thickness_m": 1.0e-3,
      "youngs_modulus_Pa": 7.5e7},
     "the hydrated membrane in through-thickness compression under a 2 MPa stack clamping load: "
     "the arm that would have bounded the clamping pressure. At 2.7 % strain it is outside the "
     "engine's small-strain regime, so no clamping limit is claimed"),
)


def reusable(engine: str, case: str, supplied: dict[str, Any]):
    for path in sorted(RECORDS.glob(f"{engine}__{case}__*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))["record"]
            if record.get("request", {}).get("supplied") != supplied:
                continue
            if not verify(record):
                continue
            return record, path
        except (KeyError, TypeError, ValueError, OSError):
            continue
    return None


def execute(engine: str, case: str, supplied: dict[str, Any], *, reuse: bool):
    """Dispatch one engine and retain the record whatever verdict comes back.

    Refusals are retained exactly like successes. Four of the seven membranes and one of the
    four turndown depths are eliminated by them, and all three mechanical probes ARE them.
    """
    if reuse:
        cached = reusable(engine, case, supplied)
        if cached is not None:
            return cached[0], cached[1]
    record = run_one(engine, supplied, timeout=WORKER_TIMEOUT_S)
    record.pop("duration_seconds", None)
    path = RECORDS / f"{engine}__{case}__{record['result_sha256']}.json"
    write_json(path, {
        "schema": f"physroute.{STUDY_ID}.record.v1",
        "study_id": STUDY_ID, "case_id": case, "engine": engine,
        "record": record, "record_sha256": record["result_sha256"],
        "request_sha256": record["request_sha256"],
    })
    return record, path


def run(reuse: bool) -> dict[str, Any]:
    evidence: list[dict[str, Any]] = []
    seen_cases: set[str] = set()
    records_by_case: dict[str, dict[str, Any]] = {}
    rows_by_request: dict[str, dict[str, Any]] = {}

    def arm(engine: str, case: str, supplied: dict[str, Any], relevance: str,
            *, role: str | None = None) -> dict[str, Any]:
        """Dispatch, retain, and return a row. Identical requests are answered once.

        Two axes can ask the same question -- the recombination ladder passes through the
        declared activity and the permeability ladder through unity scale -- and retaining two
        records with identical supplied parameters would make every number indexed by those
        parameters ambiguous. The first name wins.
        """
        memo = f"{engine}|" + json.dumps(supplied, sort_keys=True)
        if memo in rows_by_request:
            return dict(rows_by_request[memo])
        record, path = execute(engine, case, supplied, reuse=reuse)
        records_by_case[case] = record
        supported = record["verdict"] == "supported"
        blocked = disqualifying_envelope_gates(record)
        if role is None:
            # Eligibility, not merely a `supported` verdict, is what puts a record on the
            # decision path: a run the engine answered while extrapolated outside its own
            # recommended range is retained and reported, but nothing rests on it.
            role = "decision_path" if (supported and not blocked) else "negative_control"
        if case not in seen_cases:
            seen_cases.add(case)
            evidence.append({
                "case_id": case, "engine": engine, "engine_id": engine, "role": role,
                "record_path": str(path.relative_to(HERE)),
                "record_sha256": record["result_sha256"],
                "record_file_sha256": file_sha256(path),
                "sha256": file_sha256(path),
                "solver_version": record["engine"]["version"],
                "verdict": record["verdict"],
                "application_relevance": relevance,
                "application_input_bindings": dict(supplied),
                "gate_summary": record.get("gate_summary"),
                "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                       if g.get("status") == "failed"),
                "warning_gates": sorted(g["name"] for g in record.get("gates", [])
                                        if g.get("status") == "warning"),
                "disqualifying_envelope_gates": blocked,
            })
        row = {
            "case_id": case, "verdict": record["verdict"],
            "engine_answered": supported,
            "eligible": bool(supported and not blocked),
            "failed_gates": sorted(g["name"] for g in record.get("gates", [])
                                   if g.get("status") == "failed"),
            "disqualifying_envelope_gates": blocked,
        }
        if supported:
            row["value"] = float(record["observable"]["value"])
            row["observable_name"] = record["observable"]["name"]
            row["uncertainty_kind"] = record["observable"]["uncertainty"].get("kind")
            row["uncertainty_half_width"] = record["observable"]["uncertainty"].get("half_width")
            row["uncertainty_relative_half_width"] = record["observable"]["uncertainty"].get(
                "relative_half_width")
            row["ladder_is_informative"] = next(
                (g["status"] == "passed" for g in record["gates"]
                 if g["name"] == LADDER_GATE), None)
        rows_by_request[memo] = dict(row)
        return row

    # -------------------------------------------- 1. the crossover axis, per thickness ------
    def crossover_leg(thickness_m: float, *, rate_constant_per_s: float
                      = RECOMBINATION_RATE_CONSTANT_PER_S,
                      permeability_scale: float = 1.0,
                      porosity: float = DENSE_POROSITY,
                      n_pores: int = NOMINAL_N_PORES,
                      role: str | None = None) -> dict[str, Any]:
        """One permeation solve, turned into the anode hydrogen flux and its measured band."""
        supplied = transport_request(thickness_m, rate_constant_per_s=rate_constant_per_s,
                                     permeability_scale=permeability_scale,
                                     porosity=porosity, n_pores=n_pores)
        case = transport_case_name(thickness_m, rate_constant_per_s=rate_constant_per_s,
                                   permeability_scale=permeability_scale,
                                   porosity=porosity, n_pores=n_pores)
        diffusivity = MEMBRANE_H2_DIFFUSIVITY_M2_PER_S * permeability_scale
        phi = thiele_modulus(thickness_m, rate_constant_per_s, diffusivity)
        row = arm(TRANSPORT_ENGINE, case, supplied,
                  f"one-dimensional permeation of dissolved hydrogen through a {thickness_m * 1e6:g} "
                  f"um dense PFSA membrane from a {CATHODE_H2_PRESSURE_PA / 1e5:g} bar cathode, "
                  f"with a first-order recombination sink of {rate_constant_per_s:g} 1/s at a "
                  f"Thiele modulus of {phi:.3f}"
                  + (f" and the permeability scaled by {permeability_scale:g}"
                     if permeability_scale != 1.0 else "")
                  + (f", with the porosity rescaled to {porosity:g} and the diffusivity divided "
                     f"by the same factor" if porosity != DENSE_POROSITY else "")
                  + (f", on a network started at {n_pores} pores" if n_pores != NOMINAL_N_PORES
                     else "")
                  + ": the arm that sets the hydrogen content of the anode gas and therefore "
                    "how deep a turndown the MEA may be certified for",
                  role=role)
        row.update({"thickness_m": thickness_m, "rate_constant_per_s": rate_constant_per_s,
                    "permeability_scale": permeability_scale, "porosity": porosity,
                    "n_pores": n_pores, "thiele_modulus": phi,
                    "cathode_face_concentration_mol_per_m3": cathode_face_concentration()})
        if row["eligible"]:
            concentration = cathode_face_concentration()
            flux = anode_flux_from_primary_observable(row["value"], thickness_m, phi,
                                                      concentration)
            relative = row["uncertainty_relative_half_width"] or 0.0
            row.update({
                "apparent_diffusivity_m2_per_s": row["value"],
                "anode_h2_flux_mol_per_m2_s": flux,
                "anode_h2_flux_high_mol_per_m2_s": flux * (1.0 + relative),
                "anode_h2_flux_low_mol_per_m2_s": flux * (1.0 - relative),
                "relative_half_width": relative,
                # The engine publishes the outlet flux directly. It is the same physics without
                # the cosh conversion, so the two are required to agree.
                "engine_outlet_flux_mol_per_m2_s": (
                    secondary(records_by_case[row["case_id"]], "outlet_flux")
                    / TRANSPORT_AREA_M2),
                "engine_thiele_modulus": secondary(records_by_case[row["case_id"]],
                                                   "thiele_modulus"),
            })
        return row

    crossover: dict[float, dict[str, Any]] = {}
    for thickness in MEMBRANE_THICKNESSES_M:
        crossover[thickness] = crossover_leg(thickness)

    # -------------------------------------- 2. the spreading axis, per PTL opening ----------
    spreading: dict[float, dict[str, Any]] = {}
    for opening in PTL_OPENINGS_M:
        row = arm(FIELD_ENGINE, field_case_name(opening), field_request(opening),
                  f"in-plane electron collection in the {CATALYST_LAYER_THICKNESS_M * 1e6:g} um "
                  f"anode catalyst layer across one square {opening * 1e6:g} um uncontacted "
                  f"titanium PTL surface opening at the declared "
                  f"{RATED_CURRENT_DENSITY_A_PER_M2 / 1e4:g} A/cm^2 rating, with the surrounding "
                  f"titanium contact as the Dirichlet boundary: the arm that limits how coarse "
                  f"the PTL surface may be. Solved at a declared length scale with the source "
                  f"divided by its square, which leaves the peak exactly invariant")
        row.update({"opening_m": opening, "aspect_ratio": 1.0})
        if row["eligible"]:
            exact = exact_spreading_loss_V(opening)
            row.update({
                "spreading_loss_V": row["value"],
                "exact_square_peak_V": exact,
                "fem_to_exact_square_ratio": row["value"] / exact,
                "engine_exact_series_extremum_V": secondary(
                    records_by_case[row["case_id"]], "exact_series_extremum"),
            })
        spreading[opening] = row

    def coarsest_opening(residual_allowance_V: float):
        """Coarsest declared PTL opening whose spreading loss fits what is left of the budget."""
        chosen = None
        refused = None
        for opening in PTL_OPENINGS_M:
            row = spreading[opening]
            if not row["eligible"]:
                continue
            if row["spreading_loss_V"] <= residual_allowance_V:
                chosen = opening
            elif refused is None:
                refused = opening
        return chosen, refused

    # ------------------------------------------- 3. the candidate grid ----------------------
    candidates: list[dict[str, Any]] = []
    for minimum_load in MINIMUM_LOADS_A_PER_M2:
        for thickness in MEMBRANE_THICKNESSES_M:
            leg = crossover[thickness]
            ohmic = membrane_ohmic_loss_V(thickness)
            candidate: dict[str, Any] = {
                "membrane_thickness_m": thickness,
                "minimum_load_A_per_m2": minimum_load,
                "crossover_case_id": leg["case_id"],
                "crossover_leg_eligible": leg["eligible"],
                "membrane_ohmic_loss_V": ohmic,
                "membrane_ohmic_loss_fits_the_allowance": ohmic <= ANODE_OHMIC_ALLOWANCE_V,
            }
            if not leg["eligible"]:
                candidate.update({
                    "anode_h2_volume_fraction": None,
                    "anode_h2_volume_fraction_high": None,
                    "crossover_rule_satisfied": False,
                    "crossover_verdict": "no_transport_number",
                    "coarsest_admissible_ptl_opening_m": None,
                    "refused_next_ptl_opening_m": None,
                    "spreading_loss_V": None,
                    "total_anode_ohmic_loss_V": None,
                    "withheld_total_anode_ohmic_loss_V": None,
                    "withheld_coarsest_ptl_opening_m": None,
                    "selectable": False,
                    "why_not_selectable": ("the transport engine published no usable number for "
                                           "this membrane, so no crossover fraction and nothing "
                                           "derived from it exists"),
                })
                candidates.append(candidate)
                continue

            nominal = anode_h2_volume_fraction(leg["anode_h2_flux_mol_per_m2_s"], minimum_load)
            high = anode_h2_volume_fraction(leg["anode_h2_flux_high_mol_per_m2_s"],
                                            minimum_load)
            low = anode_h2_volume_fraction(leg["anode_h2_flux_low_mol_per_m2_s"], minimum_load)
            ceiling = CROSSOVER_CEILING_VOL_FRACTION
            headroom_relative = (ceiling - high) / ceiling
            interval_relative = 2.0 * leg["relative_half_width"]
            clears = high <= ceiling
            resolved = headroom_relative >= interval_relative
            # The counterfactual pairing this candidate WOULD have been given. Named `withheld_`
            # because it is not this candidate's spec and must never be read as one.
            hypothetical_opening, hypothetical_refused = coarsest_opening(
                ANODE_OHMIC_ALLOWANCE_V - ohmic)
            hypothetical_total = (ohmic + spreading[hypothetical_opening]["spreading_loss_V"]
                                  if hypothetical_opening is not None else None)
            candidate.update({
                "anode_h2_volume_fraction": nominal,
                "anode_h2_volume_fraction_high": high,
                "anode_h2_volume_fraction_low": low,
                "crossover_ceiling_vol_fraction": ceiling,
                "headroom_relative": headroom_relative,
                "measured_interval_relative": interval_relative,
                "interval_upper_end_clears_the_ceiling": clears,
                "headroom_exceeds_the_measured_interval": resolved,
                "crossover_rule_satisfied": bool(clears and resolved),
                "crossover_verdict": ("admissible" if (clears and resolved)
                                      else "unresolved_against_its_own_measured_interval"
                                      if clears else "over_the_declared_ceiling"),
            })
            if not (clears and resolved):
                candidate.update({
                    "coarsest_admissible_ptl_opening_m": None,
                    "refused_next_ptl_opening_m": None,
                    "spreading_loss_V": None,
                    "total_anode_ohmic_loss_V": None,
                    "withheld_total_anode_ohmic_loss_V": hypothetical_total,
                    "withheld_coarsest_ptl_opening_m": hypothetical_opening,
                    "selectable": False,
                    "why_not_selectable": (
                        f"the anode hydrogen fraction at this minimum load is "
                        f"{high * 100:.4f} vol% at the upper end of its own measured interval "
                        f"against a declared ceiling of {ceiling * 100:g} vol%"
                        + (", which it clears by less than that interval, so the number does "
                           "not resolve the rule and the candidate is refused as unresolved "
                           "rather than admitted" if clears else
                           ", which it does not clear")
                        + ". No ohmic loss, no total and no PTL pairing are published for it; "
                          "the withheld pairing is retained only to show which way the withheld "
                          "arithmetic points"),
                })
                candidates.append(candidate)
                continue

            if not candidate["membrane_ohmic_loss_fits_the_allowance"]:
                candidate.update({
                    "coarsest_admissible_ptl_opening_m": None,
                    "refused_next_ptl_opening_m": None,
                    "spreading_loss_V": None,
                    "total_anode_ohmic_loss_V": None,
                    "withheld_total_anode_ohmic_loss_V": None,
                    "withheld_coarsest_ptl_opening_m": None,
                    "selectable": False,
                    "why_not_selectable": (
                        f"the membrane's own through-plane ohmic loss is "
                        f"{ohmic * 1e3:.0f} mV, which exceeds the whole declared "
                        f"{ANODE_OHMIC_ALLOWANCE_V * 1e3:g} mV anode allowance and leaves no "
                        f"room for any PTL opening at all. This candidate is refused on a "
                        f"COMPUTED loss, not on the safety rule, and unlike the crossover "
                        f"refusals the number it hides would not have flattered it"),
                })
                candidates.append(candidate)
                continue

            opening, refused_opening = coarsest_opening(ANODE_OHMIC_ALLOWANCE_V - ohmic)
            total = ohmic + spreading[opening]["spreading_loss_V"]
            candidate.update({
                "coarsest_admissible_ptl_opening_m": opening,
                "refused_next_ptl_opening_m": refused_opening,
                "spreading_case_id": spreading[opening]["case_id"],
                "spreading_loss_V": spreading[opening]["spreading_loss_V"],
                "spreading_half_width_V": spreading[opening]["uncertainty_half_width"],
                "total_anode_ohmic_loss_V": total,
                "residual_allowance_V": ANODE_OHMIC_ALLOWANCE_V - ohmic,
                "withheld_total_anode_ohmic_loss_V": None,
                "withheld_coarsest_ptl_opening_m": None,
                "selectable": True,
            })
            candidates.append(candidate)

    # ------------------------------------------------------ 4. THE SELECTION ----------------
    selectable = [c for c in candidates if c["selectable"]]
    if not selectable:
        raise SystemExit("no candidate satisfies the declared design rules")
    # Deepest turndown first: the LOWEST minimum load any membrane can be certified at.
    deepest_load = min(c["minimum_load_A_per_m2"] for c in selectable)
    plateau = [c for c in selectable if c["minimum_load_A_per_m2"] == deepest_load]
    # Then the lowest membrane ohmic loss, which is also the thinnest and leaves the most of the
    # allowance for the PTL. The objective's direction is unambiguous either way.
    ranked = sorted(plateau, key=lambda c: c["membrane_ohmic_loss_V"])
    selected = ranked[0]
    runner_up = ranked[1] if len(ranked) > 1 else None

    refused_loads = sorted({
        load for load in MINIMUM_LOADS_A_PER_M2
        if not any(c["selectable"] for c in candidates
                   if c["minimum_load_A_per_m2"] == load)})
    refused_at_load = [c for c in candidates
                       if c["minimum_load_A_per_m2"] == deepest_load
                       and not c["crossover_rule_satisfied"]]
    withheld_totals = {str(c["membrane_thickness_m"]): c["withheld_total_anode_ohmic_loss_V"]
                       for c in refused_at_load}
    withheld_openings = {str(c["membrane_thickness_m"]): c["withheld_coarsest_ptl_opening_m"]
                         for c in refused_at_load}

    # What the measured interval alone refused: candidates that CLEAR the ceiling but not by
    # more than their own interval. This is the study's sharpest claim about itself.
    unresolved = [c for c in candidates
                  if c.get("interval_upper_end_clears_the_ceiling")
                  and not c.get("headroom_exceeds_the_measured_interval")]
    deeper_loads = [load for load in MINIMUM_LOADS_A_PER_M2 if load < deepest_load]
    counterfactual_without_the_interval = None
    for load in sorted(deeper_loads):
        promoted = [c for c in unresolved
                    if c["minimum_load_A_per_m2"] == load
                    and c["membrane_ohmic_loss_fits_the_allowance"]
                    and c["withheld_coarsest_ptl_opening_m"] is not None]
        if promoted:
            best = min(promoted, key=lambda c: c["membrane_ohmic_loss_V"])
            counterfactual_without_the_interval = {
                "minimum_load_A_per_m2": load,
                "membrane_thickness_m": best["membrane_thickness_m"],
                "coarsest_ptl_opening_m": best["withheld_coarsest_ptl_opening_m"],
                "total_anode_ohmic_loss_V": best["withheld_total_anode_ohmic_loss_V"],
                "anode_h2_volume_fraction_high": best["anode_h2_volume_fraction_high"],
                "headroom_relative": best["headroom_relative"],
                "measured_interval_relative": best["measured_interval_relative"],
                "turndown_ratio_that_would_have_been_claimed":
                    RATED_CURRENT_DENSITY_A_PER_M2 / load,
            }
            break

    selected_thickness = selected["membrane_thickness_m"]
    selected_opening = selected["coarsest_admissible_ptl_opening_m"]
    selected_leg = crossover[selected_thickness]
    selected_field = spreading[selected_opening]

    # ---------------------------- 5. the no-recombination negative control ------------------
    #
    # Without a recombination catalyst the engine reduces to the D*porosity/tortuosity identity,
    # its interval collapses to round-off, and the rule this study applies to that interval
    # could not be applied honestly at all. It is also, separately, unsafe.
    plain_rows = []
    for thickness in MEMBRANE_THICKNESSES_M:
        row = crossover_leg(thickness, rate_constant_per_s=0.0, role="negative_control")
        entry = {"membrane_thickness_m": thickness, "case_id": row["case_id"],
                 "verdict": row["verdict"], "eligible": row["eligible"],
                 "ladder_is_informative": row.get("ladder_is_informative"),
                 "relative_half_width": row.get("uncertainty_relative_half_width"),
                 "observable_name": row.get("observable_name"),
                 "membrane_ohmic_loss_fits_the_allowance":
                     membrane_ohmic_loss_V(thickness) <= ANODE_OHMIC_ALLOWANCE_V}
        if row["eligible"]:
            entry["anode_h2_flux_mol_per_m2_s"] = row["anode_h2_flux_mol_per_m2_s"]
            entry["anode_h2_volume_fraction_at_the_certified_minimum_load"] = (
                anode_h2_volume_fraction(row["anode_h2_flux_mol_per_m2_s"], deepest_load))
            entry["clears_the_ceiling"] = (
                entry["anode_h2_volume_fraction_at_the_certified_minimum_load"]
                <= CROSSOVER_CEILING_VOL_FRACTION)
            entry["clears_the_ceiling_and_fits_the_allowance"] = bool(
                entry["clears_the_ceiling"]
                and entry["membrane_ohmic_loss_fits_the_allowance"])
        plain_rows.append(entry)

    # --------------------------- 6. the recombination-activity ladder -----------------------
    recombination_rows = []
    for activity in RECOMBINATION_ACTIVITIES_PER_S:
        row = crossover_leg(selected_thickness, rate_constant_per_s=activity,
                            role=None if activity == RECOMBINATION_RATE_CONSTANT_PER_S
                            else "independent_validation")
        entry = {"rate_constant_per_s": activity, "case_id": row["case_id"],
                 "verdict": row["verdict"], "eligible": row["eligible"],
                 "thiele_modulus": row["thiele_modulus"],
                 "ladder_is_informative": row.get("ladder_is_informative"),
                 "relative_half_width": row.get("uncertainty_relative_half_width")}
        if row["eligible"]:
            entry["anode_h2_volume_fraction"] = anode_h2_volume_fraction(
                row["anode_h2_flux_mol_per_m2_s"], deepest_load)
            entry["anode_h2_volume_fraction_high"] = anode_h2_volume_fraction(
                row["anode_h2_flux_high_mol_per_m2_s"], deepest_load)
            entry["sustains_the_certified_minimum_load"] = (
                entry["anode_h2_volume_fraction_high"] <= CROSSOVER_CEILING_VOL_FRACTION)
        recombination_rows.append(entry)

    # ---------------------------- 7. the permeability sensitivity ladder --------------------
    #
    # The declared permeability divides every crossover flux, so the selection is re-derived on
    # each rung rather than the number merely being reported.
    permeability_rows = []
    for scale in PERMEABILITY_SCALES:
        thinnest_admissible = None
        rung_rows = []
        for thickness in MEMBRANE_THICKNESSES_M:
            row = crossover_leg(thickness, permeability_scale=scale,
                                role=None if scale == 1.0 else "independent_validation")
            entry = {"membrane_thickness_m": thickness, "case_id": row["case_id"],
                     "verdict": row["verdict"], "eligible": row["eligible"]}
            if row["eligible"]:
                high = anode_h2_volume_fraction(row["anode_h2_flux_high_mol_per_m2_s"],
                                                deepest_load)
                headroom = (CROSSOVER_CEILING_VOL_FRACTION - high) \
                    / CROSSOVER_CEILING_VOL_FRACTION
                admissible = (high <= CROSSOVER_CEILING_VOL_FRACTION
                              and headroom >= 2.0 * row["relative_half_width"])
                entry.update({
                    "anode_h2_volume_fraction_high": high,
                    "admissible_at_the_certified_minimum_load": admissible,
                    "membrane_ohmic_loss_fits_the_allowance":
                        membrane_ohmic_loss_V(thickness) <= ANODE_OHMIC_ALLOWANCE_V,
                })
                if (admissible and entry["membrane_ohmic_loss_fits_the_allowance"]
                        and thinnest_admissible is None):
                    thinnest_admissible = thickness
            rung_rows.append(entry)
        permeability_rows.append({
            "permeability_scale": scale,
            "permeability_mol_per_m_s_Pa": MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA * scale,
            "rows": rung_rows,
            "thinnest_admissible_membrane_m": thinnest_admissible,
            "reproduces_the_selected_membrane": thinnest_admissible == selected_thickness,
        })

    # -------------------------- 8. the transport closed-form control ------------------------
    exact_apparent = exact_apparent_diffusivity(selected_thickness,
                                                RECOMBINATION_RATE_CONSTANT_PER_S,
                                                MEMBRANE_H2_DIFFUSIVITY_M2_PER_S)
    exact_out = exact_anode_flux(selected_thickness, RECOMBINATION_RATE_CONSTANT_PER_S,
                                 MEMBRANE_H2_DIFFUSIVITY_M2_PER_S,
                                 cathode_face_concentration())

    # -------------------------- 9. the porosity rescaling inertness control -----------------
    rescaled = crossover_leg(selected_thickness, porosity=RESCALE_POROSITY,
                             role="independent_validation")

    # -------------------------- 10. the transport mesh cross-check --------------------------
    transport_cross = crossover_leg(selected_thickness, n_pores=CROSS_CHECK_N_PORES,
                                    role="independent_validation")

    # -------------------------- 11. the field scale-invariance control ----------------------
    field_scaled = arm(
        FIELD_ENGINE,
        field_case_name(selected_opening, length_scale=CONTROL_LENGTH_SCALE),
        field_request(selected_opening, length_scale=CONTROL_LENGTH_SCALE),
        f"the selected opening's spreading problem restated at a length scale of "
        f"{CONTROL_LENGTH_SCALE:g} instead of {LENGTH_SCALE:g}, with the source divided by the "
        f"square of the new scale. Poisson depends only on q*L^2/sigma, so the peak must be "
        f"unchanged, and that is what makes the rescaling this study uses to stay inside the "
        f"engine's parameter ranges a measured identity rather than an asserted one",
        role="independent_validation")

    # -------------------------- 12. the field mesh cross-check ------------------------------
    field_cross = arm(
        FIELD_ENGINE,
        field_case_name(selected_opening, refinement_level=CROSS_CHECK_REFINEMENT_LEVEL),
        field_request(selected_opening, refinement_level=CROSS_CHECK_REFINEMENT_LEVEL),
        "the selected opening's spreading arm re-solved on a refinement ladder started one "
        "level higher, so the published in-plane interval is confronted with a mesh it was not "
        "measured on",
        role="independent_validation")

    # -------------------------- 13. the PTL opening shape sweep -----------------------------
    #
    # Reported, not selected. An elongated slot -- an expanded-mesh or slotted PTL -- is worse
    # than an equiaxed pore of the same width, because the two far edges stop collecting.
    shape_rows = []
    for aspect in PTL_OPENING_ASPECT_RATIOS:
        if aspect == 1.0:
            row = dict(selected_field)
        else:
            row = arm(FIELD_ENGINE,
                      field_case_name(selected_opening, aspect_ratio=aspect),
                      field_request(selected_opening, aspect_ratio=aspect),
                      f"the same {selected_opening * 1e6:g} um collected width at an aspect "
                      f"ratio of {aspect:g}: an equiaxed sintered pore at one, a long slot in "
                      f"an expanded-mesh PTL at ten. Electronic only -- the gas drainage of a "
                      f"slot is two-phase and is not modelled, so no PTL surface topology is "
                      f"selected on the strength of it",
                      role="independent_validation")
            if row["eligible"]:
                row["spreading_loss_V"] = row["value"]
        shape_rows.append({
            "aspect_ratio": aspect, "case_id": row["case_id"], "eligible": row["eligible"],
            "spreading_loss_V": row.get("spreading_loss_V"),
            "exact_closed_form_V": exact_spreading_loss_V(selected_opening, aspect),
            "multiple_of_the_equiaxed_pore": None,
        })
    equiaxed = next(r["spreading_loss_V"] for r in shape_rows if r["aspect_ratio"] == 1.0)
    for row in shape_rows:
        if row["spreading_loss_V"] is not None:
            row["multiple_of_the_equiaxed_pore"] = row["spreading_loss_V"] / equiaxed

    # -------------------------- 14. the mechanical arm, refused -----------------------------
    mechanical_rows = []
    for name, supplied, relevance in MECHANICAL_PROBES:
        row = arm(MECHANICAL_ENGINE, f"mechanical_{name}", supplied, relevance,
                  role="negative_control")
        mechanical_rows.append({
            "probe": name, "case_id": row["case_id"], "verdict": row["verdict"],
            "eligible": row["eligible"],
            "failed_envelope_gates": [g for g in row["failed_gates"]
                                      if g in row["disqualifying_envelope_gates"]],
            "failed_gates": row["failed_gates"],
            "supplied": dict(supplied),
        })

    # -------------------------- 15. the titanium PTL is not the resistor --------------------
    #
    # A reader will ask why the PTL's own resistance is not in the budget. Because it is
    # negligible, and that is arithmetic rather than an assumption: a Gibson-Ashby porosity-0.35
    # sintered titanium PTL has an effective conductivity of about 1.25e6 S/m, so a 250 um layer
    # contributes 2e-10 ohm m^2 through plane. The number is published so it can be checked.
    titanium_effective_conductivity = 2.38e6 * (1.0 - 0.35) ** 1.5
    titanium_through_plane_V = (RATED_CURRENT_DENSITY_A_PER_M2 * 250.0e-6
                               / titanium_effective_conductivity)

    # ------------------------------------------------------------ the decision --------------
    total_interval = {
        "low": (selected["membrane_ohmic_loss_V"] + selected["spreading_loss_V"]
                - selected["spreading_half_width_V"]),
        "high": (selected["membrane_ohmic_loss_V"] + selected["spreading_loss_V"]
                 + selected["spreading_half_width_V"]),
        "basis": ("measured, not asserted: the field engine's own mesh-refinement half width on "
                  "the spreading term. The membrane term is a declared measured conductivity "
                  "and carries NO band, which is stated in the risks rather than hidden; it is "
                  "published beside the conductivity so it can be rescaled"),
    }
    crossover_interval = {
        "low": anode_h2_volume_fraction(selected_leg["anode_h2_flux_low_mol_per_m2_s"],
                                        deepest_load),
        "high": selected["anode_h2_volume_fraction_high"],
        "basis": ("measured, not asserted: the transport engine's own three-rung pore-network "
                  "refinement ladder on the primary observable, which is informative here "
                  "BECAUSE the recombination sink makes this a reaction-diffusion problem "
                  "rather than the D*porosity/tortuosity identity. This interval is what the "
                  "safety rule is applied to and it is what refuses the deeper turndown"),
    }

    decision = {
        "schema": f"physroute.{STUDY_ID}.decision.v1",
        "study_id": STUDY_ID,
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "device": ("membrane and anode porous-transport-layer pairing for a "
                       "differential-pressure PEM water-electrolyser membrane-electrode "
                       "assembly with a distributed platinum recombination catalyst"),
            "membrane_thickness_m": selected_thickness,
            "certified_minimum_load_A_per_m2": deepest_load,
            "certified_minimum_load_A_per_cm2": deepest_load / 1.0e4,
            "certified_turndown_ratio": RATED_CURRENT_DENSITY_A_PER_M2 / deepest_load,
            "coarsest_admissible_ptl_surface_opening_m": selected_opening,
            "refused_next_ptl_surface_opening_m": selected["refused_next_ptl_opening_m"],
            "declared_rated_current_density_A_per_m2": RATED_CURRENT_DENSITY_A_PER_M2,
            "declared_cathode_h2_pressure_Pa": CATHODE_H2_PRESSURE_PA,
            "declared_recombination_rate_constant_per_s": RECOMBINATION_RATE_CONSTANT_PER_S,
            "thiele_modulus_at_the_selected_thickness": selected_leg["thiele_modulus"],
            "anode_h2_volume_fraction_at_the_certified_minimum_load":
                selected["anode_h2_volume_fraction"],
            "anode_h2_crossover_flux_mol_per_m2_s":
                selected_leg["anode_h2_flux_mol_per_m2_s"],
            # The same flux in the units an electrochemist measures it in. 2F per H2.
            "equivalent_crossover_current_density_A_per_m2": (
                ELECTRONS_PER_H2 * FARADAY * selected_leg["anode_h2_flux_mol_per_m2_s"]),
            "anode_h2_volume_fraction_interval": crossover_interval,
            "crossover_ceiling_vol_fraction": CROSSOVER_CEILING_VOL_FRACTION,
            "safety_limit_vol_fraction": SAFETY_LIMIT_VOL_FRACTION,
            "lfl_h2_in_o2_vol_fraction": LFL_H2_IN_O2_VOL_FRACTION,
            "required_safety_margin": REQUIRED_SAFETY_MARGIN,
            "crossover_headroom_relative": selected["headroom_relative"],
            "measured_interval_relative": selected["measured_interval_relative"],
            "membrane_ohmic_loss_V": selected["membrane_ohmic_loss_V"],
            "catalyst_layer_spreading_loss_V": selected["spreading_loss_V"],
            "catalyst_layer_spreading_half_width_V": selected["spreading_half_width_V"],
            "total_anode_ohmic_loss_V": selected["total_anode_ohmic_loss_V"],
            "total_anode_ohmic_loss_interval_V": total_interval,
            "anode_ohmic_allowance_V": ANODE_OHMIC_ALLOWANCE_V,
            "assumed_membrane_proton_conductivity_S_per_m":
                MEMBRANE_PROTON_CONDUCTIVITY_S_PER_M,
            "assumed_catalyst_layer_conductivity_S_per_m":
                CATALYST_LAYER_CONDUCTIVITY_S_PER_M,
            "assumed_catalyst_layer_thickness_m": CATALYST_LAYER_THICKNESS_M,
            "declared_h2_permeability_mol_per_m_s_Pa":
                MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA,
            "cathode_face_h2_concentration_mol_per_m3": cathode_face_concentration(),
            "why_not_thinner": (
                f"the next thinner candidate tried, "
                f"{max(c['membrane_thickness_m'] for c in refused_at_load) * 1e6:g} um, is not "
                f"rejected on a computed loss. At the certified "
                f"{deepest_load / 1e4:g} A/cm^2 minimum load its hydrogen crossover puts the "
                f"anode gas past the declared "
                f"{CROSSOVER_CEILING_VOL_FRACTION * 100:g} vol% ceiling, so NO ohmic loss, no "
                f"total and no PTL pairing are published for it. The withheld numbers would "
                f"have flattered it TWICE, and by how much is measured rather than argued: a "
                f"thinner membrane costs less ohmically AND leaves more of the anode allowance "
                f"for a coarser PTL, so the withheld totals come out at "
                f"{', '.join(f'{v * 1e3:.1f}' for v in sorted(v for v in withheld_totals.values() if v is not None))} "
                f"mV against the selected design's "
                f"{selected['total_anode_ohmic_loss_V'] * 1e3:.1f} mV, and the withheld PTL "
                f"openings at "
                f"{', '.join(f'{v * 1e6:g}' for v in sorted(v for v in withheld_openings.values() if v is not None))} "
                f"um against the selected {selected_opening * 1e6:g} um -- every one lower and "
                f"every one coarser, on membranes that would make a flammable anode gas at "
                f"turndown"),
            "why_not_thicker": (
                f"thicker is available and answerable, and it is worse. The membrane's "
                f"through-plane ohmic loss is proportional to its thickness, so at "
                f"{', '.join(f'{c['membrane_thickness_m'] * 1e6:g}' for c in ranked[1:])} um it "
                f"costs "
                f"{', '.join(f'{c['membrane_ohmic_loss_V'] * 1e3:.0f}' for c in ranked[1:])} mV "
                f"against the selected design's "
                f"{selected['membrane_ohmic_loss_V'] * 1e3:.0f} mV, and every millivolt of it "
                f"is taken out of the same allowance the PTL opening has to fit in. This bound "
                f"is a computed loss, not a refusal, which is why the selected point sits at "
                f"the corner between one of each"),
            "why_no_deeper_turndown": (
                f"every candidate at the next minimum load down is refused: at "
                f"{min(refused_loads) / 1e4:g} A/cm^2 there is not enough evolved oxygen to "
                f"dilute the crossover, and no membrane in the declared set both clears the "
                f"safety ceiling by more than its own measured interval and fits the "
                f"{ANODE_OHMIC_ALLOWANCE_V * 1e3:g} mV allowance. So the turndown depth is "
                f"bounded by hydrogen crossover at low load and not by anything at the rated "
                f"point"),
        },
        "selection_objective": {
            "quantity": ("the certified minimum load in A/m^2 -- the deepest turndown the "
                         "anode gas stays outside the declared flammability ceiling at -- "
                         "tie-broken on the membrane's own through-plane ohmic loss in V at the "
                         "declared rated current density"),
            "direction": ("maximise the turndown depth; among the membranes that reach it, "
                          "minimise the membrane ohmic loss. The coarsest admissible PTL "
                          "surface opening is then REPORTED from what is left of the anode "
                          "allowance, not optimised: coarser is cheaper to sinter and drains "
                          "gas better, but the drainage benefit is two-phase and is not "
                          "computed here, so no preference for it enters the objective"),
            "hard_constraints": [
                f"the anode hydrogen volume fraction at the certified minimum load must sit "
                f"below {CROSSOVER_CEILING_VOL_FRACTION * 100:g} vol% -- half the 4 vol% "
                f"hydrogen-in-oxygen lower flammability limit, divided by a declared "
                f"{REQUIRED_SAFETY_MARGIN:g} margin -- at the UPPER end of its own measured "
                f"interval, AND must clear it by more than that interval's own width. A "
                f"candidate that clears the ceiling by less than the uncertainty on the number "
                f"is refused as unresolved, not admitted",
                f"the membrane's own through-plane ohmic loss must leave room in the declared "
                f"{ANODE_OHMIC_ALLOWANCE_V * 1e3:g} mV anode allowance for at least the finest "
                f"declared PTL opening. Below that no PTL pairing is published and the "
                f"candidate is dropped, not extrapolated",
                f"no engine may be outside its declared recommended parameter range, with the "
                f"single declared exception of {ACCEPTED_ENVELOPE_WARNINGS[0]}, which is the "
                f"engine's own documented dense-slab configuration and is measured to be inert "
                f"by a porosity-rescaling control",
            ],
            "which_constraint_actually_binds": (
                "both, on different axes, and saying which is more useful than implying they "
                "all did. The turndown DEPTH is bounded by the crossover rule; the membrane "
                "THICKNESS at that depth is bounded from below by the same rule and from above "
                "by the ohmic allowance, which is what eliminates the 250 um candidate. The "
                "spreading term never binds the membrane choice at all -- it only sets the PTL "
                "opening that the residual allowance can pay for"),
            "explicitly_not_the_objective": (
                "the cell voltage, the polarisation curve, the efficiency or the hydrogen "
                "production rate. There is no oxygen-evolution kinetics here, no iridium "
                "loading, no two-phase flow and no thermal model, so no cell voltage is "
                "computed and none is claimed. What is claimed is one safety-limited turndown "
                "floor, two anode-side ohmic terms, and which members of a membrane family a "
                "differential-pressure electrolyser is entitled to certify at all"),
        },
        "the_binding_constraint_is_a_refusal": {
            "refused_thicknesses_at_the_certified_load_m": sorted(
                c["membrane_thickness_m"] for c in refused_at_load),
            "refused_minimum_loads_A_per_m2": refused_loads,
            "withheld_total_anode_ohmic_losses_V": withheld_totals,
            "withheld_coarsest_ptl_openings_m": withheld_openings,
            "every_withheld_total_is_below_the_selected_one": all(
                v is not None and v < selected["total_anode_ohmic_loss_V"]
                for v in withheld_totals.values()),
            "every_withheld_ptl_opening_is_coarser_than_the_selected_one": all(
                v is not None and v > selected_opening
                for v in withheld_openings.values()),
            "detail": ("four of the seven membranes and the deepest turndown are eliminated "
                       "without a number. A study that reported only the runs that produced an "
                       "answer would have shown an anode loss falling monotonically towards the "
                       "thin end with its minimum in the wrong place, because every withheld "
                       "total is BELOW the selected design's and every withheld PTL opening is "
                       "COARSER than the selected one. The refused membranes are not the "
                       "expensive ones, they are the ones that make a flammable anode gas when "
                       "the machine is throttled"),
        },
        "the_measured_interval_is_what_refused_the_deeper_turndown": {
            "unresolved_case_count": len(unresolved),
            "unresolved_candidates": [
                {"membrane_thickness_m": c["membrane_thickness_m"],
                 "minimum_load_A_per_m2": c["minimum_load_A_per_m2"],
                 "anode_h2_volume_fraction_high": c["anode_h2_volume_fraction_high"],
                 "ceiling_vol_fraction": CROSSOVER_CEILING_VOL_FRACTION,
                 "headroom_relative": c["headroom_relative"],
                 "measured_interval_relative": c["measured_interval_relative"],
                 "crossover_case_id": c["crossover_case_id"]}
                for c in unresolved],
            "counterfactual_if_the_interval_were_ignored":
                counterfactual_without_the_interval,
            "certified_turndown_ratio": RATED_CURRENT_DENSITY_A_PER_M2 / deepest_load,
            "detail": ("this is the sharpest thing this study does and it is arithmetic, not a "
                       "posture. One candidate clears the declared safety ceiling and is still "
                       "refused, because it clears it by a fraction of its own measured "
                       "discretisation interval. Admitting it would have doubled the claimed "
                       "turndown ratio on a margin the numbers do not support. The interval "
                       "used is the transport engine's own refinement ladder, and it exists "
                       "only because the recombination sink makes this a real reaction-diffusion "
                       "problem instead of an identity"),
        },
        "the_recombination_catalyst_is_load_bearing": {
            "declared_rate_constant_per_s": RECOMBINATION_RATE_CONSTANT_PER_S,
            "ladder": recombination_rows,
            "plain_membrane_rows": plain_rows,
            "no_plain_membrane_both_clears_the_ceiling_and_fits_the_allowance": not any(
                r.get("clears_the_ceiling_and_fits_the_allowance") for r in plain_rows),
            "plain_membranes_that_clear_the_ceiling_m": sorted(
                r["membrane_thickness_m"] for r in plain_rows if r.get("clears_the_ceiling")),
            "plain_membrane_ladder_is_informative": any(
                r.get("ladder_is_informative") for r in plain_rows),
            # An activity high enough to matter also stops being resolvable on this network:
            # the top rung fails the engine's own mesh-convergence gate and comes back
            # inconclusive with no number, which bounds this axis from above as well.
            "activities_the_engine_refuses_per_s": sorted(
                r["rate_constant_per_s"] for r in recombination_rows if not r["eligible"]
                and r["verdict"] != "supported"),
            "refusal_verdicts": {str(r["rate_constant_per_s"]): r["verdict"]
                                 for r in recombination_rows if not r["eligible"]},
            "detail": ("with the recombination catalyst removed the engine reduces to the "
                       "D*porosity/tortuosity identity, its interval collapses to round-off and "
                       "its own `the_refinement_ladder_measured_something` gate drops to a "
                       "warning, so the interval-resolution rule this study's answer depends on "
                       "could not be applied to it at all. Separately, the only plain membrane "
                       "in the declared set that clears the ceiling at the certified minimum "
                       "load is the 250 um one, and that one does not fit the anode allowance, "
                       "so no plain membrane does both. The selected design is therefore a "
                       "RECOMBINATION-CATALYST design and its declared activity is an input, "
                       "not a derived platinum loading. The axis is bounded from above too: at "
                       "0.8 1/s the Thiele modulus reaches four and the engine's own "
                       "mesh-convergence gate fails, so it returns inconclusive with no number "
                       "rather than a flux this network cannot resolve"),
        },
        "measured_bands": {
            "crossover_relative_half_width":
                selected_leg["relative_half_width"],
            "spreading_relative_half_width": (
                selected_field["uncertainty_half_width"] / selected_field["spreading_loss_V"]),
            "anode_h2_volume_fraction_interval": crossover_interval,
            "total_anode_ohmic_loss_interval_V": total_interval,
        },
        "selection_margin": {
            "plateau_thicknesses_m": sorted(c["membrane_thickness_m"] for c in plateau),
            "runner_up_thickness_m": (runner_up["membrane_thickness_m"] if runner_up else None),
            "runner_up_membrane_ohmic_loss_V": (runner_up["membrane_ohmic_loss_V"]
                                                if runner_up else None),
            "runner_up_coarsest_ptl_opening_m": (
                runner_up["coarsest_admissible_ptl_opening_m"] if runner_up else None),
            "gap_to_runner_up_V": (runner_up["membrane_ohmic_loss_V"]
                                   - selected["membrane_ohmic_loss_V"] if runner_up else None),
            "gap_to_runner_up_relative": (
                (runner_up["membrane_ohmic_loss_V"] - selected["membrane_ohmic_loss_V"])
                / selected["membrane_ohmic_loss_V"] if runner_up else None),
            "ptl_opening_is_resolved_by_more_than_its_measured_interval": (
                selected["refused_next_ptl_opening_m"] is not None
                and (spreading[selected["refused_next_ptl_opening_m"]]["spreading_loss_V"]
                     - selected["residual_allowance_V"])
                > 2.0 * spreading[selected["refused_next_ptl_opening_m"]][
                    "uncertainty_half_width"]),
            "next_ptl_opening_excess_V": (
                spreading[selected["refused_next_ptl_opening_m"]]["spreading_loss_V"]
                - selected["residual_allowance_V"]
                if selected["refused_next_ptl_opening_m"] is not None else None),
            "detail": ("the membrane choice on the plateau is one grid step and 40 mV of a "
                       "declared-conductivity ohmic term, which is an exact difference rather "
                       "than a measured one, so what this study claims there is the ORDERING "
                       "and the two-sided bound -- a refusal below, a computed penalty above -- "
                       "and not the thickness to better than the spacing of the candidate set. "
                       "The PTL opening IS resolved against a measured interval: the next "
                       "coarser rung overruns the residual allowance by far more than the field "
                       "engine's own half width"),
        },
        "transport_closed_form_control": {
            "case_id": selected_leg["case_id"],
            "thiele_modulus": selected_leg["thiele_modulus"],
            "engine_thiele_modulus": selected_leg["engine_thiele_modulus"],
            "engine_apparent_diffusivity_m2_per_s": selected_leg[
                "apparent_diffusivity_m2_per_s"],
            "exact_apparent_diffusivity_m2_per_s": exact_apparent,
            "apparent_diffusivity_relative_gap": abs(
                selected_leg["apparent_diffusivity_m2_per_s"] - exact_apparent) / exact_apparent,
            "apparent_diffusivity_gap_is_inside_the_published_interval": (
                abs(selected_leg["apparent_diffusivity_m2_per_s"] - exact_apparent)
                <= 2.0 * selected_leg["relative_half_width"] * exact_apparent),
            "anode_flux_from_the_primary_observable_mol_per_m2_s":
                selected_leg["anode_h2_flux_mol_per_m2_s"],
            "engine_outlet_flux_mol_per_m2_s": selected_leg["engine_outlet_flux_mol_per_m2_s"],
            "exact_anode_flux_mol_per_m2_s": exact_out,
            "two_routes_relative_gap": abs(selected_leg["anode_h2_flux_mol_per_m2_s"]
                                           - selected_leg["engine_outlet_flux_mol_per_m2_s"]) \
                / selected_leg["engine_outlet_flux_mol_per_m2_s"],
            "two_routes_agree_inside_the_published_interval": (
                abs(selected_leg["anode_h2_flux_mol_per_m2_s"]
                    - selected_leg["engine_outlet_flux_mol_per_m2_s"])
                <= 2.0 * selected_leg["relative_half_width"]
                * selected_leg["engine_outlet_flux_mol_per_m2_s"]),
            "detail": ("the reaction-diffusion slab has a closed form, D*phi*coth(phi) for the "
                       "cathode face and D*c0*phi/(L*sinh(phi)) for the anode face, and both "
                       "are recomputed independently. The anode flux is ALSO reached a second "
                       "way, by dividing the engine's own cathode-face observable by cosh(phi) "
                       "and separately by reading the engine's outlet-flux secondary, and the "
                       "two routes agree inside the published interval rather than by "
                       "construction"),
        },
        "porosity_rescaling_inertness_control": {
            "case_id": rescaled["case_id"],
            "rescaled_porosity": RESCALE_POROSITY,
            "rescaled_apparent_diffusivity_m2_per_s": rescaled.get("value"),
            "nominal_apparent_diffusivity_m2_per_s": selected_leg["value"],
            "relative_difference": abs(rescaled["value"] - selected_leg["value"])
            / selected_leg["value"],
            "rescaled_run_has_no_envelope_warnings": not [
                g for g in records_by_case[rescaled["case_id"]]["gates"]
                if g["kind"] == "envelope" and g["status"] in ("warning", "failed")],
            "detail": ("dividing the porosity and multiplying the diffusivity by the same "
                       "factor cannot change D*porosity/tortuosity and therefore cannot change "
                       "any flux. It does not. The rescaled run also sits entirely inside the "
                       "engine's recommended ranges, which is what turns the porosity warning "
                       "carried by every other transport arm into a measured non-issue rather "
                       "than an asserted one"),
        },
        "transport_mesh_cross_check": {
            "nominal_n_pores": NOMINAL_N_PORES,
            "cross_check_n_pores": CROSS_CHECK_N_PORES,
            "nominal_apparent_diffusivity_m2_per_s": selected_leg["value"],
            "cross_check_apparent_diffusivity_m2_per_s": transport_cross.get("value"),
            "relative_difference": abs(transport_cross["value"] - selected_leg["value"])
            / selected_leg["value"],
            "nominal_published_relative_half_width": selected_leg["relative_half_width"],
            "difference_is_inside_the_published_interval": (
                abs(transport_cross["value"] - selected_leg["value"])
                <= 2.0 * selected_leg["relative_half_width"] * selected_leg["value"]),
            "cross_check_anode_h2_volume_fraction": anode_h2_volume_fraction(
                transport_cross["anode_h2_flux_mol_per_m2_s"], deepest_load),
            "cross_check_still_clears_the_ceiling": (
                anode_h2_volume_fraction(
                    transport_cross["anode_h2_flux_high_mol_per_m2_s"], deepest_load)
                <= CROSSOVER_CEILING_VOL_FRACTION),
            "detail": ("the crossover interval is a pore-network refinement ladder, so the "
                       "honest test of it is another ladder that does not share its coarsest "
                       "rung. A network started at twice the pore count lands inside the "
                       "interval the first one published, and the safety verdict it gives is "
                       "the same one"),
        },
        "field_exact_solution_control": {
            "case_id": selected_field["case_id"],
            "square_series_coefficient": SQUARE_POISSON_COEFFICIENT,
            "fem_peak_V": selected_field["spreading_loss_V"],
            "exact_square_peak_V": selected_field["exact_square_peak_V"],
            "fem_to_exact_square_ratio": selected_field["fem_to_exact_square_ratio"],
            "relative_gap": abs(selected_field["fem_to_exact_square_ratio"] - 1.0),
            "engine_exact_series_extremum_V":
                selected_field["engine_exact_series_extremum_V"],
            "strip_case_id": next(r["case_id"] for r in shape_rows
                                  if r["aspect_ratio"] == 10.0),
            "strip_fem_peak_V": next(r["spreading_loss_V"] for r in shape_rows
                                     if r["aspect_ratio"] == 10.0),
            "strip_exact_peak_V": exact_spreading_loss_V(selected_opening, 10.0),
            "strip_relative_gap": abs(
                next(r["spreading_loss_V"] for r in shape_rows if r["aspect_ratio"] == 10.0)
                / exact_spreading_loss_V(selected_opening, 10.0) - 1.0),
            "detail": ("the square opening is confronted with the double Fourier series summed "
                       "in this study's own code, and the long-slot limit is confronted with "
                       "the exact one-dimensional q*L^2/(8*sigma), which the finite-element "
                       "answer reproduces to parts in a hundred million. This tests the "
                       "assembly, the source integration and the solve against exact solutions "
                       "of the same equations, which no comparison against a correlation could "
                       "do"),
        },
        "field_scale_invariance_control": {
            "case_id": field_scaled["case_id"],
            "nominal_length_scale": LENGTH_SCALE,
            "control_length_scale": CONTROL_LENGTH_SCALE,
            "nominal_peak_V": selected_field["spreading_loss_V"],
            "control_peak_V": field_scaled.get("value"),
            "relative_difference": abs(field_scaled["value"]
                                       - selected_field["spreading_loss_V"])
            / selected_field["spreading_loss_V"],
            "both_runs_have_no_envelope_warnings": not [
                g for case in (selected_field["case_id"], field_scaled["case_id"])
                for g in records_by_case[case]["gates"]
                if g["kind"] == "envelope" and g["status"] in ("warning", "failed")],
            "physical_source_density_W_per_m3": catalyst_layer_source_density(),
            "physical_source_is_outside_the_engines_hard_domain": (
                catalyst_layer_source_density() > 1.0e9),
            "detail": ("the physical source density of an anode catalyst layer, 1.2e10 W/m^3, "
                       "is outside this engine's HARD domain, so the problem must be restated "
                       "at another length scale to be solvable at all. Poisson depends only on "
                       "q*L^2/sigma, so that restatement is exact, and a second scale measures "
                       "that it is. Because the rescaling also puts every parameter inside the "
                       "recommended ranges, the field arms of this study carry no envelope "
                       "warning at all"),
        },
        "field_mesh_cross_check": {
            "nominal_refinement_level": NOMINAL_REFINEMENT_LEVEL,
            "cross_check_refinement_level": CROSS_CHECK_REFINEMENT_LEVEL,
            "nominal_peak_V": selected_field["spreading_loss_V"],
            "cross_check_peak_V": field_cross.get("value"),
            "relative_difference": abs(field_cross["value"]
                                       - selected_field["spreading_loss_V"])
            / selected_field["spreading_loss_V"],
            "nominal_published_half_width_V": selected_field["uncertainty_half_width"],
            "difference_is_inside_the_published_interval": (
                abs(field_cross["value"] - selected_field["spreading_loss_V"])
                <= 2.0 * selected_field["uncertainty_half_width"]),
            "detail": ("a mesh ladder started one level higher lands inside the interval the "
                       "first one published, which is what makes that interval an error "
                       "estimate rather than a decoration"),
        },
        "ptl_opening_axis": {
            "rows": [{"opening_m": opening,
                      "case_id": spreading[opening]["case_id"],
                      "eligible": spreading[opening]["eligible"],
                      "spreading_loss_V": spreading[opening].get("spreading_loss_V"),
                      "half_width_V": spreading[opening].get("uncertainty_half_width"),
                      "exact_square_peak_V": exact_spreading_loss_V(opening),
                      "fits_the_selected_residual_allowance": (
                          spreading[opening].get("spreading_loss_V") is not None
                          and spreading[opening]["spreading_loss_V"]
                          <= selected["residual_allowance_V"])}
                     for opening in PTL_OPENINGS_M],
            "selected_residual_allowance_V": selected["residual_allowance_V"],
            "coarsest_admissible_m": selected_opening,
            "detail": ("the PTL surface opening is not selected against a physical optimum, "
                       "because nothing in either engine penalises a FINE opening: the "
                       "spreading loss falls monotonically as the opening shrinks, and what "
                       "really limits a fine-pored titanium PTL is capillary gas entry pressure "
                       "and manufacturability, neither of which is here. So what is published "
                       "is a CEILING -- the coarsest opening the residual allowance can pay for "
                       "-- and not an optimum"),
        },
        "ptl_opening_shape_sweep": {
            "collected_width_m": selected_opening,
            "rows": shape_rows,
            "detail": ("at a FIXED collected width, elongating the opening makes the spreading "
                       "penalty WORSE, because the two far edges stop collecting: a long slot "
                       "in an expanded-mesh PTL carries about 1.7 times the loss an equiaxed "
                       "sintered pore of the same width carries. This is electronic only. A "
                       "slot also drains gas differently, in a way neither engine here models, "
                       "so no PTL surface topology is selected on the strength of it"),
        },
        "permeability_sensitivity_axis": {
            "declared_permeability_mol_per_m_s_Pa":
                MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA,
            "rows": permeability_rows,
            "the_selection_moves_with_the_permeability": not all(
                r["reproduces_the_selected_membrane"] for r in permeability_rows),
            "scales_at_which_no_membrane_is_admissible": sorted(
                r["permeability_scale"] for r in permeability_rows
                if r["thinnest_admissible_membrane_m"] is None),
            "thinnest_admissible_by_scale_m": {
                str(r["permeability_scale"]): r["thinnest_admissible_membrane_m"]
                for r in permeability_rows},
            "detail": ("the declared hydrogen permeability divides every crossover flux here "
                       "and it is the load-bearing declared input of the whole study, so the "
                       "SELECTION is re-derived on each rung rather than the sensitivity being "
                       "reported as a number. Halving it admits a thinner membrane and doubling "
                       "it forces a thicker one, which is the honest statement: the turndown "
                       "floor this study certifies is only as good as the permeability it was "
                       "given, and that permeability is a single measured literature property "
                       "with no band attached to it"),
        },
        "the_mechanical_arm_is_out_of_scope": {
            "probes": mechanical_rows,
            "every_probe_is_refused": all(r["verdict"] == "out_of_scope"
                                          for r in mechanical_rows),
            "detail": ("PTL compression under stack clamping load and membrane extrusion into "
                       "the PTL pores are real PEMWE constraints and this study does not bound "
                       "either of them. That is measured rather than asserted: all three "
                       "plausible geometries return out_of_scope on the elasticity engine's own "
                       "envelope gates. A 180 um membrane over a 200 um pore and a 250 um "
                       "titanium PTL over a 2 mm channel both fail the engine's plate "
                       "slenderness requirement, because neither is a thin plate; and the "
                       "hydrated membrane under a 2 MPa clamping load leaves the small-strain "
                       "regime at about 2.7 % strain. Titanium is far too stiff for the "
                       "compression arm to bind at stack pressures at all"),
        },
        "the_titanium_ptl_is_not_the_resistor": {
            "effective_conductivity_S_per_m": titanium_effective_conductivity,
            "through_plane_loss_at_250um_V": titanium_through_plane_V,
            "membrane_ohmic_loss_V": selected["membrane_ohmic_loss_V"],
            "ratio_to_the_membrane_term": titanium_through_plane_V
            / selected["membrane_ohmic_loss_V"],
            "detail": ("the titanium PTL's own electronic resistance is not in the budget "
                       "because it is five orders of magnitude below the membrane term, and "
                       "that is arithmetic rather than an assumption. A Gibson-Ashby "
                       "porosity-0.35 sintered titanium effective conductivity of about 1.2e6 "
                       "S/m over 250 um is 2.0e-10 ohm m^2, which is four microvolts at the "
                       "rated current against the membrane's 360 millivolts. "
                       "What DOES matter about the titanium is where it touches the catalyst "
                       "layer, and that is the spreading arm. Interfacial contact resistance "
                       "through the passive titanium-oxide film, which is the real PEMWE "
                       "electronic loss, is not modelled at all"),
        },
        "membrane_and_turndown_grid": candidates,
        "risk_flags": [
            {"flag": "the_declared_hydrogen_permeability_carries_no_band", "severity": "high",
             "detail": (f"{MEMBRANE_H2_PERMEABILITY_MOL_PER_M_S_PA:g} mol/(m s Pa) divides "
                        f"every crossover flux in this study and the literature spread on it is "
                        f"wider than any interval published here. The permeability axis "
                        f"re-derives the selection at half and twice the declared value and the "
                        f"selected membrane moves, so the certified turndown floor is only as "
                        f"good as that one number. Everything derived from it is published "
                        f"beside it so it can be rescaled")},
            {"flag": "no_two_phase_flow_and_no_gas_evacuation_model", "severity": "high",
             "detail": ("the anode of a real electrolyser is a two-phase machine: liquid water "
                        "in, oxygen bubbles out, and the PTL's job is to do both at once. "
                        "Neither is modelled, and the reason is stated rather than glossed -- "
                        "the anode gas phase is oxygen over liquid water, so its oxygen partial "
                        "pressure is pinned at the total pressure minus the vapour pressure and "
                        "there is no Fickian headroom at all, which makes gas evacuation a "
                        "convective problem this lane has no engine for. So nothing here bounds "
                        "water starvation, bubble blockage or the current density at which the "
                        "anode dries out")},
            {"flag": "no_oer_kinetics_no_iridium_loading_and_no_cell_voltage",
             "severity": "high",
             "detail": ("two anode-side ohmic terms out of five or six are computed. There is "
                        "no oxygen-evolution overpotential, no iridium loading, no membrane "
                        "hydration model, no interfacial contact resistance at the "
                        "titanium-oxide passive film and no thermal field, so no polarisation "
                        "curve, no cell voltage, no efficiency and no hydrogen production rate "
                        "is computed or claimed. The certified turndown floor is a safety and "
                        "transport statement, not a performance one")},
            {"flag": "the_recombination_activity_is_a_declared_input", "severity": "medium",
             "detail": (f"{RECOMBINATION_RATE_CONSTANT_PER_S:g} 1/s of first-order distributed "
                        f"recombination is declared, not derived, and it is what makes the "
                        f"selected membrane admissible at all -- the plain-membrane control "
                        f"rows show that without it the only membrane clearing the ceiling at "
                        f"the certified minimum load is the 250 um one, which does not fit the "
                        f"anode allowance, so no plain membrane does both. It is a declared "
                        f"activity and not a derived platinum loading, because deriving a "
                        f"loading would need real kinetics. The activity ladder measures how "
                        f"much the answer moves with it, and its top rung measures where the "
                        f"engine stops being able to resolve it")},
            {"flag": "the_membrane_conductivity_is_a_single_declared_number",
             "severity": "medium",
             "detail": (f"{MEMBRANE_PROTON_CONDUCTIVITY_S_PER_M:g} S/m for a fully hydrated "
                        f"PFSA membrane at 80 C divides every membrane ohmic loss here and it "
                        f"is deliberately NOT decomposed into a water-domain conductivity with "
                        f"a tortuosity closure, because two named closures for that disagree by "
                        f"a factor of five. The ohmic term therefore carries no measured band, "
                        f"which is why the plateau ordering rather than the loss magnitude is "
                        f"what the selection rests on, and why the membrane choice is claimed "
                        f"only to the spacing of the candidate set")},
            {"flag": "the_catalyst_layer_sheet_conductance_is_a_single_declared_number",
             "severity": "medium",
             "detail": (f"{CATALYST_LAYER_CONDUCTIVITY_S_PER_M:g} S/m over "
                        f"{CATALYST_LAYER_THICKNESS_M * 1e6:g} um sets the whole spreading "
                        f"term. A real iridium-oxide layer's effective in-plane conductance "
                        f"depends on its ionomer content, its compaction and its inter-particle "
                        f"contacts, none of which is modelled. Because the spreading loss is "
                        f"linear in the inverse of that conductance and quadratic in the "
                        f"opening, the PTL opening ceiling published here scales as its square "
                        f"root and can be rescaled from the numbers beside it")},
            {"flag": "the_uncontacted_opening_is_a_declared_single_length_scale",
             "severity": "medium",
             "detail": ("a real sintered titanium PTL surface has a distribution of contact "
                        "patches and openings, not one square hole. The spreading arm replaces "
                        "that distribution with a single equiaxed opening and the shape sweep "
                        "shows an elongated one is 1.7 times worse, so the ceiling published "
                        "here is a statement about a characteristic length and not about a "
                        "measured PTL surface. No microporous layer is modelled either, and a "
                        "microporous layer is precisely what removes this loss in practice")},
            {"flag": "the_rated_current_density_is_declared_and_not_selected",
             "severity": "low",
             "detail": (f"{RATED_CURRENT_DENSITY_A_PER_M2 / 1e4:g} A/cm^2 and the "
                        f"{CATHODE_H2_PRESSURE_PA / 1e5:g} bar cathode are inputs. The ohmic "
                        f"terms are evaluated at the rating and the safety rule at the minimum "
                        f"load, which is where each is worst; raising the rating raises both "
                        f"ohmic terms proportionally and makes the safety rule easier, and "
                        f"raising the cathode pressure makes it harder in proportion. No rating "
                        f"and no pressure is selected")},
        ],
        "claim_boundary": (
            "A membrane thickness, a certified minimum load and a ceiling on the anode porous-"
            "transport-layer surface opening for a differential-pressure PEM water-electrolyser "
            "MEA at 80 C with a 30 bar cathode and a DECLARED 2.0 A/cm^2 rating, decided on one "
            "safety rule and two anode-side ohmic terms that pull the thickness in opposite "
            "directions: one-dimensional Fickian permeation of dissolved hydrogen through a "
            "dense membrane with a first-order platinum recombination sink, solved on a pore "
            "network as a reaction-diffusion problem at a Thiele modulus near two, and steady "
            "in-plane electron collection in a 1.7 um iridium-oxide anode catalyst layer across "
            "one uncontacted titanium PTL surface opening, solved as a thin-sheet Poisson "
            "problem with the surrounding titanium as the Dirichlet boundary. Seven thicknesses "
            "from 25 to 250 um, four minimum loads from 0.5 to 2.0 A/cm^2 and seven openings "
            "from 100 to 800 um. The hydrogen permeability, the solubility, the recombination "
            "activity, the membrane proton conductivity and the catalyst-layer sheet conductance "
            "are DECLARED single properties and are not selected; the PTL opening is a reported "
            "ceiling and not an optimum. Cross-checked against the exact reaction-diffusion "
            "slab in both directions, against the double Fourier series and the exact "
            "q*L^2/(8*sigma) slot limit, on a doubled pore network, on a finer mesh, on a "
            "second length scale and on a porosity rescaling. No two-phase flow, no oxygen "
            "evacuation and no water starvation: the reason Fickian gas transport cannot be "
            "written for this anode at all is computed rather than asserted. No OER kinetics, no "
            "iridium loading, no membrane hydration model, no interfacial contact resistance at "
            "the titanium-oxide film, no cell voltage, no polarisation curve, no efficiency, no "
            "hydrogen production rate, no degradation and no measured MEA. No mechanics: PTL "
            "compression and membrane extrusion are retained as three elasticity probes that "
            "all return out_of_scope on the engine's own envelope gates, so no clamping limit "
            "and no PTL stiffness requirement is claimed. What is claimed is the hydrogen "
            "content of the anode gas at turndown with its measured interval, two anode ohmic "
            "terms, and which members of this membrane family a differential-pressure "
            "electrolyser is entitled to certify at all."),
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
    sel = d["selected_design"]
    print(json.dumps({
        "study_id": STUDY_ID,
        "selected": {
            "membrane_um": sel["membrane_thickness_m"] * 1e6,
            "certified_min_load_A_per_cm2": sel["certified_minimum_load_A_per_cm2"],
            "turndown": sel["certified_turndown_ratio"],
            "ptl_opening_um": sel["coarsest_admissible_ptl_surface_opening_m"] * 1e6,
            "anode_h2_vol_pct": sel[
                "anode_h2_volume_fraction_at_the_certified_minimum_load"] * 100.0,
            "ceiling_vol_pct": sel["crossover_ceiling_vol_fraction"] * 100.0,
            "membrane_ohmic_mV": sel["membrane_ohmic_loss_V"] * 1e3,
            "spreading_mV": sel["catalyst_layer_spreading_loss_V"] * 1e3,
            "total_mV": sel["total_anode_ohmic_loss_V"] * 1e3,
        },
        "grid": [
            {"t_um": c["membrane_thickness_m"] * 1e6,
             "i_min_A_per_cm2": c["minimum_load_A_per_m2"] / 1e4,
             "h2_pct": (round(c["anode_h2_volume_fraction"] * 100.0, 4)
                        if c["anode_h2_volume_fraction"] is not None else None),
             "ok": c["crossover_rule_satisfied"],
             "verdict": c["crossover_verdict"],
             "total_mV": (round(c["total_anode_ohmic_loss_V"] * 1e3, 2)
                          if c["total_anode_ohmic_loss_V"] is not None else None),
             "d_um": (c["coarsest_admissible_ptl_opening_m"] * 1e6
                      if c["coarsest_admissible_ptl_opening_m"] else None)}
            for c in d["membrane_and_turndown_grid"]],
        "interval_refusal": d["the_measured_interval_is_what_refused_the_deeper_turndown"][
            "counterfactual_if_the_interval_were_ignored"],
        "withheld": d["the_binding_constraint_is_a_refusal"],
        "crossover_relhw": d["measured_bands"]["crossover_relative_half_width"],
        "closed_form_gaps": {
            "apparent_diffusivity": d["transport_closed_form_control"][
                "apparent_diffusivity_relative_gap"],
            "two_routes": d["transport_closed_form_control"]["two_routes_relative_gap"],
            "square": d["field_exact_solution_control"]["relative_gap"],
            "strip": d["field_exact_solution_control"]["strip_relative_gap"],
        },
        "controls": {
            "porosity_rescaling": d["porosity_rescaling_inertness_control"][
                "relative_difference"],
            "length_rescaling": d["field_scale_invariance_control"]["relative_difference"],
            "transport_mesh": d["transport_mesh_cross_check"]["relative_difference"],
            "field_mesh": d["field_mesh_cross_check"]["relative_difference"],
        },
        "mechanical_all_refused": d["the_mechanical_arm_is_out_of_scope"][
            "every_probe_is_refused"],
        "permeability_axis": d["permeability_sensitivity_axis"][
            "thinnest_admissible_by_scale_m"],
        "shape": [(r["aspect_ratio"], r["multiple_of_the_equiaxed_pore"])
                  for r in d["ptl_opening_shape_sweep"]["rows"]],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
