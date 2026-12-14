#!/usr/bin/env python3
"""Materials-screening engine: composition-level plausibility for a binary compound.

Borrows the pymatgen install that already sits in the CADET environment.
This is the supplement's material-existence gate, which was installed and never used.

It answers a narrow but genuinely useful question early in a screen: is this formula
even charge balanced, and does its radius ratio fall in a coordination window that
real ionic solids occupy? Both are necessary conditions, never sufficient ones, and
the result says so.
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, not_established, read_params  # noqa: E402

# Pauling's classical radius-ratio windows for ionic coordination.
COORDINATION = [
    (0.000, 0.155, 2, "linear"),
    (0.155, 0.225, 3, "trigonal planar"),
    (0.225, 0.414, 4, "tetrahedral"),
    (0.414, 0.732, 6, "octahedral"),
    (0.732, 1.000, 8, "cubic"),
    (1.000, 1e9, 12, "close packed"),
]


def engine_version() -> str:
    for module in ("pymatgen.core", "pymatgen"):
        try:
            version = __import__(module, fromlist=["x"]).__version__
            if version:
                return f"pymatgen {version}"
        except Exception:                                # noqa: BLE001
            continue
    try:
        from importlib.metadata import version as _v
        return f"pymatgen {_v('pymatgen')}"
    except Exception:                                    # noqa: BLE001
        return "pymatgen (version unavailable)"


def body() -> None:
    p = read_params()
    from pymatgen.core import Composition, Element

    zc = int(round(p["cation_atomic_number"]))
    za = int(round(p["anion_atomic_number"]))
    nc = int(round(p["cation_count"]))
    na = int(round(p["anion_count"]))
    ox_c = int(round(p["cation_oxidation_state"]))
    ox_a = int(round(p["anion_oxidation_state"]))

    ec, ea = Element.from_Z(zc), Element.from_Z(za)
    formula = f"{ec.symbol}{nc}{ea.symbol}{na}"
    comp = Composition(formula)

    net_charge = nc * ox_c + na * ox_a
    balanced = net_charge == 0

    chi_c = ec.X if ec.X is not None else float("nan")
    chi_a = ea.X if ea.X is not None else float("nan")
    delta_chi = abs(chi_a - chi_c) if math.isfinite(chi_c) and math.isfinite(chi_a) else float("nan")

    def ionic_radius(element, ox):
        """Return (radius, source). The source is published, never silently substituted.

        The previous chain fell through to `average_ionic_radius` and then to
        `atomic_radius` without recording which was used. Asking for Na(2+) -- an ion
        that does not exist and has no Shannon radius -- returned 1.16 A, the Na(+)
        value, reported as if it were the Na(2+) radius, with a gate asserting
        `ionic_radii_available`. The neutral-atom fallback was worse: it is a different
        physical quantity entirely and has no place in an ionic radius ratio.
        """
        # pymatgen's `Element.ionic_radii` returns Shannon CRYSTAL radii, which are the
        # ionic radii shifted by a constant +0.14 A on cations and -0.14 A on anions.
        # Pauling's radius-ratio windows are defined on the EFFECTIVE IONIC scale, so
        # feeding crystal radii into them inflates every ratio by 23-32 % and mis-assigns
        # the coordination number of the textbook cases: ZnS and BeO came out octahedral
        # when both are tetrahedral, and LiF came out CsCl-type when it is rock salt.
        # The ionic radius is in the same Shannon table, one key over.
        try:
            table = (getattr(element, "data", {}) or {}).get("Shannon radii", {})
            entry = table.get(str(ox)) or table.get(f"{ox:+d}") or {}
            for cn in ("VI", "IV", "VIII", "V", "VII", "IX", "XII", "III", "II"):
                block = entry.get(cn)
                if isinstance(block, dict):
                    inner = block.get("") or next(iter(block.values()), None)
                    if isinstance(inner, dict) and inner.get("ionic_radius") is not None:
                        return (float(inner["ionic_radius"]),
                                f"shannon_effective_ionic_radius_CN{cn}")
        except Exception:  # noqa: BLE001
            pass
        try:
            radii = getattr(element, "ionic_radii", None) or {}
            if ox in radii:
                return (float(radii[ox]),
                        "shannon_CRYSTAL_radius_no_effective_ionic_radius_tabulated")
        except Exception:  # noqa: BLE001
            pass
        try:
            if element.average_ionic_radius:
                return (float(element.average_ionic_radius),
                        "average_over_this_element_other_oxidation_states")
        except Exception:  # noqa: BLE001
            pass
        return float("nan"), "unavailable"

    r_c, src_c = ionic_radius(ec, ox_c)
    r_a, src_a = ionic_radius(ea, ox_a)
    ratio = (r_c / r_a) if (math.isfinite(r_c) and math.isfinite(r_a) and r_a > 0) else float("nan")

    coord, geometry = None, "undetermined"
    if math.isfinite(ratio):
        for lo, hi, cn, name in COORDINATION:
            if lo <= ratio < hi:
                coord, geometry = cn, name
                break

    # Hard-sphere packing sanity: the sum of ionic volumes per formula unit must be
    # a physically achievable fraction of any real unit-cell volume.
    volume_per_fu = float("nan")
    if math.isfinite(r_c) and math.isfinite(r_a):
        volume_per_fu = (4.0 / 3.0) * math.pi * (nc * r_c ** 3 + na * r_a ** 3)

    molar_mass = float(comp.weight)
    # Rough density estimate assuming 74 % close packing of the ionic spheres.
    density = float("nan")
    if math.isfinite(volume_per_fu) and volume_per_fu > 0:
        cell_volume_A3 = volume_per_fu / 0.74
        density = molar_mass / (6.02214076e23 * cell_volume_A3 * 1e-24)

    metallic_pair = (ec.is_metal and ea.is_metal)

    gates = [
        # `elements_are_recognised` was a tautology: Element.from_Z raises before the
        # gate is built for anything outside the declared domain, and returns a symbol for
        # everything inside it. What actually needs checking is whether the radii belong
        # to the ions the caller asked about.
        gate("ionic_radii_are_for_the_requested_oxidation_states", "numerical",
             src_c.startswith("shannon_effective_ionic_radius")
             and src_a.startswith("shannon_effective_ionic_radius"),
             f"{ec.symbol}({ox_c:+d}) radius came from {src_c}; "
             f"{ea.symbol}({ox_a:+d}) radius came from {src_a}. A radius averaged over "
             f"other oxidation states belongs to a different ion, and the ratio built "
             f"from it describes a different compound from the one requested"),
        gate("formula_is_charge_balanced", "physical", balanced,
             f"{nc}x({ox_c:+d}) + {na}x({ox_a:+d}) = {net_charge:+d}; an ionic compound "
             f"must be electrically neutral, and this is a necessary condition only"),
        gate("cation_is_less_electronegative_than_anion", "physical",
             (not math.isfinite(delta_chi)) or (chi_c < chi_a),
             f"electronegativity {ec.symbol}={chi_c:.2f}, {ea.symbol}={chi_a:.2f}; "
             f"the assigned cation must be the less electronegative partner"),
        gate("ionic_radii_available", "numerical", math.isfinite(ratio),
             f"r_cation={r_c:.4g} A, r_anion={r_a:.4g} A"),
        gate("estimated_density_physically_plausible", "physical",
             (not math.isfinite(density)) or (0.3 < density < 25.0),
             f"close-packed density estimate {density:.3f} g/cm^3; outside 0.3-25 no "
             f"solid compound exists"),
        gate("not_a_metal_metal_pair_treated_as_ionic", "physical", not metallic_pair,
             f"{ec.symbol} metal={ec.is_metal}, {ea.symbol} metal={ea.is_metal}; two "
             f"metals do not form an ionic salt and the oxidation-state screen does not "
             f"apply to an intermetallic"),
    ]

    emit({
        "ok": True,
        "engine_version": engine_version(),
        "observable": {
            "name": "radius_ratio",
            "value": ratio if math.isfinite(ratio) else None,
            "unit": "-",
            "uncertainty": not_established(
                "the radius ratio is a tabulated-data lookup, not a converged computation, "
                "so it carries no discretization or fit interval; its real uncertainty is "
                "the spread between Shannon radii sets and is not represented here"
            ),
        },
        "gates": gates,
        "diagnostics": {
            "cation_radius_source": src_c,
            "anion_radius_source": src_a,
            "secondary_observables": [
                {"name": "net_formula_charge_in_elementary_charges",
                 "value": float(net_charge), "unit": "-"},
                {"name": "electronegativity_difference", "value": delta_chi, "unit": "-"},
                {"name": "cation_ionic_radius", "value": r_c, "unit": "A"},
                {"name": "anion_ionic_radius", "value": r_a, "unit": "A"},
                {"name": "predicted_coordination_number",
                 "value": float(coord) if coord else float("nan"), "unit": "-"},
                {"name": "molar_mass", "value": molar_mass, "unit": "g/mol"},
                {"name": "close_packed_density_estimate", "value": density, "unit": "g/cm^3"},
                {"name": "ionic_volume_per_formula_unit", "value": volume_per_fu, "unit": "A^3"},
            ],
            "formula": comp.reduced_formula,
            "predicted_geometry": geometry,
            "solver": "pymatgen element/composition tables plus Pauling radius-ratio rules",
        },
    })


if __name__ == "__main__":
    guard_main(body)
