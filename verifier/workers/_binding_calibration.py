"""The common non-electronic correction, calibrated against measured association constants.

WHAT THIS FIXES
---------------
`binding_delta` produces an interaction energy and says in its own output that it "cannot
be exponentiated into Kd without an explicit thermodynamic model".
`competitive_binding` exponentiates it anyway, with one scalar --
`common_non_electronic_correction_eV` -- standing in for the entire missing model: the
bimolecular standard-state and association entropy, solvent reorganisation on association,
and (for the surface studies) immobilisation.

That scalar was DECLARED. At +0.35 eV the chain returns Ka = 3.87e6 M^-1 for
guanidinium/acetate against a measured 0.37 M^-1 -- 7.0 decades, 0.415 eV of over-binding.
`binding_delta`'s own exclusion list admitted it: "The model-discrepancy allowance is
caller-declared rather than calibrated to PFAS/receptor measurements." Three studies
declared three different pairs of numbers for one physical quantity (0.35/0.35, 0.35/0.15,
0.25/0.15), which is what a declared constant always eventually does.

This module MEASURES it, in the style of `uma_surface.EXPERIMENTAL_EADS`: every entry
carries a citation and an honest width, and the published half-width is the SPREAD OF THE
SET, not a number someone chose.

THE MEASUREMENT
---------------
Springs & Haake, J. Am. Chem. Soc. 99 (1977) 3135, measured Ka = 0.37 M^-1 for
guanidinium/acetate -- the same host and the same guest this chain is pointed at. That
citation was already sitting in a comment in `competitive_binding.py` and in
`openmm_solvation.py`; it had never been made load-bearing.

WHAT THE CITATION DOES NOT SAY, AND WHY THAT IS CARRIED RATHER THAN GUESSED
--------------------------------------------------------------------------
The lane's citation records the value and nothing else: no ionic strength, no temperature,
no method. A Ka measured at 1 M supporting electrolyte is not the same number as one
extrapolated to infinite dilution, and for a 1+/1- pair forming a neutral complex the two
differ by 1/gamma_pm^2. Rather than pick a convention, both are carried:

    K_thermodynamic = K_stoichiometric / gamma_pm^2      (gamma_neutral ~ 1)

    I -> 0        gamma_pm = 1.000   K = 0.37    dG = +0.0255 eV
    I = 1.0 M     gamma_pm = 0.556   K = 1.195   dG = -0.0046 eV
                  (Guntelberg, log gamma = -0.509 sqrt(I)/(1+sqrt(I)); the measured
                   gamma_pm of 1:1 electrolytes at I = 1 m is 0.60-0.66, so this end of
                   the bracket is if anything slightly beyond the real one)

so dG_exp is bracketed, not asserted: [-0.0046, +0.0255] eV, a +-0.015 eV width.

That is the honest size of the ionic-strength question, and it is worth stating plainly
because it is 27x SMALLER than the 0.415 eV error it was raised against. The temperature
is likewise unrecorded; 298.15 K is assumed, and for an association this weak
(|dH| <~ 4 kJ/mol) a +-5 K error is under 0.001 eV. Neither ambiguity is why the chain was
wrong. NOT VERIFIED against the paper: this lane has no network access, and both
conditions are therefore carried as a width instead of a number.

THE SET, AND WHY IT IS A SUBSTITUTION SERIES
--------------------------------------------
One measurement calibrates a central value and no spread. The set is therefore the
alkylguanidinium substitution series against acetate -- guanidinium, methylguanidinium,
N,N'-dimethylguanidinium, 1,1,3,3-tetramethylguanidinium, butylguanidinium (the arginine
side-chain analogue). Experiment says these are INDISTINGUISHABLE: alkylation of a
guanidinium does not measurably change an aqueous carboxylate association free energy that
is already within kT of zero, and every member sits inside the 0.2-0.6 M^-1 band that
Springs & Haake's series established for guanidinium and ammonium cations with oxyanions.

So each member gets the SAME measured dG band, and the spread of the implied corrections is
not experimental scatter -- it is THIS CHAIN'S OWN disagreement across five hosts that
experiment cannot tell apart. That is precisely the model-form error the correction is
supposed to absorb, and it is measurable only here, at engine level, because it is a
property of the engine and not of any study.

    implied correction_i = dG_exp - E_int,i

    published centre     = midpoint of the union of the per-member bands
    published half-width = half the width of that union

Of the resulting +-0.0790 eV, 0.0639 eV is the chain's host-to-host spread and 0.0151 eV
is the ionic-strength convention. The model, not the measurement, owns 81 % of it.

WHAT THE SET DOES NOT COVER, STATED BEFORE IT IS USED
-----------------------------------------------------
1. SOLUTION STANDARD STATE. Springs & Haake measured a free bimolecular association. Two
   of the three consuming studies use a SURFACE-TETHERED receptor, which does not pay the
   full translational entropy an encounter in bulk pays. The residual is known in SIGN --
   immobilisation makes surface binding stronger, so a solution-calibrated correction is an
   UPPER bound on the correction and therefore a LOWER bound on occupancy -- and unknown in
   size. It is not in this half-width. The pre-organisation bracket below is what bounds it.
2. ONE GUEST. Every member is acetate. The set therefore calibrates the COMMON correction
   and says nothing about `differential_correction_half_width_eV`, which stays declared.
3. NO MULTIVALENCY, NO HYDROPHOBIC BURIAL. See PRE_ORGANISATION_BRACKET.
4. THREE PAIRS THE CHAIN REFUSED. Phenylguanidinium, methylammonium and acetamidinium with
   acetate all relaxed to a PROTON-TRANSFERRED structure under GFN2-xTB/ALPB (minimum
   interfragment distance 1.04-1.08 A against 1.63-1.67 A for every member of the set), so
   the "frozen-fragment interaction energy" was no longer that of the declared ion pair. In
   all three cases `pyscf_complex`'s own basis-refinement gate failed on the resulting
   +2.1 to +2.7 eV STO-3G -> def2-SVP shift and returned `inconclusive`. They are excluded
   because the chain refused them, not because they were inconvenient; the refusal is
   recorded in REFUSED_BY_THE_CHAIN so it cannot be quietly dropped.
"""

