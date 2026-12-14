# S4 -- The barrier-height axis is a convention, and the convention is worth a factor 6

Every ranked row of this study is computed at `image_force_code = 0`: the **zero-field**
barrier, with no Schottky lowering. That is not a default taken for convenience. It is the
convention the engine's own Richardson and Padovani-Stratton reference gates are defined
in, so it is the only setting in which the engine's four verification legs mean what they
say.

Turning the lowering on, at the selected design point:

| | image_force_code = 0 | image_force_code = 1 |
|---|---|---|
| phi_b asked | 0.70 eV | 0.70 eV |
| `barrier_height_used_eV` | 0.700 | **0.48798** |
| rho_c | 3.224777e-07 ohm cm^2 | **5.348780e-08 ohm cm^2** |
| ratio | 1 | **6.029** |

Records: `results/F_convention_and_grid/L_if0_phi700.json` and `L_if1_phi700.json`. Both
are `supported` with every applicable gate passing.

The lowering is 0.212 eV at the selected point, where the peak depletion field is
4.312e+06 V/cm. That is not a correction, it is a third of the barrier.

## Why this is a finding and not a footnote

A barrier height extracted from a measured I-V characteristic **already contains the
image-force lowering**, because the measurement is made at a field. A barrier height from a
photoemission or internal-photoemission measurement, or from a Schottky-Mott estimate, is
closer to the zero-field value. The two differ here by 0.21 eV, and the study's own
measured barrier sensitivity says 20 meV is worth up to 56 % in rho_c.

So the phi_b axis of this study and a literature-quoted phi_b for any metal/semiconductor
pair are **not the same quantity**, and the whole window-edge table
(`outputs/ohmic_window_edges.csv`) is a table of zero-field edges. Reading 0.8320 eV off it
and comparing it against a barrier height fitted from a diode's forward current compares
two different things in the direction that flatters the contact.

This is one of the reasons the study names no metal: the mapping from a metal to a barrier
height requires deciding this convention first, and then requires a pinning model the
engine does not have.
