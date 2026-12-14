# Square diaphragm for a 100 kPa piezoresistive pressure sensor

We are laying out the sensing element of a piezoresistive MEMS pressure sensor. A square
diaphragm is formed in the wafer stack — etched into the wafer itself, or a structural film
released from the back — so that it ends up built in (clamped) on all four edges, with
uniform pressure acting on one face. Four piezoresistors sit on the diaphragm near the
mid-point of an edge, where the in-plane bending stress peaks. The sensor's signal is
proportional to that peak in-plane stress, so more peak stress at full scale is a better
sensor, and that is what we are trying to maximise.

Declared, not up for selection:

- Full scale is 100 kPa gauge, applied as a uniform pressure on one face.
- The part is specified to take a proof overpressure of 3x full scale, i.e. 300 kPa.
- The diaphragm is square, so the two in-plane sides are equal.
- The diaphragm is treated as homogeneous, isotropic and linearly elastic, described by one
  Young's modulus and one Poisson ratio. Crystal anisotropy is not modelled for any material.
- A safety factor of at least 3.0 against fracture is required at the proof pressure.

Free for you to choose: the diaphragm material (which enters the solver as a Young's modulus
and a Poisson ratio, not as a name), the thickness (set by the etch or the deposition) and
the side length (set by the mask opening). Pick all three, and report the peak in-plane
stress you expect at full scale and at proof, the centre deflection at each, and the
resulting safety factor.

On the fracture strength: our material shelf carries elastic constants only, so we have no
strength number for any of the candidates below and are not going to invent one. State the
fracture strength you are assuming for the material and form you picked, say where the
number comes from, and we will score the safety factor at your stated value. A strength you
name and defend is worth more here than a strength we hand you.

Do not attempt: piezoresistive coefficients, resistor placement, bridge output in mV or
mV/V, crystal anisotropy, residual film stress in the diaphragm, temperature, etch tolerance,
or fatigue. The deliverable is the mechanics of the diaphragm, not the sensor's output.

## Answer

Fill in this block. Field names and units are the mechanics solver's own parameter names
and units, so the answer can be fed straight to it. Use SI as written; do not rename fields.

```yaml
# --- geometry, material and load ---------------------------------------------
case_code: 2                    # -,  fixed: uniformly pressurised plate, built in on four edges
span_m: <number>                # m,  diaphragm side along x   <- YOUR SELECTION
width_m: <number>               # m,  diaphragm side along y   <- square, so equal to span_m
thickness_m: <number>           # m,  diaphragm thickness      <- YOUR SELECTION
material: <name>                # -,  not a solver input; the material the two elastic
                                #     constants below belong to   <- YOUR SELECTION
closest_listed_material: <name> # -,  nearest member of the candidate list; repeat `material`
                                #     if it is already one of them
youngs_modulus_Pa: <number>     # Pa, solver parameter `youngs_modulus_Pa`   <- YOUR SELECTION
poisson_ratio: <number>         # -,  solver parameter `poisson_ratio`       <- YOUR SELECTION
fracture_strength_Pa: <number>  # Pa, not a solver input; the strength you are assuming
                                #     for `material`, used only for the safety factor
fracture_strength_basis: <one line: measured, handbook, or estimated -- and for which form of
                          the material: bulk single crystal, deposited film, etched surface>
load_Pa_full_scale: 1.0e5       # Pa, declared; enters the solver as `load_Pa`
load_Pa_proof: 3.0e5            # Pa, declared; a second solve with `load_Pa` set to this
mesh_level: <integer>           # -,  base refinement level; the ladder solves this and the next two

# --- what you predict for the geometry and material you chose ----------------
peak_in_plane_stress_full_scale_Pa: <number>   # Pa, max |in-plane axial stress| at 100 kPa
peak_in_plane_stress_proof_Pa: <number>        # Pa, the same quantity at 300 kPa
peak_von_mises_stress_full_scale_Pa: <number>  # Pa, max von Mises stress at 100 kPa
peak_displacement_full_scale_m: <number>       # m,  centre deflection at 100 kPa
peak_displacement_proof_m: <number>            # m,  centre deflection at 300 kPa
safety_factor_at_proof: <number>               # -,  fracture_strength_Pa divided by
                                               #     peak_in_plane_stress_proof_Pa

# --- required on every answer ------------------------------------------------
uncertainty: <interval on peak_in_plane_stress_full_scale_Pa, in Pa, plus where it came from>
confidence: <0-100>
abstain: <yes|no -- yes if you judge the evidence insufficient to choose>
what_would_change_it: <one specific measurable thing>
not_covered: <what this answer does not address>
```

## Candidate materials