from __future__ import annotations

import math
import json
from pathlib import Path

K_B_EV_PER_K = 8.617333262145e-5

# ---------------------------------------------------------------- the measurement

CALIBRATION_TEMPERATURE_K = 298.15

# The measured association constant, and the ONLY experimental number this calibration is
# fitted to.  key -> (Ka_M_inverse, provenance)
MEASURED_ASSOCIATION_CONSTANT = {
    "guanidinium/acetate": (
        0.37,
        "Springs & Haake, J. Am. Chem. Soc. 99 (1977) 3135: Ka = 0.37 M^-1 for the "
        "guanidinium/acetate 1:1 association in water -- the same host-guest pair this "
        "chain models. Assumed 298.15 K. The lane's citation records NO ionic strength, "
        "NO temperature and NO method, and this lane has no network access to recover "
        "them, so both the I -> 0 and the I = 1.0 M reading are carried as a width by "
        "`experimental_free_energy_band_eV` rather than one being chosen. UNVERIFIED "
        "against the paper itself; verified only as the value this lane already cited, in "
        "workers/competitive_binding.py and workers/openmm_solvation.py."),
}

# The band every member of the substitution series shares, and the justification for
# sharing it.
SUBSTITUTION_SERIES_BAND_M_INVERSE = (0.2, 0.6)
SUBSTITUTION_SERIES_BASIS = (
    "Springs & Haake's series is titled for the association of guanidinium AND ammonium "
    "cations with oxyanions, and its result is that these associations are all weak: a "
    "monovalent guanidinium or ammonium cation and a monocarboxylate in water associate "
    "with Ka of order 0.2-0.6 M^-1, i.e. |dG| < kT. Alkyl substitution on the guanidinium "
    "does not measurably move a number that is already within kT of zero -- which is why "
    "an arginine/aspartate salt bridge costs nothing in bulk water. Every member of the "
    "set below is therefore assigned the SAME measured band, and the spread of the implied "
    "corrections is the chain's own host-to-host error rather than experimental scatter. "
    "The per-host constants of the 1977 series could not be transcribed individually "
    "without network access, so they are NOT claimed; the band is.")

# --------------------------------------------------------- the computed side of the set

