#!/usr/bin/env python3
"""Registry fragment for `saw_layered_dispersion`.

Paste `ENTRY` into `ENGINES` in `src/engines.py` under the key `saw_layered_dispersion`,
and `_saw_material_bounds()` / `SAW_MATERIAL_CODE_MAX` beside the other
`_*_library_bounds()` helpers. Nothing else in `src/` has to change for the engine to run;
`SHARED_FILE_EDITS` below lists what would be gained by changing more, and what would not.

This module imports on stdlib alone, under a bare `python3`, with numpy, scipy and
scikit-fem absent -- that is the constraint section 11 of the architecture write-up puts on
a registry helper, and it is why the material-code ceiling below is PARSED out of the
worker with `ast` rather than imported from it. The worker's own top-level imports are
numpy and scipy.
"""

from __future__ import annotations

import os
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
WORKSPACES = Path(
    os.environ.get("PHYSROUTE_WORKSPACES_ROOT", str(LANE.parent))
).expanduser().resolve()
WORKERS = LANE / "workers"


def _saw_material_bounds() -> int:
    """Highest material code the worker's own shelf actually carries.

    Derived rather than written down, so that dropping a crystal into `MATERIALS` in
    `workers/saw_layered_dispersion.py` widens the declared parameter domain with it. The
    ceiling is `max(...)` over the keys and not `len(...)`: a shelf with a gap in its
    numbering would otherwise refuse codes that resolve.

    Unlike `_ester_library_bounds()` and its three siblings this does NOT exec the module,
    because this engine keeps its shelf inside the worker and the worker imports numpy and
    scipy at module scope. `ast.literal_eval` on the parsed assignment reads the same dict
    without importing anything, which is what keeps the registry importable on a box that
    has neither. It costs one constraint in return: every value in `MATERIALS` must stay a
    literal. A bare `except` falls back to the shipped set rather than failing to import.
    """
    import ast

    try:
        tree = ast.parse((WORKERS / "saw_layered_dispersion.py").read_text())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                    getattr(t, "id", None) == "MATERIALS" for t in node.targets):
                return max(int(k) for k in ast.literal_eval(node.value))
    except Exception:                                    # noqa: BLE001
        pass
    return 6


SAW_MATERIAL_CODE_MAX = _saw_material_bounds()


