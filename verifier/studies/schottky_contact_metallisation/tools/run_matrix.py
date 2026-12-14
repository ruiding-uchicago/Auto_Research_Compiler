#!/usr/bin/env python3
"""Regenerate the exact request lists this study ran, as lane `batch` inputs.

    python3 -B tools/run_matrix.py <outdir>

writes legA.json, legBCDE.json, legFGH.json, legIN.json and legJKLM.json, each an object
{"problems": [...]} that `src/lane.py batch --requests <file> --run-id <leg>` consumes.
The five files together are the 329 records under results/.

HOW THIS STUDY RAN THE ENGINE BEFORE IT WAS REGISTERED
------------------------------------------------------
`schottky_contact_transport` cannot be in src/engines.py until a study uses it -- that is
what studies/portfolio.py enforces -- so this study ran it from a SCRATCH COPY of the lane
and never touched the shared registry. The recipe, which is reproducible:

  1. make a directory holding a symlink to every entry of the lane root except src/;
  2. copy src/ into it as real files (a symlinked lane.py would resolve() back to the real
     src/ and import the real engines.py, which is the whole thing being avoided);
  3. in the copied engines.py, exec _registry_fragments/schottky_contact_transport.py and
     assign ENGINES["schottky_contact_transport"] = its ENTRY. The fragment resolves LANE
     from its own location, so the worker path and interpreter still point at the real lane;
  4. run the copied src/lane.py with the lane's own interpreter.

After the merge that registers the engine, the same batch files run against the real
src/lane.py and must reproduce byte-identical records -- every case's request_sha256 and
result_sha256 is already in results/, so that is a checkable claim and not a hope. The
26 requests this matrix runs twice across different legs already returned identical
result_sha256, which is check 10 in tools/verify_metallisation.py.
"""
from __future__ import annotations
import json, os, sys

ENGINE = "schottky_contact_transport"


def prob(case_id, **params):
    return {"id": case_id, "engine": ENGINE, "params": params}


def leg_A():
    """The pre-registered n-Si design surface: 11 barriers x 5 dopings at 300 K."""
    out = []
    for nd in (1.0e19, 2.0e19, 5.0e19, 8.0e19, 1.0e20):
        for p in (0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75):
            out.append(prob("A_Si_nd%s_phi%03d" % (("%g" % nd).replace("+", ""),
                                                  round(p * 100)),
                            barrier_height_eV=p, donor_density_cm3=nd,
                            temperature_K=300.0))
    return out


def leg_BCDE():
    out = []
    # B: 10 meV steps across each window edge.
    for nd, lo, hi in ((1.0e19, 0.28, 0.36), (2.0e19, 0.38, 0.46),
                       (5.0e19, 0.58, 0.68), (8.0e19, 0.74, 0.82)):
        p = lo
        while p < hi + 1e-9:
            out.append(prob("B_Si_nd%g_phi%03d" % (nd, round(p * 1000)),
                            barrier_height_eV=round(p, 3), donor_density_cm3=nd,
                            temperature_K=300.0))
            p += 0.01
    # C: temperature at the tie point.
    for T in (220.0, 250.0, 300.0, 350.0, 400.0, 450.0):
        out.append(prob("C_T%d" % T, barrier_height_eV=0.60,
                        donor_density_cm3=5.0e19, temperature_K=T))
    # D: the tunnelling-mass band at and around the tie point.
    for m in (0.133, 0.152, 0.19, 0.228, 0.247):
        for phi in (0.55, 0.60, 0.65):
            out.append(prob("D_m%03d_phi%03d" % (round(m * 1000), round(phi * 1000)),
                            barrier_height_eV=phi, donor_density_cm3=5.0e19,
                            temperature_K=300.0, tunnelling_mass_override=m))
    # E: the other three semiconductors on the shelf.
    for mat, nd, phis in ((4, 2.0e19, (0.30, 0.40, 0.50, 0.60, 0.80, 1.00)),
                          (4, 1.0e20, (0.40, 0.60, 0.80, 1.00, 1.20)),
                          (3, 2.0e19, (0.15, 0.20, 0.25, 0.30, 0.40, 0.50)),
                          (1, 2.0e19, (0.30, 0.40, 0.50, 0.60, 0.70, 0.80))):
        for p in phis:
            out.append(prob("E_mat%d_nd%g_phi%03d" % (mat, nd, round(p * 1000)),
                            semiconductor_code=mat, barrier_height_eV=p,
                            donor_density_cm3=nd, temperature_K=300.0))
    return out