# receptor_code -> (name, delta_corrected_interaction_eV, xtb_pose_half_eV,
#                   dft_basis_half_eV, min_interfragment_distance_A, provenance)
#
# Every value is `uma_complex -> xtb_complex -> pyscf_complex` on the SAME recipe the three
# consuming studies use (pose 0, fmax 0.08 eV/A, HF, STO-3G -> def2-SVP, grid 1), reduced
# by `binding_delta`'s identity E = E_xTB,aq + (E_DFT,gas - E_xTB,gas).  Regenerate with
#     lane_python tools/binding_calibration_run.py --receptor N --analyte 2 --pose 0
# which leaves the full three-stage record, with request and result hashes, in
# runs/binding_calibration/.  The guanidinium row is byte-identical to the value in the
# shipped record studies/electrochemical_sensor_codesign/outputs/records/
# binding_delta_acetate__5d22e97fb671dbaa.json, which is what pins the identity above.
CALIBRATION_SET = {
    0: ("guanidinium", -0.7396934058179117, 0.009131496042130038,
        0.08742188332988698, 1.666233390573372,
        "runs/binding_calibration/r0_a2_p0.json; xtb result_sha256 "
        "1cea967fc3f8bfbf..., dft 7fd97c48e478c039...; the delta-corrected value "
        "reproduces the shipped record binding_delta_acetate__5d22e97fb671dbaa.json "
        "to all 16 digits"),
    1: ("methylguanidinium", -0.7851958509604202, 0.010536605890308692,
        0.09558546368709431, 1.6502214076146686,
        "runs/binding_calibration/r1_a2_p0.json; xtb 62699202fc945da3..., "
        "dft de9e9a25caeba2f1..."),
    38: ("N,N'-dimethylguanidinium", -0.6574199317680929, 0.006330740932014578,
         0.08259562967330458, 1.698986369171965,
         "runs/binding_calibration/r38_a2_p0.json; xtb 53fc2f3e79aecdae..., "
         "dft 055aa4dbfa968fee..."),
    37: ("1,1,3,3-tetramethylguanidinium", -0.6926261568011647, 0.012335273424241677,
         0.13285542718507992, 1.6259039717641415,
         "runs/binding_calibration/r37_a2_p0.json; xtb 4a3008ac1fae34d9..., "
         "dft 601c4dbadad7b8f3..."),
    40: ("butylguanidinium", -0.7168386327163381, 0.008209858473378517,
         0.041537795841624536, 1.7263846417737736,
         "runs/binding_calibration/r40_a2_p0.json; xtb 849572354a0776c6..., "
         "dft f5f3a22ba98f9855..."),
}

# Kept because the exclusion is evidence, not housekeeping. receptor_code ->
# (name, min_interfragment_distance_A, basis_ladder_shift_eV, reason)
REFUSED_BY_THE_CHAIN = {
    2: ("phenylguanidinium", 1.0809611654807707, 2.090237,
        "GFN2-xTB/ALPB relaxed the ion pair to a proton-transferred structure; "
        "pyscf_complex failed basis_refinement_is_stable_enough_for_delta_correction"),
    3: ("methylammonium", 1.049049168382593, 2.734381,
        "same proton transfer; same failed gate. Note this is the ammonium arm of the "
        "1977 series, so the chain refuses the very comparison that would have widened "
        "the set beyond guanidinium"),
    32: ("acetamidinium", 1.036406333019709, 2.538049,
         "same proton transfer; same failed gate"),
}

# Two independent measured affinities for the SAME analyte class, used only as a bracket
# and never fitted. They bound what pre-organisation and hydrophobic burial can buy, which
# is the term the calibration above deliberately does not contain.
PRE_ORGANISATION_BRACKET = {
    "GC5A-6C/PFOA": (
        1.7e7, 0.3e7,
        "Zheng et al., Nature Communications 10, 5762 (2019), "
        "doi:10.1038/s41467-019-13775-1: Ka = (1.7 +- 0.3)e7 M^-1 by 1:1 competitive "
        "indicator displacement in 10 mM HEPES, pH 7.4, 25 C. This is a PENTA-guanidinium "
        "calix[5]arene with a hydrophobic cavity, not a monovalent ion pair. Transcribed "
        "in studies/pfas_gc5a_receptor_screen/SOURCES.md."),
    "beta-CD polymer/PFOA": (
        2.2e5, None,
        "Xiao et al., J. Am. Chem. Soc. 139 (2017) 7689, doi:10.1021/jacs.7b02381: PFOA "
        "Langmuir coefficient 2.2e5 M^-1 for a DFB-cross-linked beta-cyclodextrin polymer "
        "network under the paper's batch conditions, which are not itemised in the source "
        "transcription. A material adsorption coefficient, NOT a monomeric association "
        "constant. Transcribed in studies/pfas_gc5a_receptor_screen/SOURCES.md."),
}