ENTRY = {
    "title": "Surface acoustic wave phase velocity on a layered anisotropic half-space: "
             "Stroh partial waves against an independent SAFE eigensolver and three "
             "closed-form legs",
    "domain": "elastodynamics",
    "interpreter": str(LANE / ".venv-lane" / "bin" / "python"),
    "worker": str(WORKERS / "saw_layered_dispersion.py"),
    "library": "none; a from-scratch Stroh 6x6 partial-wave solver plus a from-scratch "
               "1-D SAFE cross-check on scikit-fem",
    "scope": (
        "Time-harmonic linear elastodynamics, C_ijkl u_k,lj = rho u_i'' with a traction-free "
        "surface, on one homogeneous layer of declared frequency-thickness product over a "
        "homogeneous anisotropic half-space, propagating in a surface direction whose "
        "sagittal plane is a mirror plane of both media. Solved twice: as a Stroh 6x6 "
        "partial-wave problem whose radiation condition is the substrate's decaying "
        "invariant subspace and whose layer is crossed by a QR-stabilised matrix "
        "exponential, and as a 1-D semi-analytical finite-element eigenproblem on quadratic "
        "line elements with the exp(i k x1) phase carried analytically and the half-space "
        "truncated and clamped. The published velocity is the fundamental guided branch of "
        "a requested polarisation class, sagittal (Rayleigh/Sezawa) or shear-horizontal "
        "(Love), and the published interval is the spread between the two solvers. FOUR "
        "references are confronted on every call, on materials pinned in the worker and not "
        "taken from the request, and between them they walk through all three symmetry "
        "branches of the Voigt-to-tensor map: the isotropic Rayleigh secular equation on "
        "fused silica (exact root 3405.3310104988 m/s, recovered to 5.15e-09 relative), the "
        "Love-wave closed form for gold over fused silica at k*h = 3 (exact "
        "1293.3182906278 m/s, recovered to 1.09e-08), the published surface-wave velocity of "
        "silicon (001) along [100] (4921 m/s tabulated, 4918.913190 m/s computed, 4.241e-04 "
        "relative), and the transversely-isotropic secular equation on zinc oxide with the "
        "c-axis along the surface normal (exact 2617.3297240939 m/s, recovered to 2.01e-09), "
        "whose reference reads the c_ij off the shelf as scalars and shares no code and no "
        "data path with either solver."
    ),
    "exclusions": [
        "Purely elastic. There is no piezoelectric coupling anywhere in this engine, so the "
        "velocity returned for zinc oxide is the velocity of the elastic problem and not the "
        "velocity a real ZnO device shows; the electromechanical coupling that a SAW "
        "designer cares about is precisely the difference and it is absent. No "
        "electrostatics, no free or shorted surface condition, no coupling coefficient K^2.",
        "Lossless and non-dispersive in the material. There is no viscoelasticity, no "
        "attenuation, no thermoelastic damping and no temperature dependence of any elastic "
        "constant, so propagation loss, insertion loss, Q and the temperature coefficient of "
        "frequency are all outside this engine and cannot be inferred from what it returns.",
        "Guided branches only. A leaky surface wave, a pseudo-surface wave and a "
        "high-velocity pseudo-SAW all have complex velocity and none of them is sought here: "
        "the search window ends at the substrate's limiting velocity and a pair with no "
        "guided root is refused rather than continued into the complex plane. The famous "
        "leaky branches of LiNbO3 and quartz are therefore not reachable through this "
        "engine, and the absence of a guided root is not evidence that no surface wave "
        "propagates. The concrete case a reader will hit first is silicon (001) along "
        "[110], reached with propagation_azimuth_deg = 45: it passes the mirror gate, "
        "because [110] is a mirror-plane direction, and is then refused as out_of_scope "
        "because the limiting velocity along [110] is 4674.920 m/s and the familiar Si "
        "[110] surface wave near 5085 m/s lies above it and is a pseudo-SAW.",
        "One layer. There is no multilayer stack, no graded film, no interfacial layer and "
        "no imperfect bond: the layer and the substrate are welded with exact continuity of "
        "displacement and traction, which is the strongest bond that exists and not a "
        "realistic one for a deposited film.",
        "Directions with a sagittal mirror plane only. The branch classification here is by "
        "polarisation, which is exact only where the shear-horizontal motion decouples; on a "
        "cubic crystal that holds along [100] and [110] on (001) and fails in between, and "
        "an azimuth in between is refused rather than answered. A general propagation "
        "direction on a general crystal is outside this engine, and so is any claim about "
        "the anisotropy of the velocity as a continuous function of azimuth.",
        "A flat, bare, semi-infinite surface. No grating, no interdigital transducer, no "
        "metallisation, no periodic loading and therefore no stopband, no Bragg reflection "
        "and no resonator response. The scalar published here is a phase velocity of an "
        "unbounded wave and not a device frequency.",
        "The phase velocity is the product; the group velocity beside it is a two-point "
        "finite difference along the tracking ladder and carries no measured interval of its "
        "own. Reading a group delay or an energy velocity off it is not supported.",
        "Small-strain linear elasticity. No nonlinear elastic constants, no acoustoelastic "
        "effect, no prestress and no residual film stress -- which is one of the larger real "
        "shifts in a deposited-film SAW device and is not in the equations being solved.",

        "NO REFERENCE COVERS THE IN-PLANE ROTATION OF THE STIFFNESS TENSOR. All four pinned "
        "verification legs run at azimuth 0, where `rotate_about_x3` is the identity, so on "
        "a request with propagation_azimuth_deg != 0 nothing in this engine confronts the "
        "rotated tensor with an independent value. The mirror-defect gate is a symmetry "
        "test, not a value test: it would catch a rotation that destroyed the sagittal "
        "mirror symmetry at 0 or 45 degrees on a cubic (001) surface, and it would NOT "
        "catch a rotation by the wrong angle or in the wrong sense, because that surface has "
        "the same mirror symmetry at +45 and -45 degrees. A plausible error there is worth "
        "nothing at 0 degrees and up to the full [100]-to-[110] anisotropy of the surface "
        "wave velocity -- of order 5 percent on silicon -- at an azimuth in between. This is "
        "an honestly uncovered hole and not a gated risk; a reader who needs a rotated "
        "azimuth should check one direction against a published anisotropy curve first. "
        "HOW MUCH OF IT IS REACHABLE TODAY, re-measured in round 3 -- and the round-2 text "
        "here claimed 'no request on this shelf currently returns a `supported` value that "
        "depends on the rotation', which is FALSE and is withdrawn. IT IS REACHABLE: "
        "{layer_code 0, substrate_code 2, propagation_azimuth_deg 45, f*h 1301.32, "
        "velocity_scan_points 3000, tracking_steps 10} -- fused silica on silicon (001) along "
        "[110], the boundary record of this engine's own coverage study -- returns "
        "`supported` at 4038.374858429629 m/s with 48 passed / 0 failed / 3 not_applicable. "
        "THE MAGNITUDE, concretely: the same film and thickness at azimuth 0 publishes "
        "4000.0014534910497 m/s, so the rotation is worth 0.96 percent of the answer at that "
        "operating point and no reference confronts it. What does travel with such a run is "
        "escalation_required True, because "
        "the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity abstains "
        "there -- the bare [110] substrate has no guided sagittal root to compare against -- "
        "and an abstaining physical gate raises the flag. That is a warning, not a reference. "
        "The narrower statements that ARE true, each re-measured: the cubic rows are refused "
        "as out_of_scope by the mirror gate at 15, 30 and 60 degrees (37 passed / 1 failed, "
        "0.75 s each); at azimuth 45 with the DEFAULT f*h of 500 that pair is refused "
        "out_of_scope by a_guided_branch_of_the_requested_polarisation_exists, which is why "
        "the reachable case above needs a thick film; and the isotropic rows used as BOTH "
        "layer and substrate, plus the one hexagonal row "
        "(c-axis along the surface normal), are azimuth-invariant by symmetry -- zinc oxide "
        "returns 2718.5668282912543 m/s identically at 15 and at 30 degrees. The exposure "
        "widens further the "
        "moment a lower-symmetry row -- orthorhombic, trigonal, or a hexagonal crystal with "
        "the c-axis in the surface -- is added to MATERIALS, which is exactly when a "
        "reference leg at a nonzero azimuth has to be added with it.",

        "NO GATE CONSTRAINS THE PUBLISHED VELOCITY AGAINST AN INDEPENDENT REFERENCE ON A "
        "LAYERED ANISOTROPIC REQUEST, which is the default and the ordinary case. "
        "`the_closed_form_for_this_request_is_reproduced` is failable and does fail a "
        "mutation, but it exists only on the requests that have a closed form -- an "
        "isotropic Love case, or layer_code equal to substrate_code on an isotropic row -- "
        "and on every other request IT IS NOT EMITTED AT ALL. It used to be emitted as "
        "`not_applicable`, which put escalation_required True on every clean run including "
        "the reference case; a gate that fires on correct input is a defect, so it was "
        "withdrawn where it cannot be evaluated rather than whitelisted in a shared file. "
        "The consequence, named rather than argued: on such a request the quantity "
        "rayleigh_phase_velocity_m_per_s is confronted with nothing external. The four "
        "pinned legs run on every call and they do catch an error in the machinery every "
        "request shares -- the Voigt-to-tensor map, the Christoffel matrix, the traction "
        "sign, the radiation condition, the propagator -- but they are references on their "
        "own pinned materials, and the two-solver spread is an agreement between two of this "
        "engine's own solvers, which is not a reference. "
        "WHAT ROUND 3 CLOSED. Round 2 graded the pinned Love leg at love_limit_tolerance = "
        "1e-04 while that leg achieves 1.09e-08, and the slack was reachable THROUGH THE "
        "DEFAULT REQUEST: a factor 1.0003 on k*h inside the layer propagator published "
        "4596.176643 m/s -- 1.90e-05 relative, 6.3 times that run's own published half-width "
        "-- as `supported` with zero failed gates, and 1.0009 published 4596.002022 m/s at "
        "5.70e-05, 18.9 half-widths, with that leg still passing at 9.76e-05. The default is "
        "now 1e-06: a declared parameter, 92x above what the leg achieves, identical on the "
        "clean run and on every mutant. MEASURED THIS ROUND on the DEFAULT request through "
        "src/lane.py run_one, on fresh copies of the worker: 1.0003 -> `inconclusive`, 48 "
        "passed / 1 failed, naming love_wave_limit_matches_the_closed_form at 3.26e-05 "
        "against 1e-06; 1.0009 -> `inconclusive` at 9.76e-05 against the same 1e-06; 1.01 -> "
        "`inconclusive` at 1.07e-03 with the two-solver gate failing beside it. The clean "
        "default request is unchanged at 4596.263924484844 m/s, 49 passed / 0 failed / 2 "
        "not_applicable, escalation_required False. "
        "WHAT IS STILL OPEN, WITH ITS MEASURED MAGNITUDE. Every pinned leg crosses the "
        "propagator with ISOTROPIC media (gold on fused silica at k*h = 3), and the two legs "
        "that carry an anisotropic tensor -- cubic silicon, hexagonal zinc oxide -- are BARE "
        "half-spaces at k*h = 0 with no propagator to cross. An error that bites only when "
        "the LAYER is anisotropic is therefore walked by no pinned leg. Measured: the same "
        "1.0003 factor applied to k*h only for a non-isotropic layer leaves the default "
        "request BIT-IDENTICAL (so it is a distinct code path, not a restatement) and "
        "publishes {'substrate_code': 0, 'layer_code': 2} -- silicon on fused silica -- at "
        "3636.342234 m/s where 3636.282932 is right: 1.63e-05 relative, 15.8 times that "
        "run's own published relative half-width of 1.03e-06, verdict `supported`, 49 passed "
        "/ 0 FAILED, escalation_required False. NO GATE CONSTRAINS THAT. It shares a closure "
        "with the azimuth exclusion immediately above: one reference leg that crosses a "
        "propagator built from an anisotropic medium at a nonzero azimuth closes both. The "
        "record says so on every such run in the `own_case_closed_form_gate` diagnostic.",

        "RESULT_SHA256 ON A RECORD OF THIS ENGINE DEPENDS ON WHETHER THIS ENTRY IS IN "
        "src/engines.py WHEN src/lane.py IS IMPORTED, and until the engine is merged that is "
        "a property of the harness that produced the record rather than of the answer. No "
        "gate can see it. src/lane.py builds ENGINE_PARAM_UNITS over ENGINES at import time "
        "(src/lane.py:288-297), so an ENTRY assigned into engines.ENGINES AFTER `import lane` "
        "contributes none of its 25 unit-carrying parameters to that map and one assigned "
        "BEFORE contributes all 25. MEASURED ON THE DEFAULT REQUEST BOTH WAYS IN ROUND 4: "
        "verdict `supported`, escalation_required False, 51 gates at 49 passed / 0 failed / 2 "
        "not_applicable, value 4596.263924484844 m/s, half_width 0.013860328037935687 m/s and "
        "request_sha256 2a15ca87c464617c9326f421c0f39ce2cd3d02b2d849e5419cc3d72d00964bd8 are "
        "IDENTICAL either way, and contract.verify() passes either way -- but "
        "diagnostics.physlite.checks_run, and the clause of physlite_tier_minus_one_screen's "
        "detail that quotes it, go 12 -> 14, because polarisation_purity then reaches the "
        "PhysLite claim, and that detail is inside the digest. So result_sha256 is "
        "df96d9a1986d1ef5f9e5da9cbe275fec3084bd4bcc848f8bd92114044295da59 with the ENTRY "
        "assigned after and 50d783d7c927e756f034bc53d1afbedbfb21cfaa3a78a72f91cbb7eac68165e5 "
        "with it assigned before. NOTHING PHYSICAL MOVES -- no verdict, no value, no "
        "interval, no gate count -- and the field that moves lives in a gate that is "
        "not_applicable by design and states in its own text that it supports nothing. It is "
        "provenance bookkeeping and it is NOT closed by code: what is done instead is that "
        "the engine's coverage study, studies/saw_layer_thickness_selection, regenerates "
        "every one of its 39 records with the ENTRY assigned BEFORE src/lane.py is imported "
        "-- the configuration merging produces -- and says so with the 12 -> 14 figure in its "
        "RUN_REPORT and in outputs/decision.json::provenance. A reader who replays one of "
        "those records the other way round reproduces every number in it and not its "
        "result_sha256.",

        "NO GATE BOUNDS THE COST OF A LEGAL REQUEST, and the bound that exists is a refusal "
        "in a shared file rather than anything this engine owns. The declared box has no cost "
        "ceiling in it: tracking_steps to 400, velocity_scan_points to 40000 plus a 2x dense "
        "re-scan at every rung, safe_elements_per_wavelength to 400, "
        "safe_substrate_depth_wavelengths to 500 and safe_mesh_levels to 8 are all inside the "
        "HARD bounds, and extrapolating from the 10.5 s the DEFAULT request took in round 4 "
        "that is hours of Stroh work plus a dense Hermitian eigenproblem that does not fit in "
        "memory. What makes it a refusal and not a wrong answer, measured rather than "
        "assumed: src/lane.py's WORKER_TIMEOUT_DEFAULT = 900.0 s kills it, and the worker "
        "contains NO try/except of its own outside _wire.guard_main -- grep-checked in round "
        "4 -- so nothing in it swallows a failure and publishes a derived quantity instead. "
        "No cost gate is offered on purpose: a bar built from the run's own cost is the "
        "bar-from-the-quantity-it-judges defect this engine is otherwise careful about. The "
        "soft bounds (velocity_scan_points 400 to 6000, tracking_steps 4 to 40, "
        "safe_mesh_levels 2 to 4) warn and do not refuse.",
    ],
    "params": {
        # name: (unit, default, hard_lo, hard_hi, soft_lo, soft_hi, description)
        "substrate_code": ("-", 2, 0, SAW_MATERIAL_CODE_MAX, 0, SAW_MATERIAL_CODE_MAX, "half-space material from the shelf in workers/saw_layered_dispersion.py: 0=fused silica, 1=aluminium, 2=silicon (cubic), 3=diamond (cubic), 4=gold, 5=zinc oxide (hexagonal, c along the surface normal, elastic constants only), 6=PMMA"),
        "layer_code": ("-", 0, 0, SAW_MATERIAL_CODE_MAX, 0, SAW_MATERIAL_CODE_MAX, "layer material, same shelf; equal to substrate_code means a homogeneous half-space and the bare Rayleigh problem"),
        "frequency_thickness_product_m_per_s": ("m/s", 500.0, 1e-6, 1e7, 10.0, 2.0e4, "f times h, the only place frequency and layer thickness enter -- neither appears separately in either solver. 500 m/s is a 1 micron film at 500 MHz; the real ceiling is the k*h gate below and not this bound"),
        "propagation_azimuth_deg": ("deg", 0.0, -180.0, 180.0, -90.0, 90.0, "propagation direction inside the surface plane, as a rotation of both crystals about the surface normal. 0 and 45 are mirror-plane directions of a cubic (001) surface and pass; 30 is refused by the mirror gate"),
        "branch_code": ("-", 0, 0, 1, 0, 1, "which branch to publish: 0=fundamental sagittal (Rayleigh, or Sezawa-loaded Rayleigh), 1=fundamental shear-horizontal (Love). The other class's fundamental is published as a secondary either way"),
        "tracking_steps": ("-", 6, 2, 400, 4, 40, "rungs of the frequency-thickness tracking ladder from f*h/tracking_steps up to the request; the tracker exists to make a branch hop visible, and more rungs make its declared step bound easier to satisfy on a steep branch"),
        "max_tracking_step_fraction": ("-", 0.25, 1e-9, 2.0, 0.02, 0.5, "declared bound on the fractional change of the fundamental between neighbouring rungs; exceeding it FAILS the run as inconclusive rather than being smoothed, because a hop and a steep branch are indistinguishable to the tracker"),
        "velocity_scan_points": ("-", 1200, 40, 40000, 400, 6000, "points in the global scan of the guided window at each rung. This is the engine's dominant cost and its dominant risk: two branches inside one cell present as one local minimum. Gold over fused silica at f*h = 155 m/s needs about 3000"),
        "root_residual_tolerance": ("-", 1e-6, 1e-15, 1e-2, 1e-12, 1e-5, "largest smallest-singular-value of the traction block still accepted as a root; the basis is orthonormal so this number is already relative"),
        "min_root_separation_scan_cells": ("-", 3.0, 1.0, 1000.0, 2.0, 10.0, "how many scan cells two neighbouring guided roots must be apart before the scan is trusted to have separated them; below 1 cell the criterion is vacuous"),
        "max_kh": ("-", 60.0, 1e-3, 1.0e4, 5.0, 200.0, "declared ceiling on k*h. The layer propagator's dynamic range is exp(k h |Im p|), about 1e26 at 60, and the SAFE leg needs of order k*h/(2 pi) times elements_per_wavelength elements inside the layer alone"),
        "sublayer_wavenumber_thickness": ("-", 1.0, 1e-3, 20.0, 0.25, 2.0, "k times the thickness of one propagator sublayer; the layer is cut into ceil(k*h / this) pieces with a re-orthonormalisation between them. Above about 20 the per-sublayer exponential overflows a double for a strongly evanescent partial wave"),
        "safe_elements_per_wavelength": ("-", 16.0, 2.0, 400.0, 8.0, 64.0, "quadratic line elements per wavelength in the SAFE leg's depth mesh; the mesh ladder solves this and two coarser-to-finer multiples of it"),
        "safe_substrate_depth_wavelengths": ("-", 6.0, 0.1, 500.0, 3.0, 30.0, "where the SAFE leg truncates and clamps the half-space, in wavelengths. This truncation is the measured origin of the published two-solver spread, so it is the parameter to move if that spread is too wide"),
        "safe_mesh_levels": ("-", 3, 1, 8, 2, 4, "refinement levels of the SAFE depth mesh; published as a diagnostic interval saying which solver the two-method spread belongs to, never as the observable's uncertainty"),
        "method_agreement_tolerance": ("-", 5e-4, 1e-12, 1.0, 1e-5, 2e-2, "relative spread between the two solvers above which the run is inconclusive. This spread IS the published interval, so a failure here is not a narrower error bar, it is the statement that the interval cannot be trusted. READ THE DEFAULT AS A BACKSTOP, NOT AS THE ACHIEVABLE SCALE: measured over ten shelf pairs the spread runs from 2.9e-08 (gold on fused silica, Love branch) through 4.4e-07 (the default case) to 4.0e-05 (fused silica on ZnO), it is dominated by the SAFE leg's clamped truncation depth rather than by either discretisation, and 5e-4 leaves the worst of those about a decade of headroom. The previous default of 5e-3 was four decades above the reference case and was reachable: a 1 percent error in the propagator thickness published a 1.1e-03 error with this gate PASSING at a 1.25e-03 spread. Tighten it toward 1e-5 on an isotropic pair, or raise it if you deepen safe_substrate_depth_wavelengths and still see a wide spread"),
        "isotropic_limit_tolerance": ("-", 1e-6, 1e-16, 1e-2, 1e-12, 1e-5, "relative agreement required between the bare-half-space solver and the isotropic Rayleigh secular equation on fused silica; the measured error is 5.15e-09"),
        "love_limit_tolerance": ("-", 1e-6, 1e-16, 1e-1, 1e-9, 1e-3, "relative agreement required between the 6x6 layered Stroh solver and the Love closed form for gold over fused silica at love_reference_kh. THIS IS THE ENGINE'S ONLY CHECK THAT REACHES THE LAYER PROPAGATOR ON A REQUEST WITH NO CLOSED FORM OF ITS OWN -- the default, layered, anisotropic case -- so its bar is what bounds a geometry or propagator error there. Round 1 and round 2 set it to 1e-04 while the leg achieves 1.09e-08, and those four decades were reachable through the DEFAULT request: MEASURED by asking for 1e-04 explicitly on copies of the worker, a factor 1.0003 on k*h inside the propagator returns `supported`, escalation_required False, 49 passed / 0 FAILED, publishing 4596.176642527243 m/s (1.90e-05 relative, 6.3 published half-widths), and 1.0009 likewise at 4596.002021544765 m/s (5.70e-05, 18.9 half-widths). At the default of 1e-06 both return `inconclusive` naming this gate, at 3.26e-05 and 9.76e-05. MEASURED HEADROOM, because a bar tightened past what the method delivers is a false-failure machine: 1.09e-08 at the shipped love_reference_kh = 3.0, and the worst value the leg returns anywhere in the declared parameter box where it finds the right root is that same 1.09e-08 -- swept over velocity_scan_points 400..40000, root_residual_tolerance 1e-06..1e-02, polarisation_purity 0.5..1.0, sublayer_wavenumber_thickness 1e-03..20 and love_reference_kh 0.05..20 -- so 1e-06 is 92x of headroom. Two corners return the WRONG root and fail at any bar (velocity_scan_points = 40 gives 0.495; love_reference_kh = 50, past the soft ceiling of 10, gives 0.665), and root_residual_tolerance at 1e-09 or below makes the leg mis-select or find nothing, which fails at either bar. Raising it back to 1e-04 re-opens the window above, which is deliberate: the bar is the caller's"),
        "hexagonal_limit_tolerance": ("-", 1e-6, 1e-16, 1e-2, 1e-12, 1e-5, "relative agreement required between the bare-half-space Stroh solver on the shelf's hexagonal row (zinc oxide, c-axis along the surface normal) and the exact transversely-isotropic secular equation for the same constants; the measured error is 2.01e-09. This leg exists because the hexagonal branch of the Voigt map was reachable from substrate_code with no reference covering it: a 3 percent error injected into c13 returned `supported` with zero failed gates and the velocity wrong by 3.96e-04. It is graded like the other exact-solution legs and not like the silicon benchmark, because the reference is the exact root of the same equations and carries no elastic-constant table of its own"),
        "own_case_closed_form_tolerance": ("-", 1e-6, 1e-16, 1e-1, 1e-9, 1e-4, "relative agreement required between the published velocity and a closed form for the CALLER'S OWN request, on the requests that have one -- an isotropic Love case, or layer_code equal to substrate_code on an isotropic row. It is a SEPARATE parameter from love_limit_tolerance on purpose. Round 1 made this gate borrow the pinned Love leg's 1e-04, which was that leg's round-1 and round-2 default -- round 3 tightened the pinned leg to 1e-06 too, so nothing in this engine grades anything at 1e-04 any more -- and three and a half decades too loose here: re-measured in round 4, the gap on a healthy run is 1.87e-09 on the Au/SiO2 Love branch, 1.67e-09 on homogeneous fused silica and 5.95e-09 on homogeneous gold, and the borrowed bar left a reachable window in which a 0.03 percent error in the layer thickness inside the propagator published a 3.81e-05 relative error -- about twice the half-width that run itself published -- as `supported` with zero failed gates. At 1e-6 both that mutation and the 1 percent one fail this gate. The gap it measures is set by how precisely the root is refined -- brentq at xtol 1e-12 on a self-consistent k*h converged to 1e-12 -- and not by velocity_scan_points, which only brackets the root, so it does not drift with the scan. Raise it only if you also raise root_residual_tolerance, which is the parameter that lets a sloppier root through"),
        "love_reference_kh": ("-", 3.0, 0.05, 50.0, 0.5, 10.0, "k*h at which the Love verification leg is evaluated. Below about 0.6 the Love and sagittal fundamentals of that pair come within a few m/s of each other and the leg measures the scan resolution rather than the solver"),
        "published_velocity_tolerance": ("-", 1e-2, 1e-6, 1.0, 1e-3, 5e-2, "relative agreement required against the tabulated silicon (001)/[100] velocity. Deliberately looser than the closed-form legs: the reference is an external benchmark carrying its own elastic-constant set, and the measured deviation of 4.241e-04 is dominated by which c_ij table is used"),
        "localisation_depth_wavelengths": ("-", 6.0, 1e-3, 1000.0, 1.0, 20.0, "slowest substrate partial-wave decay length still accepted as a surface wave, in wavelengths. A branch approaching the limiting velocity delocalises and stops being a surface wave before it stops being a root"),
        "polarisation_purity": ("-", 0.9, 0.5, 1.0, 0.7, 0.999, "energy fraction in one polarisation class required to call a mode that class. Below 0.5 two classes could claim the same mode and the classification stops being a partition; on a mirror-plane direction the measured fractions are 1.000000 and 1e-30"),
        "substrate_c12_override_GPa": ("GPa", 0.0, -2000.0, 2000.0, 0.0, 500.0, "replaces the substrate's shelf c12 (or its Lame lambda, for an isotropic entry); 0 means use the shelf. It is here so the positive-definiteness gate is reachable from a request -- 400 GPa on silicon drives the smallest Voigt eigenvalue to -234 GPa -- and so a what-if on the off-diagonal constant does not need a new shelf row"),
        "scan_density_shift_tolerance": ("-", 1e-7, 1e-16, 1e-1, 1e-9, 1e-4, "how far the fundamental may move when the guided-window scan is re-run at TWICE the requested velocity_scan_points before the scan is declared unresolved. It was a bare 1e-7 literal in the worker until round 3 with no measurement beside it; it is exposed here because it is the tightest bar in the engine relative to what the method delivers, and therefore the one most likely to produce a FALSE failure. MEASURED HEADROOM, round 3, on the reference case: the shift is 1.53e-08, i.e. 6.5x below this bar -- not the decades the other tolerances carry. Raise it toward 1e-6 if a legitimate request fails here, and read a failure as `the scan may not have separated two branches`, which is this engine's dominant risk"),
        "zero_thickness_limit_tolerance": ("-", 1e-3, 1e-16, 1e-1, 1e-9, 1e-2, "relative agreement required between the sagittal fundamental of the LOADED assembly at f*h/10000 and the bare substrate's own Rayleigh root. It was a bare 1e-3 literal in the worker until round 3. MEASURED on the reference case in round 3: the gap is 7.66e-06, about 130x below this bar, so the default is a loose backstop and not a statement of what the h -> 0 limit achieves -- tighten it toward 1e-5 if you want it to bite. What it tests is the h -> 0 continuity of the SUBSTRATE side (the Schur radiation condition, the traction block, the root tracker); it is structurally blind to the layer propagator, because at k*h ~ 1e-4 the propagator is the identity to round-off whatever medium builds it, and that blindness was measured, not assumed"),
        "mirror_symmetry_tolerance": ("-", 1e-9, 1e-16, 1e-2, 1e-12, 1e-6, "largest stiffness component coupling u2 to the sagittal motion, relative to max|C|, still treated as decoupled. Below double precision nothing can pass; at 30 degrees on silicon the measured defect is 0.0664"),
    },
    "observable": ("rayleigh_phase_velocity_m_per_s", "m/s"),
}


