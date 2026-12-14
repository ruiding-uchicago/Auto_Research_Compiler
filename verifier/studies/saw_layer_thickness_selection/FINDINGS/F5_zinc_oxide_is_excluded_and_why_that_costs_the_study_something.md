# F5. Zinc oxide is excluded, and the exclusion costs this study the one film a SAW
# engineer would ask about first

WHAT WAS EXCLUDED. Material code 5 -- zinc oxide, c-axis along the surface normal, the only
hexagonal row on the engine's shelf -- was excluded from the candidate set before the first
job ran, as layer AND as substrate. No record in this study uses it; the verification tool
searches every record's `request.supplied` for the code and fails if it appears.

REASON 1: THE HEXAGONAL BRANCH WAS WRONG-SILENT WHEN THE ENGINE WAS REVIEWED. The reviewer
injected a 3 % error into ZnO's c13 and ran {substrate_code: 5, layer_code: 0}: verdict
`supported`, ZERO failed gates, velocity wrong by 3.96e-04 relative -- 26x that run's own
published half-width. Two structural reasons it was not caught: the SAFE cross-check
consumes the same `Medium` objects, so it shares the Voigt map and is blind to a tensor
error, and the pinned reference legs at the time exercised only the isotropic and cubic
branches. A fourth leg was added in response -- the exact transversely-isotropic secular
equation on the same shelf row, graded at `hexagonal_limit_tolerance` -- and it passes on all
39 records here, re-measured after the round-3 regeneration: 2.51e-09 (the deep-truncation
validation run) to 5.65e-09 (the PMMA dense probe), median 3.35e-09, against a declared
1e-06. So the MAP is now guarded. What it does not do is
check the constants: the reference reads the same shelf c_ij as scalars, and ZnO's
`published_surface_wave_m_per_s` on the shelf is 0.0, so the external benchmark comparison is
`not_applicable` for that row. The cubic row has a tabulated velocity to miss by 4.24e-04;
the hexagonal row has nothing.

REASON 2: THE PHYSICS THAT MAKES ZnO WORTH DEPOSITING IS NOT IN THIS ENGINE. ZnO is the
canonical SAW film because it is piezoelectric: a ZnO-on-Si delay line exists so that an
interdigital transducer on a non-piezoelectric substrate can launch a wave at all, and what
the designer buys is the coupling coefficient K^2. This engine is purely elastic -- no
electrostatics, no free or shorted surface condition, no K^2 -- so the velocity it returns
for ZnO is the velocity of the elastic problem, which is measurably not the velocity of a
ZnO device (piezoelectric stiffening alone moves it). Selecting a ZnO thickness on this
engine would be selecting on the wrong physics even if every tensor digit were right.

WHAT THE EXCLUSION COSTS. This is the honest debit entry. A silicon SAW delay line with a
fused-silica or gold film is not a device anyone builds, because nothing on that surface can
launch the wave; the real version of this design problem is a piezoelectric film (ZnO or
AlN) on silicon, and the thickness choice there trades velocity against K^2. What this study
is therefore about is the DISPERSION half of that choice, on films the engine's reference
legs actually cover, with the coupling half declared absent. Read it as a mass-loading and
thickness-tolerance result, which is real and re-derivable, and not as a film selection for a
shippable transducer.

WHAT WOULD LIFT THE EXCLUSION. A tabulated free-surface Rayleigh velocity shelved for the
hexagonal row -- so the external benchmark leg becomes applicable to it, as it already is for
silicon -- would answer reason 1. Reason 2 needs piezoelectric coupling in the engine, which
is a different engine.
