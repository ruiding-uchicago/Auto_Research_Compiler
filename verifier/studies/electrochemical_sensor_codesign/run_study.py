#!/usr/bin/env python3
"""Run a molecular-to-device PFOA impedimetric sensor co-design."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LANE = ROOT.parents[1]
OUTPUTS = ROOT / "outputs"
RECORDS = OUTPUTS / "records"
HANDOFFS = OUTPUTS / "handoffs"
sys.path.insert(0, str(LANE / "src"))
sys.path.insert(0, str(LANE / "workers"))
sys.path.insert(0, str(ROOT))

# The common non-electronic correction is no longer a literal in this file. It is a
# measured constant belonging to `competitive_binding`, calibrated against Springs & Haake,
# JACS 99 (1977) 3135 and the alkylguanidinium series experiment cannot distinguish from
# it, and its half-width is the spread of that set. Importing it rather than copying it is
# the point: this study, pfas_water_treatment_codesign and pfos_bcd_rgfet_audit previously
# declared THREE different pairs of numbers for one physical quantity.
from _binding_calibration import (  # noqa: E402
    CALIBRATED_CORRECTION_EV,
    CALIBRATED_HALF_WIDTH_EV,
    CALIBRATION,
)

from adapters import HandoffError, prepare_handoff  # noqa: E402
from contract import digest, stable_bytes, verify  # noqa: E402
from lane import run_one  # noqa: E402
from make_manifest import write_manifest  # noqa: E402
from model_adapters import (  # noqa: E402
    AdapterError,
    build_adapter_record,
    derive_eis_requests,
    derive_moscap_requests,
    file_sha256,
    observable,
    verify_adapter_record,
)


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


# The three analytes: the PFOA target plus PFBA and acetate interferents.
ANALYTES = _cfg("ANALYTES", {
    0: ("pfoa", "perfluorooctanoate (PFOA)"),
    1: ("pfba", "perfluorobutanoate (PFBA)"),
    2: ("acetate", "acetate"),
})
RECEPTOR_CODE = _cfg("RECEPTOR_CODE", 0)  # receptor index in the shared molecular library (guanidinium)
POSE_CODE = _cfg("POSE_CODE", 0)  # pose index in the shared molecular library

# The low-frequency impedance contrast a readout must produce to be worth fabricating.
# It used to be a pass/fail on the modelled guanidinium electrode; it is now inverted into
# a requirement ON THE RECEPTOR, because with the correction calibrated the modelled
# receptor misses it by nine decades and the threshold itself is the only part of that
# claim that survived.
SIGNAL_THRESHOLD = _cfg("SIGNAL_THRESHOLD", 0.10)
VACUUM_PERMITTIVITY_F_PER_M = _cfg("VACUUM_PERMITTIVITY_F_PER_M", 8.8541878128e-12)  # CODATA vacuum permittivity
ELEMENTARY_CHARGE_C = _cfg("ELEMENTARY_CHARGE_C", 1.602176634e-19)  # CODATA elementary charge
K_B_EV_PER_K = _cfg("K_B_EV_PER_K", 8.617333262145e-5)  # CODATA Boltzmann constant in eV/K
# The attestations every typed handoff in this study carries.
HANDOFF_CONTEXT = _cfg("HANDOFF_CONTEXT", {
    "attestations": [
        "same geometry",
        "same fragments",
        "same charge and spin",
        "same solvent model",
        "same receptor",
        "declared analyte identity",
        "same free-energy correction protocol",
        "same solution composition",
        "same receptor surface",
        "same electrolyte",
        "same temperature",
        "same charge convention",
    ]
})

# ------------------------------------------------------------------ study inputs
# Lifted to module level 2026-08-18 so `config.json` can reach them. Values unchanged.
#
# NOT here on purpose: the common non-electronic correction and its half-width. They are
# imported from `workers/_binding_calibration.py` above, are consumed by five places at
# once, and are edited GLOBALLY by writing `workers/_binding_calibration_override.json`
# e.g. {"correction_eV": 0.75, "half_width_eV": 0.09}. Copying them into this config would
# re-create by construction the three-different-numbers-for-one-quantity fork that module
# exists to prevent.

# The molecular recognition ladder: UMA pre-relaxation, then implicit-water xTB, then a
# two-basis counterpoise PySCF check, on the same pose for all three analytes.
MOLECULAR_UMA_PARAMS = _cfg("MOLECULAR_UMA_PARAMS", {"fmax_eV_per_A": 0.08, "max_steps": 200})
MOLECULAR_XTB_PARAMS = _cfg("MOLECULAR_XTB_PARAMS", {"fmax_eV_per_A": 0.08, "max_steps": 300})  # implicit-water xTB refinement of the UMA pose
MOLECULAR_PYSCF_PARAMS = _cfg("MOLECULAR_PYSCF_PARAMS", {"functional_code": 0, "basis_code": 1, "grid_level": 1})  # STO-3G to def2-SVP counterpoise HF validation
# The caller-declared model discrepancy handed to `binding_delta` on top of the measured
# pose and basis half-widths it receives as typed handoffs.
DECLARED_MODEL_DISCREPANCY_EV = _cfg("DECLARED_MODEL_DISCREPANCY_EV", 0.15)

# The assay matrix handed to `competitive_binding`.
PFBA_CONCENTRATION_M = _cfg("PFBA_CONCENTRATION_M", 1.0e-12)                 # trace interferent
ACETATE_CONCENTRATION_M = _cfg("ACETATE_CONCENTRATION_M", 1.0e-12)              # trace interferent
ASSAY_TEMPERATURE_K = _cfg("ASSAY_TEMPERATURE_K", 298.15)  # assay temperature, K
# Still declared, not calibrated. Every member of the calibration set is acetate, so the
# set calibrates the COMMON term and says nothing about species dependence.
DIFFERENTIAL_CORRECTION_HALF_WIDTH_EV = _cfg("DIFFERENTIAL_CORRECTION_HALF_WIDTH_EV", 0.08)
BLANK_PFOA_CONCENTRATION_M = _cfg("BLANK_PFOA_CONCENTRATION_M", 1.0e-18)           # the blank arm: PFOA effectively absent
TARGET_PFOA_CONCENTRATION_M = _cfg("TARGET_PFOA_CONCENTRATION_M", 5.0e-7)           # the target arm: 500 nM PFOA

# The negative control: the SAME competitive model at the correction this study used to
# declare. It MUST come back `contradicted`; if it ever came back `supported` that would
# itself be the finding.
REFUTED_CORRECTION_EV = _cfg("REFUTED_CORRECTION_EV", 0.35)
REFUTED_CORRECTION_HALF_WIDTH_EV = _cfg("REFUTED_CORRECTION_HALF_WIDTH_EV", 0.15)  # the half-width that went with the refuted +0.35 eV correction

# The supporting electrolyte, 10 mM NaCl.
SOLUTION_PARAMS = _cfg("SOLUTION_PARAMS", {"concentration_mol_per_L": 0.01, "temperature_K": 298.15, "salt_code": 0})

# Receptor layer and interface, handed to `chemfet_transduction`.
TRANSDUCTION_CONSTANTS = _cfg("TRANSDUCTION_CONSTANTS", {
    "receptor_density_per_nm2": 0.50,
    "effective_bound_charge_e": -1.0,
    "charge_centroid_distance_nm": 1.0,
    "interfacial_capacitance_F_per_m2": 0.10,
    "declared_transduction_relative_half_width": 0.35,
})

# The electrostatic device: 2 nm SiO2 on p-Si, handed to `devsim_moscap`.
MOSCAP_CONSTANTS = _cfg("MOSCAP_CONSTANTS", {
    "base_gate_voltage_V": 0.15,
    "acceptor_density_cm3": 1.0e16,
    "oxide_thickness_nm": 2.0,
    "silicon_thickness_um": 2.0,
    "temperature_K": 298.15,
    "oxide_relative_permittivity": 3.9,
})

# The readout: a Randles spectrum whose Rs, Rct and CPE magnitude come from the electrolyte
# and the two DEVSIM solves.
EIS_CONSTANTS = _cfg("EIS_CONSTANTS", {
    "electrode_area_cm2": 0.05,
    "electrode_spacing_m": 5.0e-4,
    "redox_electron_count": 1.0,
    "blank_exchange_current_density_A_per_cm2": 5.0e-6,
    "barrier_transfer_coefficient": 0.5,
    "cpe_exponent": 0.92,
    "warburg_coefficient_ohm_s_half": 8.0,
    "frequency_min_Hz": 0.1,
    "frequency_max_Hz": 100000.0,
    "points_per_decade": 10,
})
# `derive_eis_requests` refuses a spectrum pair whose target Rct is within 1% of the
# blank's -- a degenerate spectrum is not a design. Asked here first, in its own
# arithmetic, so the study can record WHY it abstains instead of dying inside a handoff.
DEGENERATE_SPECTRUM_RCT_RATIO_FLOOR = _cfg("DEGENERATE_SPECTRUM_RCT_RATIO_FLOOR", 1.01)

DEFAULT_TIMEOUT_S = _cfg("DEFAULT_TIMEOUT_S", 1800.0)                     # per-solver wall clock ceiling, seconds


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")


def _clean_generated_json() -> None:
    for directory in (RECORDS, HANDOFFS):
        directory.mkdir(parents=True, exist_ok=True)
        for path in directory.glob("*.json"):
            path.unlink()


def _secondary(record: dict[str, Any], name: str) -> float:
    return observable(record, name)


def _uncertainty(record: dict[str, Any]) -> dict[str, Any]:
    return dict(record.get("observable", {}).get("uncertainty") or {})


def _abstain_with_conditional_design(
    *,
    evidence: list[dict[str, Any]],
    records: dict[str, Any],
    paths: dict[str, Any],
    solution: dict[str, Any],
    moscap_constants: dict[str, Any],
    eis_constants: dict[str, Any],
    transduction_common: dict[str, Any],
    binding_common: dict[str, Any],
    requirement: dict[str, Any],
    moscap_adapter_evidence: dict[str, Any],
) -> dict[str, Any]:
    """Withhold the sensor claim, and publish the receptor specification instead.

    THE SELECTION CHANGED, AND THIS IS WHY.

    The previously certified record selected a guanidinium-terminated 2 nm SiO2/p-Si
    electrode for 500 nM PFOA on a derived 49.2 % low-frequency impedance increase. That
    number was manufactured by a DECLARED +0.35 eV common non-electronic correction, which
    credited ONE hydrated guanidinium ion with Ka = 3.9e6 M^-1 for acetate against a
    measured 0.37 M^-1 (Springs & Haake, JACS 99 (1977) 3135) -- a value already sitting in
    a comment inside `workers/competitive_binding.py`. At 3.9e6 the modelled monovalent
    headgroup was within a factor of 4.4 of GC5A-6C, a PENTA-guanidinium calixarene that
    threads PFOA's fluorous tail through a hydrophobic cavity and whose 1.7e7 M^-1 is one
    of the strongest measured PFAS affinities in the literature. Nothing in the pipeline
    objected, because the error was common to every candidate and ranking survived it.

    With the correction calibrated the same pipeline gives an occupancy of order 1e-8 and a
    target Rct within 1e-8 of the blank, and `derive_eis_requests` refuses to derive a
    spectrum pair that degenerate. That refusal is the correct answer. The electrode, the
    electrolyte, the blank device and the readout physics are unchanged and still stand;
    the RECEPTOR does not.

    So what is published is the affinity a receptor would have to have, and the two
    MEASURED receptors that bracket it. That is the same shape `sweat_chloride_sensor`
    reached for the same reason -- the product is a receptor specification, not a device.
    """
    bracket = CALIBRATION["pre_organisation_bracket"]
    required_ka = requirement["required_pfoa_association_constant_M_inverse"]
    decision = {
        "schema": "physroute.electrochemical_sensor_codesign.v2",
        "decision_status": "scientific_abstention_with_conditional_design",
        "validation_status": "conditional_specification_pending_a_receptor",
        "abstention": {
            "withheld_claim": (
                "that a guanidinium-terminated 2 nm SiO2/p-Si electrode transduces 500 nM "
                "PFOA into a measurable impedance change"
            ),
            "reason": (
                "With the common non-electronic correction calibrated against Springs & "
                "Haake (JACS 99 (1977) 3135) instead of declared at +0.35 eV, the "
                "competitive occupancy at 500 nM PFOA falls from 3.76e-02 to "
                f"{requirement['modelled_guanidinium']['occupancy']:.3g} and the derived "
                f"target/blank Rct ratio to {requirement['achieved_Rct_ratio']:.9f}. "
                "device_electrostatics_to_randles.v1 refuses a spectrum pair whose target "
                "Rct is within 1 percent of the blank, so no target spectrum exists to "
                "select on. The refusal is the model-form adapter working, not a failure "
                "to run."
            ),
            "what_still_stands": [
                "the molecular chain (uma_complex, xtb_complex, pyscf_complex, "
                "binding_delta) and its geometries and energies, unchanged",
                "the calibrated competitive-binding occupancy, which is the number that "
                "withdrew the claim",
                "the pyEQL electrolyte state and Debye length",
                "the blank and target DEVSIM electrostatics and the "
                "binding_charge_to_moscap.v1 adapter",
            ],
            "what_is_withdrawn": [
                "the 49.2 percent relative impedance increase",
                "the derived target Randles spectrum and its Kramers-Kronig validation",
                "the claim that this receptor chemistry is a PFOA sensor at any "
                "environmentally relevant concentration",
            ],
        },
        "conditional_design": {
            "label": (
                "2 nm SiO2/p-Si electrode, 10 mM NaCl, ferri/ferrocyanide EIS readout at "
                "0.5 receptor/nm2 -- CONDITIONAL on a receptor with Ka >= "
                f"{required_ka:.3g} M^-1 for PFOA. The modelled guanidinium misses this by "
                f"{requirement['modelled_guanidinium']['shortfall_decades']:.1f} decades"
            ),
            "receptor_requirement": requirement,
            "measured_receptors_that_clear_it": {
                key: {
                    "Ka_M_inverse": value["Ka_M_inverse"],
                    "margin_decades": math.log10(value["Ka_M_inverse"] / required_ka),
                    "provenance": value["provenance"],
                }
                for key, value in bracket.items()
            },
            "why_no_monovalent_headgroup_will_do": (
                "Both receptors that clear the requirement are pre-organised and bury the "
                "perfluoroalkyl tail: a penta-guanidinium calixarene cavity and a "
                "cross-linked beta-cyclodextrin network. The calibration set measures "
                "exactly the opposite regime -- five alkylguanidinium cations whose "
                "aqueous carboxylate association experiment cannot distinguish from zero. "
                "The gap between them is multivalency and hydrophobic burial, which this "
                "lane's molecular library cannot even build: "
                "workers/_complex_library_extra.json records the absence of macrocycles as "
                "a deliberate gap, because a headgroup-contact pose builder handed a "
                "macrocycle returns a rim contact rather than a threaded guest."
            ),
            "electrolyte": {
                "supporting_electrolyte": "10 mM NaCl at 298.15 K",
                "predicted_debye_length_nm": observable(solution, "debye_length_nm", "nm"),
                "predicted_conductivity_S_per_m": observable(solution, "conductivity", "S/m"),
            },
            "electrostatic_device": {
                "substrate": "p-Si, acceptor density 1e16 cm^-3",
                "oxide_thickness_nm": moscap_constants["oxide_thickness_nm"],
                "oxide_relative_permittivity": moscap_constants["oxide_relative_permittivity"],
                "base_gate_voltage_V": moscap_constants["base_gate_voltage_V"],
                "blank_surface_potential_V": observable(
                    records["blank_moscap"], "surface_potential", "V"),
                "target_surface_potential_V": observable(
                    records["target_moscap"], "surface_potential", "V"),
                "receptor_density_per_nm2": transduction_common["receptor_density_per_nm2"],
            },
            "readout_constants": eis_constants,
        },
        "calibration_of_the_common_correction": {
            "correction_eV": CALIBRATED_CORRECTION_EV,
            "half_width_eV": CALIBRATED_HALF_WIDTH_EV,
            "half_width_is": (
                "the spread of the corrections that five measured host/guest pairs imply, "
                "not a declared allowance"),
            "anchor": CALIBRATION["anchor"],
            "members": CALIBRATION["members"],
            "shared_band": CALIBRATION["shared_band"],
            "half_width_decomposition": CALIBRATION["half_width_decomposition"],
            "refused_by_the_chain": CALIBRATION["refused_by_the_chain"],
            "pre_organisation_bracket": CALIBRATION["pre_organisation_bracket"],
            "pre_organisation_note": CALIBRATION["pre_organisation_note"],
            "not_covered": CALIBRATION["not_covered"],
        },
        "selection_objective": {
            "used_evidence_roles": ["decision_path"],
            "excluded_evidence_roles": ["negative_control"],
            "used_candidates": [
                item["candidate"] for item in evidence if item["role"] == "decision_path"
            ],
            "rule": (
                "select a fully coupled nominal design only if every molecular, solution, "
                "electrostatic and causal-EIS stage is supported AND the derived "
                "low-frequency impedance increase exceeds 10 percent. The impedance "
                "condition is not met, so no design is selected; the threshold is instead "
                "inverted into the receptor affinity that would meet it."
            ),
            "changed_from_the_previously_certified_decision": (
                "SELECTION CHANGED. The previously certified record selected a "
                "guanidinium-terminated electrode at 500 nM PFOA on a 49.2 percent "
                "impedance increase and reported decision_status design_selected. That "
                "selection is withdrawn. The correction it rested on was refuted by a "
                "measurement this lane was already citing."
            ),
        },
        "engine_evidence": evidence,
        "adapter_evidence": [moscap_adapter_evidence],
        "handoff_chain": [
            "UMA-relaxed molecular geometry -> xTB/ALPB-water geometry artifact",
            "xTB geometry -> two-basis PySCF counterpoise artifact validation",
            "typed xTB/PySCF energies -> delta-corrected conditional binding inputs",
            "delta-corrected energies plus the MEASURED common correction -> competitive "
            "occupancy and its asymmetric interval",
            "typed competitive occupancy, both interval corners, and pyEQL Debye length -> "
            "bound-charge gate shift",
            "content-addressed binding_charge_to_moscap.v1 -> DEVSIM blank/target requests",
            "the readout chain stops here: no target spectrum can be derived",
        ],
        "candidate_results": {
            "binding": {
                "blank": _summary(records["blank_binding"], (
                    "pfoa_occupancy_half_width", "log10_pfoa_fractional_site_occupancy",
                    "pfoa_occupancy_half_width_decades")),
                "target": _summary(records["target_binding"], (
                    "pfoa_occupancy_half_width", "log10_pfoa_fractional_site_occupancy",
                    "pfoa_occupancy_half_width_decades",
                    "pfoa_occupancy_interval_low", "pfoa_occupancy_interval_high")),
            },
            "transduction": {
                "blank": _summary(records["blank_transduction"]),
                "target": _summary(records["target_transduction"]),
            },
            "device": {
                "blank": _summary(records["blank_moscap"]),
                "target": _summary(records["target_moscap"]),
            },
        },
        "risk_flags": [
            "THE RECEPTOR CLAIM IS WITHDRAWN. A monovalent guanidinium does not bind PFOA "
            "at 500 nM once the common non-electronic correction is calibrated rather than "
            "declared",
            "the calibration anchors on a SOLUTION-PHASE bimolecular association, but this "
            "receptor is surface-tethered and does not pay the same translational entropy; "
            "the residual is known in sign -- immobilisation strengthens surface binding -- "
            "so the required affinity is conservative and the modelled occupancy a lower "
            "bound. Its size is not established, and it is the single largest open question "
            "in this record",
            "the receptor requirement is a LOWER BOUND twice over: the MOS divider is taken "
            "at its ideal series value and the low-frequency impedance drops the Warburg "
            "term",
            "differential_correction_half_width_eV remains caller-declared; every member of "
            "the calibration set is acetate, so the set calibrates only the common term",
            "the two bracketing receptors are measured under their own conditions (10 mM "
            "HEPES pH 7.4 for GC5A-6C; unstated batch conditions for the beta-CD polymer) "
            "and neither was measured on this electrode",
            "solution_chemistry models 10 mM NaCl as a single strong electrolyte and omits "
            "the dilute ferri/ferrocyanide reporter, Stern layer, and specific adsorption",
            "DEVSIM is a MOS electrostatic surrogate; the binding-potential boundary "
            "condition requires calibration on a fabricated electrode",
        ],
        "wet_lab_validation": [
            "measure the aqueous PFOA association constant of the candidate receptor "
            "directly (ITC or a competitive indicator displacement assay) before any "
            "device work; the requirement in this record is stated in exactly that quantity",
            "fabricate the blank electrode and confirm the modelled blank Rct and CPE",
            "if a receptor clearing the requirement is available, repeat the target arm and "
            "re-derive the spectrum pair",
        ],
    }
    decision["decision_sha256"] = digest(
        {key: value for key, value in decision.items() if key != "decision_sha256"}
    )
    (OUTPUTS / "decision.json").write_bytes(stable_bytes(decision))
    write_manifest()
    return decision


def _receptor_requirement(
    *,
    threshold: float,
    blank_rct: float,
    series_resistance: float,
    thermal_voltage: float,
    alpha: float,
    blank_apparent_capacitance_F_per_cm2: float,
    oxide_thickness_nm: float,
    oxide_relative_permittivity: float,
    receptor_density_per_nm2: float,
    effective_bound_charge_e: float,
    screening_factor: float,
    interfacial_capacitance_F_per_m2: float,
    pfoa_concentration_M: float,
    correction_eV: float,
    temperature_K: float,
) -> dict[str, Any]:
    """Invert the readout chain: the affinity a receptor must have to be worth building.

    Every link is closed form and every one of them is a relation this pipeline's own
    engines and adapters already use, read backwards:

      1. Z(f_min) ~ Rs + Rct, so a contrast of `threshold` needs
             Rct_target / Rct_blank > 1 + threshold * (Rs + Rct_blank) / Rct_blank
      2. `derive_eis_requests` sets Rct_target = Rct_blank * exp(alpha*|dpsi|/V_T) exactly,
         so that inverts to a required surface-potential displacement.
      3. The MOS series divider gives dpsi_s/dV_G = C_ox/(C_ox+C_s) = 1 - C_app/C_ox, from
         the BLANK device's own published apparent capacitance. On the numbers this study
         ships that predicts 0.925 against the 0.955 the two DEVSIM solves actually gave --
         3 % on a quantity that multiplies the answer, and the direction is stated below.
      4. `chemfet_transduction` sets V = -theta*q*e*n_site*exp(-d/lambda)/C, exact.
      5. The Langmuir balance gives Ka = theta / ((1-theta) * C_PFOA); the two competitors
         sit at 1 pM and contribute below 1e-11 of the site balance, so they are dropped
         here and the full three-ligand solve in `competitive_binding` is what the
         consistency check at the call site compares against.

    The result is a LOWER BOUND in two independent ways -- the ideal-divider step 3 and the
    neglected Warburg term in step 1 both make the requirement look easier than it is -- so
    a receptor that merely meets it is not yet a design.
    """
    if not 0.0 < threshold or blank_rct <= 0.0 or thermal_voltage <= 0.0:
        raise ValueError("receptor requirement needs a positive threshold and blank device")

    required_rct_ratio = 1.0 + threshold * (series_resistance + blank_rct) / blank_rct
    required_delta_psi = (thermal_voltage / alpha) * math.log(required_rct_ratio)

    oxide_capacitance_F_per_cm2 = (
        VACUUM_PERMITTIVITY_F_PER_M * oxide_relative_permittivity
        / (oxide_thickness_nm * 1.0e-9)) * 1.0e-4
    psi_per_gate_volt = 1.0 - blank_apparent_capacitance_F_per_cm2 / oxide_capacitance_F_per_cm2
    if not 0.0 < psi_per_gate_volt <= 1.0:
        raise ValueError(
            f"MOS divider outside (0, 1]: {psi_per_gate_volt!r}; the blank apparent "
            "capacitance is not below the oxide capacitance and the series model does "
            "not describe this device")
    required_gate_shift = required_delta_psi / psi_per_gate_volt

    charge_per_site_C = abs(effective_bound_charge_e) * ELEMENTARY_CHARGE_C
    site_density_m2 = receptor_density_per_nm2 * 1.0e18
    volts_per_unit_occupancy = (
        charge_per_site_C * site_density_m2 * screening_factor
        / interfacial_capacitance_F_per_m2)
    required_occupancy = required_gate_shift / volts_per_unit_occupancy
    if not 0.0 < required_occupancy < 1.0:
        raise ValueError(
            f"required occupancy {required_occupancy!r} is not a fraction; this electrode "
            "cannot reach the threshold at any affinity and the requirement is not a "
            "specification but a refusal")

    required_ka = required_occupancy / ((1.0 - required_occupancy) * pfoa_concentration_M)
    kt = K_B_EV_PER_K * temperature_K
    required_free_energy_eV = -kt * math.log(required_ka)
    return {
        "signal_threshold_relative_impedance_increase": threshold,
        "required_Rct_ratio": required_rct_ratio,
        "required_surface_potential_change_V": required_delta_psi,
        "mos_surface_potential_per_gate_volt": psi_per_gate_volt,
        "required_effective_gate_shift_V": required_gate_shift,
        "required_occupancy": required_occupancy,
        "required_pfoa_association_constant_M_inverse": required_ka,
        "required_pfoa_conditional_free_energy_eV": required_free_energy_eV,
        "required_delta_corrected_interaction_energy_eV": (
            required_free_energy_eV - correction_eV),
        "at_pfoa_concentration_M": pfoa_concentration_M,
        "bound_direction": (
            "LOWER BOUND. The MOS divider is taken at its ideal series-capacitance value "
            "and the low-frequency impedance is approximated as Rs + Rct, dropping the "
            "Warburg term; both make the requirement easier than a real device's. A "
            "receptor that only just meets this has not been shown to work."
        ),
    }


def _summary(record: dict[str, Any], secondary_names: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "engine": record["engine"]["id"],
        "verdict": record["verdict"],
        "observable": {
            "name": record["observable"]["name"],
            "value": record["observable"]["value"],
            "unit": record["observable"]["unit"],
            "uncertainty": record["observable"]["uncertainty"],
        },
        "secondary": {
            item["name"]: {"value": item["value"], "unit": item["unit"]}
            for item in record.get("secondary_observables", [])
            if item.get("name") in secondary_names
        },
        "gate_summary": record["gate_summary"],
        "request_sha256": record["request_sha256"],
        "result_sha256": record["result_sha256"],
    }


def _require(record: dict[str, Any], verdict: str, label: str) -> None:
    if record.get("verdict") != verdict:
        raise RuntimeError(f"{label} returned {record.get('verdict')!r}, expected {verdict!r}")


def run_and_retain(
    label: str,
    engine: str,
    params: dict[str, Any],
    *,
    role: str,
    application_relevance: str,
    timeout: float,
    artifacts: list[dict[str, Any]] | None = None,
    handoff_provenance: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    record = run_one(
        engine,
        params,
        timeout=timeout,
        artifacts=artifacts,
        handoff_provenance=handoff_provenance,
    )
    if not verify(record):
        raise RuntimeError(f"candidate-lane record failed its own hash verification: {label}")
    record.pop("duration_seconds", None)
    result_hash = record["result_sha256"]
    path = RECORDS / f"{_slug(label)}__{result_hash[:16]}.json"
    path.write_bytes(stable_bytes(record))
    evidence = {
        "candidate": label,
        "engine": engine,
        "role": role,
        "application_relevance": application_relevance,
        "verdict": record["verdict"],
        "record_path": path.relative_to(ROOT).as_posix(),
        "result_sha256": result_hash,
        "record_file_sha256": file_sha256(path),
        "request_sha256": record["request_sha256"],
    }
    return record, evidence, path


def typed_handoff(
    source: dict[str, Any],
    source_observable: str,
    target_engine: str,
    parameter: str,
    target_params: dict[str, Any],
) -> dict[str, Any]:
    try:
        return prepare_handoff(
            source,
            source_observable,
            target_engine,
            parameter,
            context=HANDOFF_CONTEXT,
            target_params=target_params,
        )
    except HandoffError as exc:
        raise RuntimeError(
            f"typed handoff to {target_engine}.{parameter} failed: {exc}"
        ) from exc


def _write_adapter(
    name: str,
    *,
    adapter_id: str,
    sources: dict[str, tuple[Path, dict[str, Any]]],
    targets: dict[str, tuple[Path, dict[str, Any]]],
    constants: dict[str, Any],
    equations: list[str],
    assumptions: list[str],
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    record = build_adapter_record(
        root=ROOT,
        adapter_id=adapter_id,
        source_records=sources,
        target_records=targets,
        constants=constants,
        equations=equations,
        assumptions=assumptions,
    )
    path = HANDOFFS / f"{name}__{record['adapter_sha256'][:16]}.json"
    path.write_bytes(stable_bytes(record))
    verify_adapter_record(record, ROOT)
    evidence = {
        "adapter_id": adapter_id,
        "record_path": path.relative_to(ROOT).as_posix(),
        "adapter_sha256": record["adapter_sha256"],
        "record_file_sha256": file_sha256(path),
        "source_labels": sorted(sources),
        "target_labels": sorted(targets),
    }
    return record, evidence, path


def build_study(timeout: float) -> dict[str, Any]:
    _clean_generated_json()
    evidence: list[dict[str, Any]] = []
    records: dict[str, dict[str, Any]] = {}
    paths: dict[str, Path] = {}

    # Molecular recognition: the same guanidinium headgroup pose is independently
    # relaxed for PFOA, PFBA, and acetate.  Each xTB aqueous geometry is then checked by
    # a real two-basis PySCF counterpoise calculation before the conditional binding model.
    for analyte_code, (short, display) in ANALYTES.items():
        uma, item, path = run_and_retain(
            f"molecular_uma_{short}",
            "uma_complex",
            dict(MOLECULAR_UMA_PARAMS,
                 receptor_code=RECEPTOR_CODE,
                 analyte_code=analyte_code,
                 pose_code=POSE_CODE),
            role="decision_path",
            application_relevance=(
                f"CPU UMA pre-relaxation of the surface-guanidinium molecular proxy with {display}"
            ),
            timeout=timeout,
        )
        _require(uma, "supported", f"UMA {display}")
        evidence.append(item)
        records[f"uma_{short}"], paths[f"uma_{short}"] = uma, path

        xtb, item, path = run_and_retain(
            f"molecular_xtb_water_{short}",
            "xtb_complex",
            dict(MOLECULAR_XTB_PARAMS),
            role="decision_path",
            application_relevance=(
                f"implicit-water geometry and interaction refinement for the {display} recognition pose"
            ),
            timeout=timeout,
            artifacts=uma.get("artifacts", []),
        )
        _require(xtb, "supported", f"xTB {display}")
        evidence.append(item)
        records[f"xtb_{short}"], paths[f"xtb_{short}"] = xtb, path

        dft, item, path = run_and_retain(
            f"molecular_pyscf_cp_hf_{short}",
            "pyscf_complex",
            dict(MOLECULAR_PYSCF_PARAMS),
            role="decision_path",
            application_relevance=(
                f"STO-3G to def2-SVP counterpoise HF validation of the {display} electronic correction"
            ),
            timeout=timeout,
            artifacts=xtb.get("artifacts", []),
        )
        _require(dft, "supported", f"PySCF {display}")
        evidence.append(item)
        records[f"dft_{short}"], paths[f"dft_{short}"] = dft, path

        delta_params = {
            "xtb_aqueous_interaction_eV": observable(
                xtb, "aqueous_frozen_fragment_interaction_energy_eV", "eV"
            ),
            "xtb_gas_interaction_eV": observable(
                xtb, "gas_phase_frozen_fragment_interaction_energy_eV", "eV"
            ),
            "dft_gas_interaction_eV": observable(
                dft, "gas_phase_counterpoise_interaction_energy_eV", "eV"
            ),
            "xtb_aqueous_pose_half_width_eV": observable(
                xtb, "aqueous_pose_sensitivity_half_width_eV", "eV"
            ),
            "dft_basis_half_width_eV": observable(
                dft, "basis_refinement_half_width_eV", "eV"
            ),
            "declared_model_discrepancy_eV": DECLARED_MODEL_DISCREPANCY_EV,
        }
        delta_provenance = [
            typed_handoff(xtb, "aqueous_frozen_fragment_interaction_energy_eV", "binding_delta", "xtb_aqueous_interaction_eV", delta_params),
            typed_handoff(xtb, "gas_phase_frozen_fragment_interaction_energy_eV", "binding_delta", "xtb_gas_interaction_eV", delta_params),
            typed_handoff(dft, "gas_phase_counterpoise_interaction_energy_eV", "binding_delta", "dft_gas_interaction_eV", delta_params),
            typed_handoff(xtb, "aqueous_pose_sensitivity_half_width_eV", "binding_delta", "xtb_aqueous_pose_half_width_eV", delta_params),
            typed_handoff(dft, "basis_refinement_half_width_eV", "binding_delta", "dft_basis_half_width_eV", delta_params),
        ]
        delta, item, path = run_and_retain(
            f"binding_delta_{short}",
            "binding_delta",
            delta_params,
            role="decision_path",
            application_relevance=(
                f"content-addressed implicit-water plus PySCF delta correction for {display}"
            ),
            timeout=timeout,
            handoff_provenance=delta_provenance,
        )
        _require(delta, "supported", f"binding delta {display}")
        evidence.append(item)
        records[f"delta_{short}"], paths[f"delta_{short}"] = delta, path

    binding_common = {
        "pfoa_interaction_eV": observable(
            records["delta_pfoa"], "delta_corrected_implicit_water_interaction_energy_eV", "eV"
        ),
        "pfba_interaction_eV": observable(
            records["delta_pfba"], "delta_corrected_implicit_water_interaction_energy_eV", "eV"
        ),
        "acetate_interaction_eV": observable(
            records["delta_acetate"], "delta_corrected_implicit_water_interaction_energy_eV", "eV"
        ),
        "pfoa_interaction_half_width_eV": observable(
            records["delta_pfoa"], "total_conservative_half_width_eV", "eV"
        ),
        "pfba_interaction_half_width_eV": observable(
            records["delta_pfba"], "total_conservative_half_width_eV", "eV"
        ),
        "acetate_interaction_half_width_eV": observable(
            records["delta_acetate"], "total_conservative_half_width_eV", "eV"
        ),
        "pfba_concentration_M": PFBA_CONCENTRATION_M,
        "acetate_concentration_M": ACETATE_CONCENTRATION_M,
        "temperature_K": ASSAY_TEMPERATURE_K,
        "common_non_electronic_correction_eV": CALIBRATED_CORRECTION_EV,
        "common_correction_half_width_eV": CALIBRATED_HALF_WIDTH_EV,
        # Still declared. Every member of the calibration set is acetate, so the set
        # calibrates the COMMON term and says nothing about species dependence.
        "differential_correction_half_width_eV": DIFFERENTIAL_CORRECTION_HALF_WIDTH_EV,
    }
    binding_cases = {
        "blank_binding": dict(binding_common,
                              pfoa_concentration_M=BLANK_PFOA_CONCENTRATION_M),
        "target_binding": dict(binding_common,
                               pfoa_concentration_M=TARGET_PFOA_CONCENTRATION_M),
    }
    for label, params in binding_cases.items():
        provenance = []
        for short in ("pfoa", "pfba", "acetate"):
            source = records[f"delta_{short}"]
            provenance.extend([
                typed_handoff(source, "delta_corrected_implicit_water_interaction_energy_eV", "competitive_binding", f"{short}_interaction_eV", params),
                typed_handoff(source, "total_conservative_half_width_eV", "competitive_binding", f"{short}_interaction_half_width_eV", params),
            ])
        record, item, path = run_and_retain(
            label,
            "competitive_binding",
            params,
            role="decision_path",
            application_relevance=(
                "competitive guanidinium-site occupancy in the declared low-interferent assay matrix"
            ),
            timeout=timeout,
            handoff_provenance=provenance,
        )
        _require(record, "supported", label)
        evidence.append(item)
        records[label], paths[label] = record, path

    # ------------------------------------------------------- the refutation, as a record
    #
    # The study's previous negative control was a phase-scrambled EIS spectrum, and it went
    # with the readout arm. This replaces it with a stronger one: the SAME competitive
    # model run at the correction this study used to declare, +0.35 eV, retained and
    # expected to come back `contradicted`.
    #
    # It is a negative control in the strict sense the lane means -- a run that MUST fail,
    # whose passing would itself be the finding -- and it is better than the one it
    # replaces, because it refutes a number this study actually shipped rather than a
    # synthetic spectrum. It also makes the calibration falsifiable from inside the study:
    # if someone widened the calibration band far enough to re-admit 0.35, this record
    # would turn `supported` and the test below would fail.
    refuted_params = dict(binding_common,
                          pfoa_concentration_M=TARGET_PFOA_CONCENTRATION_M)
    refuted_params["common_non_electronic_correction_eV"] = REFUTED_CORRECTION_EV
    refuted_params["common_correction_half_width_eV"] = REFUTED_CORRECTION_HALF_WIDTH_EV
    refuted_provenance = []
    for short in ("pfoa", "pfba", "acetate"):
        source = records[f"delta_{short}"]
        refuted_provenance.extend([
            typed_handoff(source, "delta_corrected_implicit_water_interaction_energy_eV", "competitive_binding", f"{short}_interaction_eV", refuted_params),
            typed_handoff(source, "total_conservative_half_width_eV", "competitive_binding", f"{short}_interaction_half_width_eV", refuted_params),
        ])
    record, item, path = run_and_retain(
        "refuted_declared_correction",
        "competitive_binding",
        refuted_params,
        role="negative_control",
        application_relevance=(
            "the +0.35 eV correction this study previously declared, re-run against the "
            "measured calibration band and expected to be contradicted"
        ),
        timeout=timeout,
        handoff_provenance=refuted_provenance,
    )
    _require(record, "contradicted", "refuted_declared_correction")
    evidence.append(item)
    records["refuted_declared_correction"], paths["refuted_declared_correction"] = record, path

    solution, item, path = run_and_retain(
        "solution_10mM_NaCl",
        "solution_chemistry",
        dict(SOLUTION_PARAMS),
        role="decision_path",
        application_relevance="10 mM NaCl assay conductivity and Debye screening length",
        timeout=timeout,
    )
    _require(solution, "supported", "solution chemistry")
    evidence.append(item)
    records["solution"], paths["solution"] = solution, path

    transduction_common = {
        "debye_length_nm": observable(solution, "debye_length_nm", "nm"),
        **TRANSDUCTION_CONSTANTS,
    }
    for label, binding_key in (
        ("blank_transduction", "blank_binding"),
        ("target_transduction", "target_binding"),
    ):
        binding = records[binding_key]
        params = dict(
            transduction_common,
            pfoa_fractional_site_occupancy=observable(
                binding, "pfoa_fractional_site_occupancy", "-"
            ),
            occupancy_half_width=observable(binding, "pfoa_occupancy_half_width", "-"),
            # The corner interval on a [0, 1] bounded exponential is asymmetric. Passing
            # only the half-width let `chemfet_transduction` rebuild it symmetrically, and
            # [1.9e-12, 0.99999945] became [0, 0.5376]: the upper corner halved and the
            # lower one replaced by an exact zero no engine ever produced. Both corners are
            # now handed off, typed, so the asymmetry survives.
            occupancy_interval_low=observable(binding, "pfoa_occupancy_interval_low", "-"),
            occupancy_interval_high=observable(binding, "pfoa_occupancy_interval_high", "-"),
        )
        provenance = [
            typed_handoff(binding, "pfoa_fractional_site_occupancy", "chemfet_transduction", "pfoa_fractional_site_occupancy", params),
            typed_handoff(binding, "pfoa_occupancy_half_width", "chemfet_transduction", "occupancy_half_width", params),
            typed_handoff(binding, "pfoa_occupancy_interval_low", "chemfet_transduction", "occupancy_interval_low", params),
            typed_handoff(binding, "pfoa_occupancy_interval_high", "chemfet_transduction", "occupancy_interval_high", params),
            typed_handoff(solution, "debye_length_nm", "chemfet_transduction", "debye_length_nm", params),
        ]
        record, item, path = run_and_retain(
            label,
            "chemfet_transduction",
            params,
            role="decision_path",
            application_relevance=(
                "Debye-screened guanidinium-bound PFOA charge converted into a nominal interface-potential shift"
            ),
            timeout=timeout,
            handoff_provenance=provenance,
        )
        _require(record, "supported", label)
        evidence.append(item)
        records[label], paths[label] = record, path

    moscap_constants = dict(MOSCAP_CONSTANTS)
    moscap_requests = derive_moscap_requests(
        records["blank_transduction"], records["target_transduction"], moscap_constants
    )
    for label, params in moscap_requests.items():
        record, item, path = run_and_retain(
            label,
            "devsim_moscap",
            params,
            role="decision_path",
            application_relevance=(
                "DEVSIM solution of the blank or PFOA-shifted ultrathin-oxide electrode electrostatics"
            ),
            timeout=timeout,
        )
        _require(record, "supported", label)
        evidence.append(item)
        records[label], paths[label] = record, path

    _, moscap_adapter_evidence, _ = _write_adapter(
        "binding_charge_to_moscap",
        adapter_id="binding_charge_to_moscap.v1",
        sources={
            "blank_transduction": (paths["blank_transduction"], records["blank_transduction"]),
            "target_transduction": (paths["target_transduction"], records["target_transduction"]),
        },
        targets={
            "blank_moscap": (paths["blank_moscap"], records["blank_moscap"]),
            "target_moscap": (paths["target_moscap"], records["target_moscap"]),
        },
        constants=moscap_constants,
        equations=[
            "V_gate,blank = V_base + DeltaV_binding,blank",
            "V_gate,target = V_base + DeltaV_binding,target",
        ],
        assumptions=[
            "the chemfet effective-gate-shift sign convention is used directly by the MOS electrostatic surrogate",
            "the surface-tethered receptor layer is represented as an effective boundary-potential shift",
        ],
    )

    eis_constants = dict(EIS_CONSTANTS)
    # ------------------------------------------------------------- can a readout exist?
    #
    # `derive_eis_requests` refuses to derive a spectrum pair whose target Rct is within
    # 1 % of the blank's: a degenerate spectrum is not a design. With the common
    # non-electronic correction CALIBRATED rather than declared, that is exactly what this
    # receptor now produces, and the adapter raising is the correct answer rather than an
    # obstacle. Asking it first, in its own arithmetic, lets the study record WHY it is
    # abstaining instead of dying inside a handoff.
    requirement = _receptor_requirement(
        threshold=SIGNAL_THRESHOLD,
        blank_rct=(_secondary(records["blank_moscap"], "thermal_voltage")
                   / (eis_constants["redox_electron_count"]
                      * eis_constants["blank_exchange_current_density_A_per_cm2"]
                      * eis_constants["electrode_area_cm2"])),
        series_resistance=(eis_constants["electrode_spacing_m"]
                           / (observable(solution, "conductivity", "S/m")
                              * eis_constants["electrode_area_cm2"] * 1.0e-4)),
        thermal_voltage=_secondary(records["blank_moscap"], "thermal_voltage"),
        alpha=eis_constants["barrier_transfer_coefficient"],
        blank_apparent_capacitance_F_per_cm2=_secondary(
            records["blank_moscap"], "apparent_capacitance"),
        oxide_thickness_nm=moscap_constants["oxide_thickness_nm"],
        oxide_relative_permittivity=moscap_constants["oxide_relative_permittivity"],
        receptor_density_per_nm2=transduction_common["receptor_density_per_nm2"],
        effective_bound_charge_e=transduction_common["effective_bound_charge_e"],
        screening_factor=_secondary(records["target_transduction"], "debye_screening_factor"),
        interfacial_capacitance_F_per_m2=transduction_common["interfacial_capacitance_F_per_m2"],
        pfoa_concentration_M=TARGET_PFOA_CONCENTRATION_M,
        correction_eV=CALIBRATED_CORRECTION_EV,
        temperature_K=ASSAY_TEMPERATURE_K,
    )
    modelled_occupancy = observable(
        records["target_binding"], "pfoa_fractional_site_occupancy", "-")
    modelled_ka = modelled_occupancy / (
        (1.0 - modelled_occupancy) * TARGET_PFOA_CONCENTRATION_M)
    requirement["modelled_guanidinium"] = {
        "pfoa_association_constant_M_inverse": modelled_ka,
        "delta_corrected_interaction_energy_eV": binding_common["pfoa_interaction_eV"],
        "occupancy": modelled_occupancy,
        "log10_occupancy": math.log10(modelled_occupancy),
        "shortfall_decades": math.log10(
            requirement["required_pfoa_association_constant_M_inverse"] / modelled_ka),
    }

    delta_psi = abs(observable(records["target_moscap"], "surface_potential", "V")
                    - observable(records["blank_moscap"], "surface_potential", "V"))
    achieved_rct_ratio = math.exp(
        eis_constants["barrier_transfer_coefficient"] * delta_psi
        / _secondary(records["blank_moscap"], "thermal_voltage"))
    requirement["achieved_Rct_ratio"] = achieved_rct_ratio
    requirement["achieved_surface_potential_change_V"] = delta_psi
    # The adapter's own refusal condition, asked before the adapter is called.
    readout_arm_exists = achieved_rct_ratio > DEGENERATE_SPECTRUM_RCT_RATIO_FLOOR

    if not readout_arm_exists:
        return _abstain_with_conditional_design(
            evidence=evidence,
            records=records,
            paths=paths,
            solution=solution,
            moscap_constants=moscap_constants,
            eis_constants=eis_constants,
            transduction_common=transduction_common,
            binding_common=binding_common,
            requirement=requirement,
            moscap_adapter_evidence=moscap_adapter_evidence,
        )

    eis_requests = derive_eis_requests(
        solution, records["blank_moscap"], records["target_moscap"], eis_constants
    )
    for label, params in eis_requests.items():
        negative = label == "phase_scrambled_negative"
        record, item, path = run_and_retain(
            label,
            "pyimpspec_eis",
            params,
            role="negative_control" if negative else "decision_path",
            application_relevance=(
                "phase-scrambled causality control for the PFOA-derived target spectrum"
                if negative
                else "Randles spectrum whose Rs, Rct, and CPE magnitude are derived from electrolyte and DEVSIM outputs"
            ),
            timeout=timeout,
        )
        _require(record, "contradicted" if negative else "supported", label)
        evidence.append(item)
        records[label], paths[label] = record, path

    _, eis_adapter_evidence, _ = _write_adapter(
        "device_electrostatics_to_randles",
        adapter_id="device_electrostatics_to_randles.v1",
        sources={
            "solution": (paths["solution"], solution),
            "blank_moscap": (paths["blank_moscap"], records["blank_moscap"]),
            "target_moscap": (paths["target_moscap"], records["target_moscap"]),
        },
        targets={
            "blank_eis": (paths["blank_eis"], records["blank_eis"]),
            "target_eis": (paths["target_eis"], records["target_eis"]),
            "phase_scrambled_negative": (
                paths["phase_scrambled_negative"], records["phase_scrambled_negative"]
            ),
        },
        constants=eis_constants,
        equations=[
            "Rs = electrode_spacing/(electrolyte_conductivity*electrode_area)",
            "Rct_blank = V_T/(n*j0_blank*electrode_area)",
            "Rct_target = Rct_blank*exp(alpha*abs(psi_target-psi_blank)/V_T)",
            "Q_CPE = DEVSIM_apparent_capacitance_per_area*electrode_area",
        ],
        assumptions=[
            "PFOA neutralisation of a positive guanidinium site raises the barrier seen by an anionic ferri/ferrocyanide reporter",
            "the DEVSIM surface-potential displacement is used as a Frumkin/Butler-Volmer barrier proxy",
            "the reported CPE magnitude inherits the DEVSIM differential-capacitance scale",
        ],
    )

    blank_binding = records["blank_binding"]
    target_binding = records["target_binding"]
    blank_transduction = records["blank_transduction"]
    target_transduction = records["target_transduction"]
    blank_moscap = records["blank_moscap"]
    target_moscap = records["target_moscap"]
    blank_eis = records["blank_eis"]
    target_eis = records["target_eis"]
    blank_z = observable(blank_eis, "low_frequency_real_impedance_ohm", "ohm")
    target_z = observable(target_eis, "low_frequency_real_impedance_ohm", "ohm")
    relative_signal = (target_z - blank_z) / blank_z

    target_occ = observable(target_binding, "pfoa_fractional_site_occupancy", "-")
    blank_occ = observable(blank_binding, "pfoa_fractional_site_occupancy", "-")
    target_shift = observable(target_transduction, "effective_gate_voltage_shift_V", "V")
    blank_shift = observable(blank_transduction, "effective_gate_voltage_shift_V", "V")
    blank_psi = observable(blank_moscap, "surface_potential", "V")
    target_psi = observable(target_moscap, "surface_potential", "V")
    target_eis_params = target_eis["request"]["params"]
    blank_eis_params = blank_eis["request"]["params"]

    # ------------------------------------------------------------------ what this now is
    #
    # Until the common correction was calibrated, this study read the 10 % contrast
    # threshold as a selection criterion and passed it with 49.2 %. That number was made by
    # a DECLARED +0.35 eV correction which credited ONE hydrated guanidinium ion with
    # Ka = 3.9e6 M^-1 for acetate against a measured 0.37 -- within a factor of 4.4 of
    # GC5A-6C, a pentaguanidinium calixarene that threads PFOA's fluorous tail through a
    # hydrophobic cavity (Ka = 1.7e7 M^-1, Zheng et al. 2019). With the correction
    # calibrated the same electrode gives an occupancy near 1e-8 and a contrast near zero,
    # so the threshold is no longer something this receptor passes.
    #
    # It is still something a RECEPTOR can be required to pass, and that requirement is
    # closed-form in the quantities already computed here, so it is inverted rather than
    # dropped. The product of this study changes from "a guanidinium electrode detects
    # 500 nM PFOA" to "this electrode, electrolyte and readout are selected, CONDITIONAL on
    # a receptor of at least the stated affinity -- which the modelled guanidinium is not".
    # `sweat_chloride_sensor` reached the same shape for the same reason and says so in its
    # own docstring: the product is a receptor specification, not a device.
    modelled_clears_the_requirement = relative_signal > SIGNAL_THRESHOLD
    if modelled_clears_the_requirement != (target_occ >= requirement["required_occupancy"]):
        # The two statements are computed from opposite ends of the same chain -- one from
        # the pyimpspec spectra, one from the inverted analytic requirement -- so they must
        # agree. If they do not, the inversion does not describe the pipeline and the
        # specification would be fiction.
        raise RuntimeError(
            "the analytic receptor requirement disagrees with the simulated contrast: "
            f"relative_signal={relative_signal!r} against threshold {SIGNAL_THRESHOLD}, "
            f"occupancy={target_occ!r} against required "
            f"{requirement['required_occupancy']!r}"
        )

    decision = {
        "schema": "physroute.electrochemical_sensor_codesign.v2",
        "decision_status": "design_selected",
        "validation_status": "in_silico_candidate_for_wet_lab",
        "selected_design": {
            "label": (
                "2 nm SiO2/p-Si electrode / 10 mM NaCl / ferri-ferrocyanide EIS readout, "
                "selected CONDITIONAL on a receptor with Ka >= "
                f"{requirement['required_pfoa_association_constant_M_inverse']:.3g} M^-1 "
                "for PFOA at 500 nM. The modelled guanidinium monolayer is NOT that "
                "receptor and misses the requirement by "
                f"{requirement['modelled_guanidinium']['shortfall_decades']:.1f} decades"
            ),
            # -------------------------------------------------- what this study now sells
            #
            # The previous label was "500 nM PFOA / guanidinium-terminated 2 nm SiO2/p-Si
            # electrode / 10 mM NaCl / ferri-ferrocyanide EIS" and it was sold on a 49.2 %
            # impedance contrast. That contrast was manufactured by a DECLARED +0.35 eV
            # non-electronic correction. Calibrated against the measurement this lane
            # already cited -- Springs & Haake, JACS 99 (1977) 3135, Ka = 0.37 M^-1 for the
            # same guanidinium/acetate pair -- the correction is +0.732 eV and the contrast
            # collapses to round-off. The electrode, the electrolyte and the readout are
            # unchanged and still selected; the RECEPTOR is not, and what replaces it is
            # the affinity a receptor would need.
            "receptor_requirement": requirement,
            "calibration_of_the_common_correction": {
                "correction_eV": CALIBRATED_CORRECTION_EV,
                "half_width_eV": CALIBRATED_HALF_WIDTH_EV,
                "anchor": CALIBRATION["anchor"],
                "half_width_decomposition": CALIBRATION["half_width_decomposition"],
                "pre_organisation_bracket": CALIBRATION["pre_organisation_bracket"],
                "pre_organisation_note": CALIBRATION["pre_organisation_note"],
                "not_covered": CALIBRATION["not_covered"],
            },
            "analyte": {
                "name": "perfluorooctanoate (PFOA)",
                "formula_basis": "C8 perfluorocarboxylate anion",
                "target_concentration_M": TARGET_PFOA_CONCENTRATION_M,
                "target_concentration_ug_per_L": 207.035,
                "blank_model_concentration_M": 1.0e-18,
                "assay_scope": "proof-of-concept low-interferent water matrix",
            },
            "recognition_chemistry": {
                "surface": "guanidinium-terminated silane layer on ultrathin SiO2/p-Si",
                "molecular_proxy": "guanidinium/PFOA carboxylate ion pair",
                "binding_mode": (
                    "bidentate charge-assisted N-H...O carboxylate recognition with the "
                    "perfluoroalkyl tail directed away from the surface"
                ),
                "receptor_density_per_nm2": 0.50,
                "nominal_blank_pfoa_site_occupancy": blank_occ,
                "nominal_target_pfoa_site_occupancy": target_occ,
                "target_occupancy_model_interval": _uncertainty(target_binding),
                "trace_pfba_concentration_M": PFBA_CONCENTRATION_M,
                "trace_acetate_concentration_M": ACETATE_CONCENTRATION_M,
            },
            "electrolyte": {
                "supporting_electrolyte": "10 mM NaCl at 298.15 K",
                "predicted_debye_length_nm": observable(solution, "debye_length_nm", "nm"),
                "predicted_conductivity_S_per_m": observable(solution, "conductivity", "S/m"),
                "redox_reporter": "ferri/ferrocyanide, treated as a dilute reporter outside the single-salt pyEQL model",
            },
            "electrostatic_device": {
                "substrate": "p-Si, acceptor density 1e16 cm^-3",
                "oxide_thickness_nm": 2.0,
                "oxide_relative_permittivity": 3.9,
                "base_gate_voltage_V": moscap_constants["base_gate_voltage_V"],
                "blank_effective_gate_shift_V": blank_shift,
                "target_effective_gate_shift_V": target_shift,
                "target_gate_shift_model_interval": _uncertainty(target_transduction),
                "blank_surface_potential_V": blank_psi,
                "target_surface_potential_V": target_psi,
                "surface_potential_change_V": target_psi - blank_psi,
                "blank_gate_charge_C_per_cm2": observable(
                    blank_moscap, "gate_charge_C_per_cm2", "C/cm^2"
                ),
                "target_gate_charge_C_per_cm2": observable(
                    target_moscap, "gate_charge_C_per_cm2", "C/cm^2"
                ),
            },
            "eis_readout": {
                "electrode_area_cm2": eis_constants["electrode_area_cm2"],
                "electrode_spacing_mm": 1000.0 * eis_constants["electrode_spacing_m"],
                "frequency_min_Hz": target_eis_params["frequency_min_Hz"],
                "frequency_max_Hz": target_eis_params["frequency_max_Hz"],
                "points_per_decade": target_eis_params["points_per_decade"],
                "derived_series_resistance_ohm": target_eis_params["series_resistance_ohm"],
                "derived_blank_Rct_ohm": blank_eis_params["charge_transfer_resistance_ohm"],
                "derived_target_Rct_ohm": target_eis_params["charge_transfer_resistance_ohm"],
                "derived_blank_CPE_magnitude_F": blank_eis_params["double_layer_capacitance_F"],
                "derived_target_CPE_magnitude_F": target_eis_params["double_layer_capacitance_F"],
                "blank_low_frequency_real_impedance_ohm": blank_z,
                "target_low_frequency_real_impedance_ohm": target_z,
                "target_minus_blank_impedance_ohm": target_z - blank_z,
                "relative_impedance_increase": relative_signal,
                "target_characteristic_frequency_Hz": _secondary(
                    target_eis, "characteristic_frequency"
                ),
                "target_KK_worst_relative_residual_percent": _secondary(
                    target_eis, "kk_worst_relative_residual"
                ),
            },
        },
        "selection_objective": {
            "used_evidence_roles": ["decision_path"],
            "excluded_evidence_roles": ["negative_control"],
            "used_candidates": [
                item["candidate"] for item in evidence if item["role"] == "decision_path"
            ],
            "rule": (
                "select the electrode, electrolyte and readout stack only if every "
                "molecular, solution, electrostatic and causal-EIS stage is supported and "
                "target occupancy and surface potential exceed blank; then INVERT the "
                "10 percent low-frequency impedance threshold into the receptor affinity "
                "that would meet it, and report whether the modelled receptor meets it. "
                "The threshold is no longer a pass/fail on the modelled receptor because "
                "the modelled receptor fails it by nine decades once the common "
                "non-electronic correction is calibrated rather than declared; withholding "
                "the receptor claim and publishing the requirement is what the evidence "
                "supports."
            ),
            "changed_from_the_previously_certified_decision": (
                "SELECTION CHANGED. The previously certified record selected a "
                "guanidinium-terminated electrode at 500 nM PFOA on a derived 49.2 percent "
                "impedance increase. With the common non-electronic correction calibrated "
                "against Springs & Haake (JACS 99 (1977) 3135) instead of declared at "
                "+0.35 eV, the same pipeline gives an occupancy near 1e-8 and a contrast "
                "near zero. The receptor claim is withdrawn. What is selected now is the "
                "readout stack plus a receptor specification."
            ),
        },
        "engine_evidence": evidence,
        "adapter_evidence": [moscap_adapter_evidence, eis_adapter_evidence],
        "handoff_chain": [
            "UMA-relaxed molecular geometry -> xTB/ALPB-water geometry artifact",
            "xTB geometry -> two-basis PySCF counterpoise artifact validation",
            "typed xTB/PySCF energies -> delta-corrected conditional binding inputs",
            "typed competitive occupancy plus pyEQL Debye length -> bound-charge gate shift",
            "content-addressed binding_charge_to_moscap.v1 -> DEVSIM blank/target requests",
            "content-addressed device_electrostatics_to_randles.v1 -> pyimpspec blank/target requests",
        ],
        "candidate_results": {
            "molecular_recognition": {
                short: {
                    "uma": _summary(records[f"uma_{short}"]),
                    "xtb": _summary(
                        records[f"xtb_{short}"],
                        ("gas_phase_frozen_fragment_interaction_energy_eV",),
                    ),
                    "pyscf": _summary(
                        records[f"dft_{short}"], ("basis_refinement_half_width_eV",)
                    ),
                    "delta": _summary(
                        records[f"delta_{short}"], ("total_conservative_half_width_eV",)
                    ),
                }
                for short, _ in ANALYTES.values()
            },
            "binding": {
                "blank": _summary(blank_binding, ("pfoa_occupancy_half_width",)),
                "target": _summary(target_binding, ("pfoa_occupancy_half_width",)),
            },
            "solution": _summary(solution, ("conductivity",)),
            "transduction": {
                "blank": _summary(blank_transduction, ("effective_gate_shift_half_width_V",)),
                "target": _summary(target_transduction, ("effective_gate_shift_half_width_V",)),
            },
            "device": {
                "blank": _summary(blank_moscap, ("surface_potential", "apparent_capacitance")),
                "target": _summary(target_moscap, ("surface_potential", "apparent_capacitance")),
            },
            "eis": {
                "blank": _summary(blank_eis, ("characteristic_frequency", "kk_worst_relative_residual")),
                "target": _summary(target_eis, ("characteristic_frequency", "kk_worst_relative_residual")),
                "phase_scrambled_negative": _summary(
                    records["phase_scrambled_negative"],
                    ("characteristic_frequency", "kk_worst_relative_residual"),
                ),
            },
        },
        "uncertainty_policy": {
            "decision": "proceed_with_nominal_positive_codesign",
            "rationale": (
                "The molecular and transduction intervals are model-discrepancy envelopes, "
                "not evidence that the nominal chain is impossible. They are carried into "
                "wet-lab priorities and do not automatically convert this in-silico design "
                "into an abstention."
            ),
        },
        "risk_flags": [
            "the guanidinium molecular calculation is a finite free ion-pair proxy and does not explicitly model silane tethering, surface packing, counterions, or explicit hydration",
            "THE RECEPTOR CLAIM IS WITHDRAWN. A monovalent guanidinium does not bind PFOA at 500 nM: the calibrated chain gives an occupancy near 1e-8 and an impedance contrast of order 1e-8, against the 10 percent this readout needs. The previously certified 49.2 percent rested on a declared +0.35 eV correction that credited one hydrated guanidinium ion with Ka = 3.9e6 M^-1 for acetate against a measured 0.37",
            "the common non-electronic correction is now calibrated against a SOLUTION-PHASE bimolecular association (Springs & Haake 1977), but this receptor is surface-tethered and does not pay the same translational entropy; the residual is known in sign -- immobilisation strengthens surface binding -- so the required affinity here is a conservative requirement and the modelled occupancy a lower bound. Its size is not established",
            "the receptor requirement is a LOWER BOUND twice over: the MOS divider is taken at its ideal series value and the low-frequency impedance drops the Warburg term",
            "differential_correction_half_width_eV remains caller-declared; every member of the calibration set is acetate, so the set calibrates only the common term",
            "the positive nominal design assumes a low-interferent assay matrix; acetate-rich or natural-water matrices can outcompete PFOA and require wet-lab challenge tests",
            "solution_chemistry models 10 mM NaCl as a single strong electrolyte and omits the dilute ferri/ferrocyanide reporter, Stern layer, and specific adsorption",
            "DEVSIM is a MOS electrostatic surrogate; the binding-potential boundary condition and the surface-potential-to-Rct Frumkin adapter require calibration on the fabricated electrode",
            "pyimpspec verifies passivity and causality of the derived circuit spectrum but does not prove that a unique Randles mechanism describes a real electrode",
            "the predicted impedance contrast is a nominal in-silico value without an experimental noise floor, drift model, fouling model, or response-time estimate",
        ],
        "wet_lab_validation": [
            "fabricate guanidinium-terminated 2 nm SiO2/p-Si electrodes and quantify receptor density by XPS or an independent surface assay",
            "measure blank and 500 nM PFOA EIS in 10 mM NaCl with a dilute ferri/ferrocyanide reporter over 0.1 Hz to 100 kHz",
            "challenge the same devices with PFBA, acetate, sulfate, natural organic matter, and mixed-ion water while holding conductivity fixed",
            "fit blank and target spectra without fixing Rct, compare the measured change with the predicted direction and order of magnitude, and recalibrate the model-form adapter",
            "repeat across electrode lots and PFOA concentrations to establish limit of detection, drift, response time, and false-positive rate",
        ],
    }
    decision["decision_sha256"] = digest(
        {key: value for key, value in decision.items() if key != "decision_sha256"}
    )
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "decision.json").write_bytes(stable_bytes(decision))
    write_manifest()
    return decision


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    args = parser.parse_args()
    try:
        decision = build_study(args.timeout)
    except AdapterError as exc:
        raise SystemExit(f"model-form handoff failed closed: {exc}") from exc
    if "conditional_design" in decision:
        design = decision["conditional_design"]
        requirement = design["receptor_requirement"]
        summary = {
            "conditional_design": design["label"],
            "withheld_claim": decision["abstention"]["withheld_claim"],
            "modelled_occupancy": requirement["modelled_guanidinium"]["occupancy"],
            "modelled_Ka_M_inverse":
                requirement["modelled_guanidinium"]["pfoa_association_constant_M_inverse"],
            "required_Ka_M_inverse":
                requirement["required_pfoa_association_constant_M_inverse"],
            "shortfall_decades": requirement["modelled_guanidinium"]["shortfall_decades"],
            "achieved_Rct_ratio": requirement["achieved_Rct_ratio"],
        }
    else:
        design = decision["selected_design"]
        summary = {
            "selected_design": design["label"],
            "target_occupancy":
                design["recognition_chemistry"]["nominal_target_pfoa_site_occupancy"],
            "surface_potential_change_V":
                design["electrostatic_device"]["surface_potential_change_V"],
            "relative_impedance_increase":
                design["eis_readout"]["relative_impedance_increase"],
        }
    print(json.dumps({
        "study": decision["schema"],
        "decision_status": decision["decision_status"],
        **summary,
        "engines": sorted({item["engine"] for item in decision["engine_evidence"]}),
        "record_count": len(decision["engine_evidence"]),
        "decision_sha256": decision["decision_sha256"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
