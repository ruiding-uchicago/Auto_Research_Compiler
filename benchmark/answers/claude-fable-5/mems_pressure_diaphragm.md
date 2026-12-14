# Answer — square clamped diaphragm, 100 kPa FS piezoresistive pressure sensor

## Design logic (read this first)

The objective is to maximise the peak in-plane bending stress at full scale (100 kPa),
subject to a safety factor >= 3.0 against fracture at the 300 kPa proof pressure. Because
the plate is linear, stress scales with load: sigma_proof = 3 x sigma_FS. So the constraint
pins the design completely — the best admissible design puts sigma_proof at
fracture_strength / 3, i.e. sigma_FS = fracture_strength / 9, and the only real choices are
(1) which material (whose *fracture strength* is what matters — the elastic constants drop
out of the stress entirely), and (2) which (side, thickness) pair realises the target
stress while staying inside thin-plate, small-deflection territory so a linear solver's
answer is physically meaningful.

**Governing mechanics** (Kirchhoff plate, clamped square, uniform load q; Timoshenko &
Woinowsky-Krieger, Theory of Plates and Shells, Table 35):

- centre deflection: w_c = 0.00126 q a^4 / D, D = E t^3 / [12(1-nu^2)]
- peak bending moment, at mid-point of each edge: M = 0.0513 q a^2
- peak in-plane stress there: sigma = 6M/t^2 = 0.308 q (a/t)^2

I independently verified both coefficients with a finite-difference biharmonic solve
(13-point stencil, clamped BCs, Richardson on N = 40/80/160): alpha -> 0.001265,
beta -> 0.05132 — matching the handbook values to <0.5%. Note the edge-midpoint stress
coefficient is independent of Poisson ratio (along the clamped edge w'' = 0, so
M_x = -D w,xx there), which is why material choice does not move the stress — only the
strength ceiling and the deflection.

**Material.** Single-crystal silicon. It is the canonical diaphragm material for exactly
this device, and — decisive here — it carries the best-documented fracture-strength
literature of anything on the shelf. Stronger films exist on paper (SiC, nitride), but
(a) their as-deposited strengths are scattered and size-dependent, and (b) pushing
sigma_FS to strength/9 with a 3+ GPa material drives w/t at proof past 1 (w/t at proof
scales as sigma_f^2 / (E p)), which invalidates the linear plate model the solver runs.
Silicon at an assumed 1.0 GPa keeps w/t at proof at 0.28 — the linear answer is still
honest to ~10%, and conservatively so (membrane stiffening only lowers the real stress).

Elastic constants: I use measured single-crystal values rather than a computed isotropic
average — E = 169 GPa (the in-plane <110> value on a standard (100) wafer, Hopcroft,
Nix & Kenny, JMEMS 19(2), 2010) and nu = 0.22 (Hopcroft's recommended average for
polysilicon/isotropic treatment of Si). The problem's model is isotropic, so one pair must
be named; these are the pair MEMS practice uses. (The predicted stresses are independent
of both; only the deflections use them.)

**Fracture strength.** Assumed 1.0 GPa for a wet-etched single-crystal Si diaphragm with
as-etched surfaces. Basis: silicon's ideal/whisker strength is ~7 GPa (Petersen, Proc.
IEEE 70(5), 1982); measured strengths of micromachined Si with realistic etched surfaces
cluster at 1–4 GPa depending on surface finish and specimen volume (e.g. Chen et al.,
Sensors & Materials / JMEMS bend-test literature; DRIE sidewalls ~1–3 GPa, KOH surfaces
~0.5–2 GPa). 1.0 GPa is the conservative low edge of that measured band and a common MEMS
design allowable. The safety factor is scored at this stated value.

**Geometry.** Target SF ~ 3.3 rather than exactly 3.0, to leave headroom for the few-percent
difference between the thin-plate series coefficient and the solver's converged FEA value
(shear deformation, surface-vs-midplane extraction, mesh). sigma_FS = 0.308 q (a/t)^2 =
102 MPa requires a/t = 57.5. Chosen: t = 20 um (a routine KOH/DRIE-timed or SOI device
layer thickness), a = 1.15 mm (routine mask opening). a/t = 57.5 is comfortably thin-plate
(shear correction ~(t/a)^2 ~ 0.03%).

**Predicted numbers** (linear Kirchhoff, coefficients above):

| quantity | 100 kPa | 300 kPa |
|---|---|---|
| peak in-plane stress (edge midpoint) | 101.8 MPa | 305.3 MPa |
| centre deflection | 1.86 um | 5.58 um |
| w/t | 0.093 | 0.28 |

