# Artificial-SEI coating chemistry for a lithium-metal anode

**Selected: Li₂O, on a computed lithium-vacancy migration barrier of 0.219 eV against
LiF's 0.633 eV — seven decades of ionic conductivity at 298 K.**

```
python3 -B run_pipeline.py          # runs four CI-NEBs, ~1 h
python3 -B run_pipeline.py --reuse  # reuses verified retained records
python3 -B verify.py                # re-checks the decision, no solver
```

## The decision

A cell engineer depositing an artificial solid-electrolyte interphase on lithium metal
picks a chemistry and a thickness. This study answers the first and bounds the second.

The flip is the migration barrier, because conductivity goes as exp(−E_mig/kT): at 298 K
every eV of barrier is **16.9 decades** of conductivity, so the 0.414 eV between these two
candidates is worth seven. Nothing in this engine's numerical ladder or in the potential's
own accuracy reaches that far, which is why the ordering is safe even though the absolute
conductivity is not.

| | 2×2×2 | 3×3×3 | ladder drift |
|---|---|---|---|
| **Li₂O** (antifluorite) | 0.2355 eV | **0.2190 eV** | −0.0165 |
| **LiF** (rocksalt) | 0.6746 eV | **0.6330 eV** | −0.0416 |

Both converge monotonically downward as the defect stops seeing its own periodic images.
The gap is **9.95×** the worst drift.

## What this overturns

`studies/battery_cell_eis_codesign` chooses between exactly these two interphases, and its
own coupling module says in its docstring that it *"does not pretend to predict
conductivity or SEI impedance."* What it computes is

```
c_rate = clip(0.5 * (radius_ratio / (4/7) + Δχ / 3.0), 0.5, 1.2)
```

and **both anchors in that expression are LiF's own values**: LiF's cation/anion radius
ratio *is* 4/7 and its Pauling electronegativity difference *is* 3.0. So LiF scores exactly
1.000 by construction, Li₂O scores 0.885, and Li₂O fails that study's ≥0.95 rule. Since
fluorine is the most electronegative element there is, no lithium binary can ever exceed
Δχ = 3.0: **the rule selects LiF against any candidate set that could be put in front of
it.** That is a property of the scoring function, not of the materials.

`verify.py` recomputes those scores from the published expression rather than quoting them,
so the contradiction is reproducible rather than asserted.

Study 6 is not edited. Its `coupling.py` is byte-hashed into its own MANIFEST and into all
four of its retained handoffs, so this study sits beside it as an independent look at the
same decision using a transport property the lane could not compute when study 6 was
written.

## What is *not* decided here

**A thickness.** The areal resistance is linear in an assumed vacancy fraction, and that
fraction is set by deposition rather than by the material — across a defensible 10⁻⁶ to
10⁻² processing window it moves the conductivity by four decades, more than the supercell
ladder and more than the potential's own accuracy. So the study publishes a table, not a
number:

| | σ at x_v = 10⁻⁶ | σ at x_v = 10⁻² | meets 10 Ω·cm² at 1 nm |
|---|---|---|---|
| LiF | 8.0×10⁻¹⁵ S/cm | 8.0×10⁻¹¹ S/cm | **no, at every x_v** |
| Li₂O | 7.0×10⁻⁸ S/cm | 7.0×10⁻⁴ S/cm | **yes, at every x_v** |

The feasibility verdict happens to be x_v-independent for both candidates, which is
stronger than the study needs but is not something it was entitled to assume.

## Claim boundary

A bulk single-crystal vacancy hop on two chemistries. **No grain boundaries, no space
charge, no amorphous phase, no interface with the lithium metal** — and a real deposited
interphase is all four, so the absolute resistances here are far too high for a real film.
The chemistry ranking is what transfers.

**No electronic structure anywhere in this lane**, so the electrochemical stability window
and the electronic leakage current are outside this study entirely. A coating that conducts
lithium beautifully and also conducts electrons is a short circuit, and nothing here would
notice. Li₂O's real weakness against LiF in the literature is exactly that its window is
narrower — this study cannot see it and does not claim to.

A measured activation energy in the intrinsic regime is E_mig + ½E_formation, and for LiF
that Schottky term is about 1.2 eV — an apparent 1.9 eV that no room-temperature experiment
sees. Every real interphase is extrinsic, so E_a = E_mig is the right comparison at 298 K.

## One thing worth knowing about how this was built

The Li₂O cell is spelled out in explicit fractional coordinates rather than requested by
prototype name, because **ase's `fluorite` prototype does not build antifluorite Li₂O**.
Asked for it, that prototype returns lithium on the fcc sites *and* one tetrahedral set,
with oxygen on the other — a structure with Li–Li at 1.9968 Å, shorter than lithium metal's
3.04 Å and exactly equal to its own Li–O distance.

Every downstream symptom followed from that one cell: a "nearest cation neighbour" hop of
1.9968 Å, an interpolated band peaking at **161 eV**, one endpoint taking 293 optimiser
steps and 6223 s to converge while the other never converged at all, and finally a
three-hour timeout with no answer. The structure-sanity gate did not catch it, because
1.9968 Å is 0.92 of the Li–O radius sum — a perfectly ordinary contact. **What was wrong
was the site topology, not the spacing, and a distance check cannot see topology.**

With the cell corrected the same calculation finished in 529 s. That is the failure mode to
watch for when this engine is pointed at a structure generator rather than a database: a
database structure is experimentally refined, but anything built from a prototype name can
silently be a different compound, and every symptom will look like a convergence problem.
