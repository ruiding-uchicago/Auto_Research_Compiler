"""Rigid interaction geometries, stdlib only, shared by molecular engines.

Codes 0--2 are S22 reference structures, not hand-stacked approximations. Keeping the
real geometries here means every engine that quotes a CCSD(T)/CBS number evaluates the
structure that number belongs to. Code 3 is a deterministic application proxy for the
PFAS water-treatment study: a phenylguanidinium/acetate contact ion pair generated from
the same fixed-seed RDKit/MMFF construction used by the full receptor screen. It tests
the local guanidinium--carboxylate recognition motif without pretending to represent a
complete PFOA/polymer/water binding free energy.

Interaction energies are the CCSD(T)/CBS values of the S22 set, in kcal/mol.
"""

from __future__ import annotations

import math

# (symbol, x, y, z) in Angstrom, monomer A then monomer B.
INTERACTION_SYSTEMS = {
    0: {
        "name": "water dimer (S22-02)",
        "ref_kcal": -5.02,
        "a": [("O", -1.551007, -0.114520, 0.000000),
              ("H", -1.934259, 0.762503, 0.000000),
              ("H", -0.599677, 0.040712, 0.000000)],
        "b": [("O", 1.350625, 0.111469, 0.000000),
              ("H", 1.680398, -0.373741, -0.758561),
              ("H", 1.680398, -0.373741, 0.758561)],
    },
    1: {
        "name": "methane dimer (S22-08)",
        "ref_kcal": -0.53,
        "a": [("C", 0.000000, -0.000140, 1.859161),
              ("H", -0.888551, 0.513060, 1.494685),
              ("H", 0.888551, 0.513060, 1.494685),
              ("H", 0.000000, -1.026339, 1.494868),
              ("H", 0.000000, 0.000089, 2.948284)],
        "b": [("C", 0.000000, 0.000140, -1.859161),
              ("H", 0.000000, -0.000089, -2.948284),
              ("H", -0.888551, -0.513060, -1.494685),
              ("H", 0.888551, -0.513060, -1.494685),
              ("H", 0.000000, 1.026339, -1.494868)],
    },
    2: {
        "name": "ammonia dimer (S22-01)",
        "ref_kcal": -3.17,
        "a": [("N", -1.578718, -0.046611, 0.000000),
              ("H", -2.158621, 0.136396, -0.809565),
              ("H", -2.158621, 0.136396, 0.809565),
              ("H", -0.849471, 0.658193, 0.000000)],
        "b": [("N", 1.578718, 0.046611, 0.000000),
              ("H", 2.158621, -0.136396, -0.809565),
              ("H", 2.158621, -0.136396, 0.809565),
              ("H", 0.849471, -0.658193, 0.000000)],
    },
    3: {
        "name": (
            "phenylguanidinium-acetate contact ion pair "
            "(PFOA carboxylate-recognition proxy)"
        ),
        "ref_kcal": None,
        "a_charge": 1,
        "b_charge": -1,
        "complex_charge": 0,
        "a_spin_multiplicity": 1,
        "b_spin_multiplicity": 1,
        "complex_spin_multiplicity": 1,
        "system_class": "application_proxy",
        "proxy_scope": (
            "Local phenylguanidinium--carboxylate contact geometry for the PFOA "
            "porous-polymer design. Acetate replaces the perfluoroalkyl tail so the "
            "calculation isolates charge-assisted headgroup recognition."
        ),
        "proxy_limitations": [
            "Acetate is a carboxylate-headgroup proxy, not PFOA and not a selectivity model.",
            "The rigid pair omits explicit water, counterions, polymer immobilisation, "
            "pore confinement, conformational entropy and fluorophilic tail contacts.",
            "The interaction energy is an electronic model observable, not a standard "
            "aqueous binding free energy or a Langmuir affinity.",
        ],
        # Fixed-seed RDKit/MMFF monomers and the 1.80 A N-H...O contact used by
        # workers._complex_library.build_complex_content(2, 2, 0). Hard-coding the
        # resulting coordinates makes this cross-engine probe byte deterministic and
        # independent of either UMA or xTB relaxation.
        "a": [
            ("C", -1.351742020880, -4.533201272115, 2.068707240379),
            ("C", -0.754780888368, -4.262345720719, 0.839363643997),
            ("C", -0.349102912334, -2.961660884198, 0.528391636361),
            ("C", -0.555250816630, -1.924727739270, 1.441302626792),
            ("C", -1.122611527347, -2.209563134823, 2.685963927763),
            ("C", -1.530124514444, -3.508809640721, 2.995246510541),
            ("N", -0.147656225867, -0.582810687242, 1.201920188707),
            ("C", 0.000000000000, 0.000000000000, 0.000000000000),
            ("N", -0.575182727065, -0.462573852364, -1.113980088463),
            ("N", 0.714771101659, 1.129244833390, -0.083877840968),
            ("H", -1.663151433877, -5.547724013442, 2.312406091609),
            ("H", -0.588464705978, -5.073243148964, 0.132233294752),
            ("H", 0.171031620404, -2.804614451688, -0.411170103976),
            ("H", -1.273255483436, -1.427687954958, 3.425328216122),
            ("H", -1.983750731371, -3.725381113232, 3.960779884766),
            ("H", 0.000000000000, 0.000000000000, 2.017588134514),
            ("H", -0.441819424610, -0.017567888415, -2.011653830997),
            ("H", -1.258541411276, -1.208869729649, -1.065085046328),
            ("H", 1.207153027676, 1.501923558559, 0.718207455690),
            ("H", 0.831786237853, 1.618050051321, -0.961934564588),
        ],
        "b": [
            ("C", -1.073076243640, 0.856991138848, 5.728495189536),
            ("C", 0.000000000000, 0.000000000000, 5.079810399153),
            ("O", 0.756828626355, -0.604428596226, 5.890386257769),
            ("O", 0.000000000000, 0.000000000000, 3.817588134514),
            ("H", -1.694902235894, 1.353624015706, 4.977445823369),
            ("H", -0.606828443847, 1.624259941763, 6.353745490727),
            ("H", -1.718266019821, 0.232605378396, 6.353714577171),
        ],
    },
}

# Backward-compatible name for callers that imported the original S22-only table.
S22 = INTERACTION_SYSTEMS

MASS = {"H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999, "F": 18.998,
        "S": 32.06, "Cl": 35.45}


def centre_of_mass(atoms):
    m = sum(MASS[s] for (s, _, _, _) in atoms)
    return tuple(sum(MASS[s] * c[i] for (s, *c) in atoms) / m for i in range(3))


def equilibrium_separation(spec):
    """Centre-of-mass separation of the reference structure, in Angstrom."""
    ca, cb = centre_of_mass(spec["a"]), centre_of_mass(spec["b"])
    return math.sqrt(sum((cb[i] - ca[i]) ** 2 for i in range(3)))


def dimer_at(spec, separation):
    """Rigid monomers held at their reference orientation, centres pushed apart.

    The intermolecular vector direction is preserved, so the hydrogen bond (or the
    dispersion contact) keeps its geometry; only the centre-to-centre distance moves.
    """
    ca, cb = centre_of_mass(spec["a"]), centre_of_mass(spec["b"])
    d0 = equilibrium_separation(spec)
    unit = tuple((cb[i] - ca[i]) / d0 for i in range(3))
    delta = separation - d0
    b = [(s, x + unit[0] * delta, y + unit[1] * delta, z + unit[2] * delta)
         for (s, x, y, z) in spec["b"]]
    return list(spec["a"]) + b