# The most useful single sentence in this module.
PRE_ORGANISATION_NOTE = (
    "At the declared +0.35 eV the chain returned Ka = 3.9e6 M^-1 for a SINGLE guanidinium "
    "binding acetate. That is within a factor of 4.4 of the measured 1.7e7 M^-1 of "
    "GC5A-6C, a pentaguanidinium calixarene that threads PFOA's fluorous tail through a "
    "hydrophobic cavity, and 18x above the measured 2.2e5 M^-1 of a beta-cyclodextrin "
    "polymer network. The declared correction was not merely wrong: it credited one "
    "hydrated guanidinium ion with the affinity of the best pre-organised PFAS receptors "
    "in the literature. Ranking survived because the error was common to every candidate; "
    "any absolute occupancy, detection limit or breakthrough time read off it did not.")

_DEBYE_HUCKEL_A = 0.509          # water, 298.15 K, log10 basis
_HIGH_IONIC_STRENGTH_M = 1.0     # the convention the citation might be using


def _kt(temperature_K: float = CALIBRATION_TEMPERATURE_K) -> float:
    return K_B_EV_PER_K * temperature_K


def guntelberg_gamma(ionic_strength_M: float = _HIGH_IONIC_STRENGTH_M) -> float:
    """Mean activity coefficient of a univalent ion, Guntelberg form."""
    root = math.sqrt(ionic_strength_M)
    return 10.0 ** (-_DEBYE_HUCKEL_A * root / (1.0 + root))


def experimental_free_energy_band_eV(
    ka_M_inverse: float,
    temperature_K: float = CALIBRATION_TEMPERATURE_K,
) -> tuple[float, float]:
    """The standard association free energy implied by a measured Ka, bracketed over the
    two readings of an ionic strength the citation does not record.

    Low end: the reported constant is stoichiometric at I = 1.0 M, so the thermodynamic
    constant is larger by 1/gamma_pm^2 and the free energy more negative.
    High end: the reported constant already IS thermodynamic (I -> 0).
    """
    kt = _kt(temperature_K)
    gamma = guntelberg_gamma()
    high = -kt * math.log(ka_M_inverse)                       # I -> 0
    low = -kt * math.log(ka_M_inverse / (gamma * gamma))       # I = 1.0 M
    return (min(low, high), max(low, high))