SHARED_FILE_EDITS = [
    "src/lane.py: add PHYSLITE_NAMES['saw_layered_dispersion'] = "
    "{'rayleigh_phase_velocity_m_per_s': 'velocity'} because PhysLite's only law that can "
    "touch this answer is the |v| <= c bound on its `velocity` quantity, and without the "
    "rename the Tier -1 screen sees no claim at all and reports not_applicable on every "
    "record. It is an honestly WEAK screen -- a Rayleigh velocity is four km/s and will "
    "never approach c -- and it is worth wiring only because a unit slip or a "
    "non-dimensionalisation left undone is exactly the class of error it would catch, and "
    "because a screen that evaluates nothing is indistinguishable from one that passes.",

    "src/semantics.py: OPTIONAL, and the default is correct without it. An "
    "OUTPUT_SEMANTICS entry for ('saw_layered_dispersion', "
    "'rayleigh_phase_velocity_m_per_s') would let another "
    "engine consume this velocity automatically, but nothing in the registry consumes an "
    "acoustic velocity today -- there is no other elastodynamic engine -- so the "
    "engine-local identity is the right default and adding an entry now would be declaring "
    "a handoff that has no other end. Add it when the second acoustics engine arrives, and "
    "state there that the quantity is a PHASE velocity of the fundamental branch at one "
    "declared frequency-thickness product, which is not interchangeable with a bulk wave "
    "speed or a group velocity.",

    "golden_cases/cases.json: add four cases, because three of the four verdicts this "
    "engine can return are reachable from one-line requests and a case file that only "
    "covers the passing one is not testing the engine. (1) defaults, expect `supported` "
    "with rayleigh_phase_velocity_m_per_s in [4596.0, 4596.6] (measured this round: "
    "4596.263924484844 m/s), 51 gates of which 49 passed, NONE failed and TWO "
    "not_applicable -- `refinement_ladder_is_a_usable_error_estimate` and "
    "`physlite_tier_minus_one_screen`, both of which src/contract.INAPPLICABLE_BY_DESIGN "
    "already lists -- and escalation_required FALSE. The `17 gates passed, ONE "
    "not_applicable` an earlier revision of this entry asked for was measured on a build "
    "with fewer declared parameters and does NOT reproduce; 49 / 0 / 2 out of 51 is what "
    "src/lane.py run_one returns on the file as shipped. "
    "`the_closed_form_for_this_request_is_reproduced` is absent from the gate list on this "
    "case rather than not_applicable, because a layered anisotropic request has no closed "
    "form for the gate to evaluate; a case file that asserts 52 gates here will fail, and "
    "that is the assertion worth pinning. "
    "(2) {'propagation_azimuth_deg': 30} expect `out_of_scope` naming "
    "the_sagittal_plane_is_a_mirror_plane_of_both_media (re-measured in round 3: 37 passed / "
    "1 failed, 0.76 s; azimuth 15 and 60 behave identically). (3) "
    "{'substrate_c12_override_GPa': 400} expect `out_of_scope` naming TWO failed envelope "
    "gates, both_stiffness_tensors_are_positive_definite AND "
    "the_substrate_admits_a_subsonic_guided_window -- re-measured in round 3, 37 passed / 2 "
    "failed, 0.65 s; an earlier revision of this entry named only the first. "
    "(4) {'layer_code': 4, 'substrate_code': 0, 'frequency_thickness_product_m_per_s': 155, "
    "'velocity_scan_points': 200, 'tracking_steps': 4} expect `inconclusive` naming "
    "the_wavenumber_fixed_point_converged -- that is the measured near-degenerate case "
    "described in the worker's docstring and it is the most valuable of the four, because "
    "it is the one where an earlier version of this worker returned a confident wrong "
    "number with every residual perfect.",

    "src/contract.py: NO EDIT IS NEEDED ANY MORE, and this entry is kept to record why the "
    "one that was proposed here last round was withdrawn. The proposal was to add "
    "'the_closed_form_for_this_request_is_reproduced' to INAPPLICABLE_BY_DESIGN (line 345, "
    "beside 'refinement_ladder_is_a_usable_error_estimate'), because that gate reported "
    "not_applicable whenever the caller's request has no closed form -- the ordinary case -- "
    "and a not_applicable numerical gate raises escalation_required unless it is "
    "whitelisted, so every clean run including the reference case came back `supported` with "
    "the flag up. Merging an engine whose healthy path always escalates is shipping flag "
    "fatigue, and the shared-file edit was the wrong end to fix it from: the engine now "
    "emits that gate ONLY on the requests where it can be evaluated. Measured on the "
    "reference case after the change, re-measured in round 3: `supported`, 51 gates, 49 "
    "passed, 0 failed, 2 not_applicable, "
    "escalation_required FALSE, value unchanged at 4596.263924484844 m/s. The cost of doing "
    "it this way is that the record no longer carries a gate-shaped statement that the "
    "confrontation did not happen; that statement now lives in the "
    "`own_case_closed_form_gate` diagnostic on every such run and in a named exclusion "
    "above. The other conditional gate, "
    "`the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity`, is left "
    "OUTSIDE that set deliberately: it is genuinely applicable on the default sagittal "
    "branch and genuinely inapplicable on the Love branch, and on a substrate with no bare "
    "guided root (silicon (001) along [110], reached at propagation_azimuth_deg = 45). It "
    "SHOULD raise escalation_required on those, because a physical check that did not run "
    "has verified nothing, which is what that flag means. Measured, so that nobody is "
    "surprised by it after merging: a clean Love request (layer_code 4, substrate_code 0, "
    "branch_code 1, f*h 600, tracking_steps 20) returns `supported` with 52 gates, 49 "
    "passed, 0 "
    "failed, 3 not_applicable and escalation_required TRUE -- re-measured in round 3, 65.1 s "
    "-- and a clean sagittal request "
    "(the reference case, ZnO, a homogeneous isotropic half-space) returns "
    "escalation_required FALSE. The flag on the Love branch is a real statement about that "
    "branch and not leakage from the fix above; if a future round decides a whole branch may "
    "not carry it, the honest move is a second reference for the h -> 0 Love limit, not a "
    "whitelist entry.",

    "workers/_wire.py: `reference_gate` should return not_applicable for "
    "uncert['kind'] == 'model_discrepancy_interval' exactly as it already does, five lines "
    "earlier, for 'sensitivity_interval' (the `if uncert.get(\'kind\') == "
    "\'sensitivity_interval\'` branch). The reason is the same category error: what the "
    "helper reads as the ladder, ladder_low/ladder_high, is here the two SOLVERS\' "
    "velocities, so 'does the ladder bracket the closed form' is true by construction "
    "whenever either solver is right and the gate cannot fail. Measured: with the layer "
    "propagator\'s k*h inflated by 1 percent the published velocity was wrong by 1.1e-03 "
    "and the helper printed 'passed ... the ladder does bracket the reference'. THIS EDIT IS "
    "NOT APPLIED. This worker works around it by emitting that gate itself with "
    "applicable=False, which is correct for this engine but leaves the same hole open for "
    "any other engine that publishes a model_discrepancy_interval -- "
    "ester_elimination_barrier uses the same convention.",

    "golden_cases/cases.json: a FIFTH case, now that material code 5 has reference "
    "coverage. {'substrate_code': 5, 'layer_code': 0} expect `supported` with "
    "rayleigh_phase_velocity_m_per_s in [2718.4, 2718.7] (measured 2718.566828 m/s, "
    "two-solver spread 4.0e-05 relative, which is the widest of the ten shelf pairs "
    "measured) and hexagonal_half_space_matches_the_transversely_isotropic_secular_equation "
    "passed at 2.01e-09. This is the case that returned a confident wrong number before the "
    "hexagonal leg existed, so it is the one worth pinning.",

    "golden_cases/cases.json: a SIXTH case, pinning the request that used to come back "
    "`contradicted` for a reason it had not measured. {'substrate_code': 2, 'layer_code': 4, "
    "'propagation_azimuth_deg': 45, 'frequency_thickness_product_m_per_s': 800} -- gold on "
    "silicon (001) along [110]. The bare substrate has no guided sagittal root there (the "
    "5085 m/s branch is a pseudo-SAW above the 4674.920 m/s limiting velocity), so "
    "`the_zero_thickness_limit_recovers_the_bare_substrate_rayleigh_velocity` must report "
    "not_applicable NAMING the missing bare root, and the verdict must NOT be "
    "`contradicted`. Re-measured in round 3 through src/lane.py run_one: `inconclusive` with "
    "51 gates, 47 passed, 1 failed, 3 not_applicable and escalation_required True, 41.9 s -- "
    "the one failure is "
    "neighbouring_guided_roots_are_separated_by_more_than_the_scan_spacing, which is "
    "numerical and still refuses to publish, so the request is declined rather than "
    "contradicted. That the abstention is what does the work is also re-measured, by "
    "mutation rather than by memory of an older build: reverting ONLY this gate's "
    "`applicable=(branch_code == 0 and bare_rayleigh is not None)` clause to "
    "`applicable=(branch_code == 0)` on a copy of the shipped worker returns `contradicted` "
    "on the same request, 47 passed / 2 failed, with this gate FAILED and "
    "escalation_required False. Pin the verdict and "
    "that gate's status, not the velocity.",

    "src/lane.py: NO EDIT NEEDED. This entry previously asked for one, on the claim that a "
    "request key which is not a declared parameter is silently dropped and returns a "
    "confident `supported` answer to a question nobody asked. THAT CLAIM WAS FALSE AND IS "
    "WITHDRAWN. src/lane.py:307-320 already emits `no_unknown_parameters` from "
    "envelope_gates(), built from set(params) - set(spec['params']), and a failing envelope "
    "gate routes to out_of_scope. Measured this round through src/lane.py run_one, which is "
    "the entry point a caller uses: the request {'azimuth_deg': 30} returns verdict "
    "`out_of_scope`, verdict_reason 'Outside the declared domain of this engine: "
    "no_unknown_parameters', 30 passed / 1 failed, observable value None, 0.0001 s, and "
    "contract.verify() True. The two `misses' that motivated the original claim were "
    "measured by piping JSON straight into the worker process, which bypasses every "
    "envelope gate; that is a fact about the measuring harness and not about the lane. The "
    "worker is right not to duplicate its own parameter list, and nothing is owed here.",

    "src/artifacts.py: no new artifact kind. This engine consumes no artifact and produces "
    "none; a dispersion CURVE would be a natural artifact kind for it to emit and the "
    "tracking ladder already holds one, but the contract scores a scalar and inventing a "
    "kind that nothing reads would be declaring an interface rather than building one.",
]