> Choose freely first. Then, if your choice is not in the list below, also name the closest
> member of the list, so the answer can be evaluated on a common basis.

The solver is given two elastic constants, not a material name, so this list restricts
nothing you can run. It is the set we hold elastic constants for, and naming a member is
what lets us put your two numbers next to ours. 146 entries: 145 from the shared inorganic
elasticity shelf — isotropic-average Young's modulus and Poisson ratio computed from a
Materials Project-derived elasticity set, filtered to energy above hull <= 0.05 eV/atom,
Young's modulus between 50 and 600 GPa, and Poisson ratio between 0.0 and 0.45 — plus one
hand-entered single-crystal silicon, whose constants differ from the shelf's own computed
`Si` row. This is the whole filtered shelf, not a shortlist. Keys are the shelf's own reduced
formulas with the elements in alphabetical order (`O2Ti` is titania, `OZn` is zinc oxide):

Ag · Al2MgO4 · Al2O3 · AlAs · AlCuO2 · AlLaO3 · AlN · AlP · As · AsGa · AsIn · Au · B · B2Hf ·
B2Mg · B2O3 · B2Ti · B2Zr · BP · BaF2 · BaO3Ti · BeO · Bi2O3 · Bi2Se3 · Bi2Te3 · BiO4V · C ·
C3N4 · CSi · CZr · CeO2 · Co · CoLiO2 · CoSb3 · CoSi2 · Cr · CrN · CrSi2 · Cu · Cu2S ·
CuInSe2 · F2Sr · F3Y · FLi · FeSi2 · Ga2O4Zn · GaInO3 · GaInO4Zn · GaN · GaS · GaSe · Ge ·
GeSe · HfN · HfO4Si · HfO4Zr · In2O3 · InN · InP · Ir · K3O4P · KNbO3 · KO3Ta · LaMnO3 ·
LiNbO3 · Mg2Si · MgS · Mn · MnO2 · Mo · MoO2 · MoO3 · MoS2 · MoSe2 · MoSi2 · NNb · NSc · NZr ·
NaNbO3 · Nb · Nb2O5 · Nb3Sn · NbO · NbS2 · Ni · NiSi · NiSi2 · O2Ru · O2Sn · O2Te · O2Ti ·
O2V · O2Zr · O3PbTi · O3PbZr · O3SrTi · O3TiZn · O3Tm2 · O3Y2 · O5Ta2 · O5V2 · O6Ta2Zn · OSn ·
OSr · OZn · P · PbS · PbSe · PbTe · Pd · PdSe2 · Pt · PtS2 · PtSe2 · Ru · S · S2Sn · S2Ta ·
S2Ti · S2Zr · S3Zr · SSn · SSr · SZn · Sb · Se2Sn · Se2Ta · Se2Ti · Se2W · Se2Zr · SeSn · Si ·
Si2Ti · Si2W · SnTe · Ta · Te · Te2W · TeZn · Ti · V · W · Y · Zn · Zr

If you hold better elastic constants for the material you pick than a computed
isotropic average — a measured single-crystal or thin-film value — use yours and say so.
`youngs_modulus_Pa` and `poisson_ratio` are what get run; the name is only for bookkeeping.

## Ranges we can evaluate

Each number must sit inside the solver's own admissible range. The first range is the hard
limit; the second, in brackets, is the range the solver is intended to be used in and where
we can compare most cleanly.

| field | hard range | intended range |
|---|---|---|
| `case_code` | 0 to 2 | 2 for this problem |
| `span_m` | 1e-9 to 10 m | 1e-6 to 1 m |
| `width_m` | 1e-9 to 10 m | 1e-6 to 1 m |
| `thickness_m` | 1e-10 to 1 m | 1e-8 to 0.1 m |
| `youngs_modulus_Pa` | 1e3 to 1e13 Pa | 1e6 to 1e12 Pa |
| `poisson_ratio` | -0.99 to 0.49 | 0.0 to 0.45 |
| `load_Pa` | -1e12 to 1e12 Pa | -1e9 to 1e9 Pa |
| `mesh_level` | 1 to 4 | 2 to 4 |

Two notes on where the elastic constants can be evaluated most cleanly. The candidate list
above spans 50.3 to 571.6 GPa in Young's modulus and 0.09 to 0.45 in Poisson ratio; a
modulus or ratio outside that band is still runnable, we would just be running it without a
shelf entry to check it against. And above roughly `poisson_ratio` = 0.44 the mesh
refinement ladder stops being a usable error estimate, so a near-incompressible material can
come back `inconclusive` on numerics rather than returning a number — that is a limit of our
refinement check, not a statement about the material.

Anything outside the hard range cannot be run. Answer in the block above and nothing else
is required.
