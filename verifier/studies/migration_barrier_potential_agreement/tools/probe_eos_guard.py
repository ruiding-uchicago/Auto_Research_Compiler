"""Does ase's third-order Birch-Murnaghan fit ever SUCCEED with a v0 the worker then
turns into a complex number or an absurd scale? The worker guards eos.fit() only."""
import numpy as np, warnings
from ase.eos import EquationOfState

def probe(label, volumes, energies):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            eos = EquationOfState(list(volumes), list(energies), eos="birchmurnaghan")
            v0, e0, b = eos.fit()
    except Exception as exc:
        print(f"{label}: fit RAISED {type(exc).__name__}: {str(exc)[:80]}")
        return
    ref = float(np.mean(volumes))
    print(f"{label}: fit OK  v0={v0!r}  e0={e0:.6g}  B(eV/A^3)={b:.6g}")
    try:
        scale = float((v0 / ref) ** (1.0/3.0))
        print(f"    relaxed_scale = {scale:.6g}   in-range? {min(volumes)<=v0<=max(volumes)}")
    except Exception as exc:
        print(f"    relaxed_scale RAISED {type(exc).__name__}: {exc}   <-- UNGUARDED in worker")

a = 4.0651
strains = np.linspace(0.96, 1.04, 7)
vols = [(a*s)**3 for s in strains]

# 1. a healthy well
probe("well", vols, [0.5*(v-vols[3])**2/1000.0 - 10 for v in vols])
# 2. a monotonically decreasing E(V): no minimum inside or near the window
probe("monotone-down", vols, [-0.01*v for v in vols])
# 3. monotonically increasing
probe("monotone-up", vols, [0.01*v for v in vols])
# 4. an inverted parabola (a maximum, not a minimum) -- what an isotropic scan of a cell
#    with the wrong shape can look like
probe("maximum", vols, [-0.5*(v-vols[3])**2/1000.0 - 10 for v in vols])
# 5. nearly flat with noise
rng = np.random.default_rng(0)
probe("flat+noise", vols, list(-10 + 1e-6*rng.standard_normal(7)))

# MEASURED OUTPUT, ase 3.27.0, under $PHYSROUTE_UMA_PYTHON:
#
#   well:          fit OK  v0=67.16829775539564   B=+0.0691885 eV/A^3  scale=0.999252
#   monotone-down: fit OK  v0=-199385637.6685135  B=+0.01       eV/A^3  scale=nan
#   monotone-up:   fit OK  v0=-133905247.1031487  B=-0.00999999 eV/A^3  scale=nan
#   maximum:       fit OK  v0=67.16829777066272   B=-0.0691885 eV/A^3  scale=0.999252
#   flat+noise:    fit OK  v0=65.25446272001646   B=+1.33457e-06 eV/A^3 scale=0.98967
#
# NOT ONE OF THE FOUR BAD CASES RAISES. The worker's try/except wraps `eos.fit()` and
# nothing below it, so `the_equation_of_state_fitted` -- the gate the worker's docstring
# says now covers "an E(V) curve the third-order form cannot follow" -- is never emitted
# for any of them. What happens instead:
#
#   monotone: v0 is NEGATIVE, `(v0/ref)**(1/3)` on a numpy float64 returns nan with a
#   RuntimeWarning instead of raising, so relaxed_scale and a0 are nan, the cell is built
#   at nan, and `eos_fit_failed` is False so the run walks straight past the guard.
#
#   maximum: the cell sits at a MAXIMUM of E under isotropic strain -- mechanically
#   unstable under this potential -- and the fit returns a perfectly plausible v0 with a
#   NEGATIVE bulk modulus. relaxed_scale = 0.999. Nothing checks the sign of B0, and
#   `bulk_modulus_is_the_right_size` is declared never to fail a run, so this publishes a
#   barrier with `supported` and one warning.
#
#   flat+noise: v0 is 2.9 % off with B0 = 2e-4 GPa, again a warning at worst.
#
# See FINDINGS/D2_eos_guard_stops_at_the_fit_call.md.