def leg_FGH():
    out = []
    # F: the +/-30 % tunnelling-mass band over the whole silicon surface.
    for m in (0.133, 0.247):
        for nd in (1.0e19, 2.0e19, 5.0e19, 8.0e19):
            p = 0.25
            while p < 0.86:
                out.append(prob("F_m%03d_nd%g_phi%03d" % (round(m * 1000), nd,
                                                          round(p * 1000)),
                                barrier_height_eV=round(p, 3), donor_density_cm3=nd,
                                temperature_K=300.0, tunnelling_mass_override=m))
                p += 0.05
    # G: where the III-V envelope closes.
    for mat in (1, 3):
        for nd in (1.0e18, 2.0e18, 5.0e18, 8.0e18, 1.0e19):
            out.append(prob("G_mat%d_nd%g" % (mat, nd), semiconductor_code=mat,
                            barrier_height_eV=0.25, donor_density_cm3=nd,
                            temperature_K=300.0))
    # H: the 4H-SiC window at three dopings.
    for nd in (2.0e19, 5.0e19, 1.0e20):
        p = 0.30
        while p < 1.31:
            out.append(prob("H_SiC_nd%g_phi%04d" % (nd, round(p * 1000)),
                            semiconductor_code=4, barrier_height_eV=round(p, 3),
                            donor_density_cm3=nd, temperature_K=300.0))
            p += 0.10
    return out


def leg_IN():
    out = []
    # I: the shelf-mass edge at the selected doping, past 0.82 eV.
    for p in (0.83, 0.84, 0.85, 0.86, 0.88, 0.90):
        out.append(prob("I_Si_nd8e+19_phi%03d" % round(p * 1000),
                        barrier_height_eV=p, donor_density_cm3=8.0e19,
                        temperature_K=300.0))
    # N: one deliberate run per refusal that bounds the claim.
    out += [
        prob("N1_accumulation_contact", barrier_height_eV=0.02,
             donor_density_cm3=1.0e19, temperature_K=300.0),
        prob("N2_barrier_above_the_gap", barrier_height_eV=1.15,
             donor_density_cm3=1.0e19, temperature_K=300.0),
        prob("N3_donor_freeze_out", barrier_height_eV=0.40,
             donor_density_cm3=1.0e17, temperature_K=30.0),
        prob("N4_heavy_degeneracy_ceiling", barrier_height_eV=0.40,
             donor_density_cm3=3.0e20, temperature_K=300.0),
        prob("N5_boltzmann_in_a_degenerate_bulk", barrier_height_eV=0.40,
             donor_density_cm3=5.0e19, temperature_K=300.0, statistics_code=1),
        prob("N6_fully_depleted_epilayer", barrier_height_eV=0.60,
             donor_density_cm3=1.0e17, temperature_K=300.0,
             epilayer_thickness_um=0.02),
        prob("N7_the_contact_is_too_ohmic_to_rectify", barrier_height_eV=0.30,
             donor_density_cm3=1.0e20, temperature_K=300.0),
    ]
    return out


def leg_JKLM():
    out = []
    # J: temperature at the SELECTED point.
    for T in (220.0, 250.0, 300.0, 350.0, 400.0, 450.0):
        out.append(prob("J_selected_T%d" % T, barrier_height_eV=0.70,
                        donor_density_cm3=8.0e19, temperature_K=T))
    # K: the 4H-SiC tunnelling-mass band (shelf 0.29 m0 +/- 30 %).
    for m in (0.203, 0.29, 0.377):
        for p in (0.70, 0.80, 0.90, 1.00, 1.10):
            out.append(prob("K_SiC_m%03d_phi%04d" % (round(m * 1000), round(p * 1000)),
                            semiconductor_code=4, barrier_height_eV=p,
                            donor_density_cm3=1.0e20, temperature_K=300.0,
                            tunnelling_mass_override=m))
    # L: the image-force convention, on and off, at the selected point.
    for ifc in (0, 1):
        for p in (0.65, 0.70, 0.75):
            out.append(prob("L_if%d_phi%03d" % (ifc, round(p * 1000)),
                            barrier_height_eV=p, donor_density_cm3=8.0e19,
                            temperature_K=300.0, image_force_code=ifc))
    # M: the energy-grid knob the published interval is measured on.
    for n in (401, 801, 1201, 2401, 4801):
        out.append(prob("M_grid%d" % n, barrier_height_eV=0.70,
                        donor_density_cm3=8.0e19, temperature_K=300.0,
                        energy_grid_points=n))
    return out


LEGS = {"legA": leg_A, "legBCDE": leg_BCDE, "legFGH": leg_FGH,
        "legIN": leg_IN, "legJKLM": leg_JKLM}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    outdir = argv[1]
    os.makedirs(outdir, exist_ok=True)
    total = 0
    for name, fn in LEGS.items():
        probs = fn()
        total += len(probs)
        path = os.path.join(outdir, name + ".json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"problems": probs}, fh, indent=1)
        print("%-10s %4d requests -> %s" % (name, len(probs), path))
    print("%d requests in all" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