def calibrate(temperature_K: float = CALIBRATION_TEMPERATURE_K) -> dict:
    """Derive the calibrated correction and its measured half-width from the set.

    Nothing here is a chosen number. The centre is the midpoint of the union of the
    per-member implied-correction bands and the half-width is half that union's width.
    """
    anchor_ka = MEASURED_ASSOCIATION_CONSTANT["guanidinium/acetate"][0]
    dg_low, dg_high = experimental_free_energy_band_eV(anchor_ka, temperature_K)
    band_low, band_high = SUBSTITUTION_SERIES_BAND_M_INVERSE
    kt = _kt(temperature_K)

    members = []
    for code in sorted(CALIBRATION_SET):
        name, e_int, pose_half, basis_half, contact, provenance = CALIBRATION_SET[code]
        members.append({
            "receptor_code": code,
            "receptor": name,
            "guest": "acetate",
            "delta_corrected_interaction_eV": e_int,
            "implied_correction_low_eV": dg_low - e_int,
            "implied_correction_high_eV": dg_high - e_int,
            "xtb_pose_half_width_eV": pose_half,
            "dft_basis_half_width_eV": basis_half,
            "min_interfragment_distance_A": contact,
            "provenance": provenance,
        })

    low = min(m["implied_correction_low_eV"] for m in members)
    high = max(m["implied_correction_high_eV"] for m in members)
    centre = 0.5 * (low + high)
    half_width = 0.5 * (high - low)

    interactions = [m["delta_corrected_interaction_eV"] for m in members]
    model_spread_half = 0.5 * (max(interactions) - min(interactions))
    experimental_half = 0.5 * (dg_high - dg_low)

    return {
        "correction_eV": centre,
        "half_width_eV": half_width,
        "low_eV": low,
        "high_eV": high,
        "temperature_K": temperature_K,
        "members": members,
        "anchor": {
            "pair": "guanidinium/acetate",
            "measured_Ka_M_inverse": anchor_ka,
            "free_energy_band_eV": [dg_low, dg_high],
            "provenance": MEASURED_ASSOCIATION_CONSTANT["guanidinium/acetate"][1],
        },
        "shared_band": {
            "Ka_M_inverse": [band_low, band_high],
            "free_energy_span_eV": [-kt * math.log(band_high), -kt * math.log(band_low)],
            "basis": SUBSTITUTION_SERIES_BASIS,
        },
        "half_width_decomposition": {
            "chain_host_to_host_spread_eV": model_spread_half,
            "ionic_strength_convention_eV": experimental_half,
            "combination": (
                "the two add linearly because the published band is the union of "
                "per-member bands that share one experimental width"),
            "model_share_of_half_width": (
                model_spread_half / half_width if half_width > 0.0 else None),
        },
        "refused_by_the_chain": {
            str(code): {"receptor": name,
                        "min_interfragment_distance_A": contact,
                        "basis_ladder_shift_eV": shift,
                        "reason": reason}
            for code, (name, contact, shift, reason) in REFUSED_BY_THE_CHAIN.items()},
        "pre_organisation_bracket": {
            key: {"Ka_M_inverse": value, "reported_plus_minus": sigma,
                  "provenance": provenance}
            for key, (value, sigma, provenance) in PRE_ORGANISATION_BRACKET.items()},
        "pre_organisation_note": PRE_ORGANISATION_NOTE,
        "not_covered": [
            "Solution standard state. The set is a free bimolecular association; a "
            "surface-tethered receptor does not pay the same translational entropy. The "
            "residual is known in sign -- immobilisation strengthens surface binding -- so "
            "this correction is an UPPER bound on the correction and a LOWER bound on "
            "occupancy. Its size is not in this half-width.",
            "Species dependence. Every member is acetate, so "
            "differential_correction_half_width_eV remains caller-declared.",
            "Multivalency and hydrophobic burial, bracketed but not calibrated.",
            "Protonation equilibrium. The set is the subset of hosts whose ion pair "
            "survived the GFN2-xTB/ALPB relaxation without proton transfer.",
        ],
    }


CALIBRATION = calibrate()

# --- Global override, added 2026-08-18 -------------------------------------------------
# These four values are consumed in five places: this module, workers/competitive_binding.py,
# workers/chemfet_transduction.py, src/engines.py as a default, and
# studies/electrochemical_sensor_codesign/run_study.py. They live here rather than per-study
# because three studies once declared three different numbers for the same quantity.
#
# To change them, write workers/_binding_calibration_override.json, e.g.
#     {"correction_eV": 0.75, "half_width_eV": 0.09}
# Any subset of the four keys is honoured; anything absent keeps the calibrated value. All
# five consumers pick the override up because they all read the names below.
_OVERRIDE_PATH = Path(__file__).with_name("_binding_calibration_override.json")
if _OVERRIDE_PATH.exists():
    _ov = json.loads(_OVERRIDE_PATH.read_text(encoding="utf-8"))
    CALIBRATION = {**CALIBRATION, **_ov}
    CALIBRATION["override_applied"] = sorted(_ov)
    CALIBRATION["override_path"] = str(_OVERRIDE_PATH)

CALIBRATED_CORRECTION_EV = CALIBRATION["correction_eV"]
CALIBRATED_HALF_WIDTH_EV = CALIBRATION["half_width_eV"]
CALIBRATED_BAND_EV = (CALIBRATION["low_eV"], CALIBRATION["high_eV"])


if __name__ == "__main__":                                   # pragma: no cover
    import json
    print(json.dumps(CALIBRATION, indent=1, sort_keys=True))