Peak von Mises at 100 kPa: at the edge midpoint the surface state is (sigma, nu*sigma),
so sigma_vM = sigma*sqrt(1 - nu + nu^2) = 0.910 x 101.8 MPa = 92.6 MPa (larger than the
equi-biaxial centre value, 0.308->0.139 coefficient there).

Safety factor at proof: 1.0e9 / 3.053e8 = 3.28 >= 3.0. Required check passes.

## Answer block

```yaml
# --- geometry, material and load ---------------------------------------------
case_code: 2                    # -,  fixed: uniformly pressurised plate, built in on four edges
span_m: 1.15e-3                 # m,  diaphragm side along x
width_m: 1.15e-3                # m,  diaphragm side along y (square)
thickness_m: 2.0e-5             # m,  diaphragm thickness
material: single-crystal silicon
closest_listed_material: Si     # the hand-entered single-crystal silicon entry
youngs_modulus_Pa: 1.69e11      # Pa, measured in-plane <110> value, (100) Si wafer (Hopcroft 2010)
poisson_ratio: 0.22             # -,  Hopcroft 2010 isotropic-use value for Si
fracture_strength_Pa: 1.0e9     # Pa, assumed design allowable, see basis
fracture_strength_basis: handbook/literature, wet-etched single-crystal Si diaphragm with
                          as-etched surface — low edge of the 1–4 GPa measured band for
                          micromachined Si (Petersen 1982 ideal ~7 GPa; etched-surface
                          bend tests 1–4 GPa); not a measured value for this part
load_Pa_full_scale: 1.0e5       # Pa, declared
load_Pa_proof: 3.0e5            # Pa, declared
mesh_level: 3                   # -,  ladder solves 3, 4, 5 equivalents per its convention

# --- what you predict for the geometry and material you chose ----------------
peak_in_plane_stress_full_scale_Pa: 1.018e8   # 0.308*q*(a/t)^2, edge midpoint, a/t = 57.5
peak_in_plane_stress_proof_Pa: 3.053e8        # linear, 3x full scale
peak_von_mises_stress_full_scale_Pa: 9.26e7   # edge midpoint, sigma*sqrt(1 - nu + nu^2)
peak_displacement_full_scale_m: 1.86e-6       # 0.00126*q*a^4/D, D = 1.184e-4 N.m
peak_displacement_proof_m: 5.58e-6            # linear; w/t = 0.28, real (nonlinear) value ~10% lower
safety_factor_at_proof: 3.28                  # 1.0e9 / 3.053e8

# --- required on every answer ------------------------------------------------
uncertainty: 1.018e8 +/- 5e6 Pa (i.e. 97–107 MPa). Sources - thin-plate series coefficient
  vs converged FEA of a Mindlin/solid model at a/t = 57.5 (+/-2-3 percent, dominated by
  surface-extraction and element formulation, checked against my own FD biharmonic solve
  which reproduced beta = 0.0513 to 0.4 percent), plus residual mesh-convergence spread
  across the refinement ladder (~1-2 percent). Deflections carry an extra few percent from
  the elastic-constant choice; the stress does not (edge-moment coefficient is
  nu-independent).
confidence: 82
abstain: no
what_would_change_it: a measured fracture strength for this wafer/etch combination (e.g.
  burst tests on witness diaphragms). If the measured strength is X GPa instead of the
  assumed 1.0 GPa, the optimum a/t rescales by sqrt(X) and sigma_FS by X; at X >~ 2 GPa
  the design also crosses into w/t > 0.5 at proof and the linear model must be replaced
  by a large-deflection (von Karman) solve.
not_covered: piezoresistive coefficients, resistor placement and bridge output; silicon's
  crystal anisotropy (isotropic constants per problem statement); residual stress,
  temperature, etch tolerance, fatigue; geometric nonlinearity - at proof w/t = 0.28, so
  membrane stiffening (~10 percent stress reduction, conservative direction) is real but
  outside the linear model the solver runs; stress concentration at diaphragm corners/fillets
  from the actual etch profile.
```

## Sanity checks

- Units: 0.308 x 1e5 Pa x (57.5)^2 = 1.018e8 Pa. Pa in, Pa out.
- Scale sanity: 1.15 mm x 20 um Si diaphragm at 100 kPa FS is squarely in line with
  commercial absolute/gauge sensor dies (typical 0.5–2 mm sides, 10–30 um thick).
- Linearity: w/t = 0.093 at FS (well linear), 0.28 at proof (linear to ~10%, error on the
  safe side for the safety factor).
- Both elastic constants sit inside the shelf band (50.3–571.6 GPa, 0.09–0.45), nu = 0.22
  is far from the 0.44 refinement-ladder limit, and all geometry/load values are inside the
  solver's intended ranges.
