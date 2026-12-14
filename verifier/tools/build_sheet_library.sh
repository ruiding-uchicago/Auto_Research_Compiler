#!/bin/bash
#
# Build workers/_sheet_library_extra.json from scratch: twenty-four entries, in order.
#
# THIS SCRIPT BUILDS THE HAND-ANNOTATED SIDE FILE ONLY -- sheet codes 2 to 26, the ones a
# person chose, cited and gave a measured lattice constant. The nine thousand imported
# structures on codes 27 upwards and the seven thousand imported channels on codes 14
# upwards are not built here: they come from `tools/fetch_2d_sources.py`, which freezes the
# databases into `data/` with a URL, a date and a sha256, and `tools/build_sheet_shelf.py`,
# which turns those into `workers/_sheet_library_bulk.tsv` and
# `workers/_sheet_library_channels.tsv`. Those two are the shelf; this is the annotation.
#
# This script IS the provenance record for the library. Every entry below says where its
# structure came from and, where one exists, which diffraction measurement its `a_experiment`
# is. Re-running it reproduces the library byte for byte, because every generated cell is
# seeded.
#
#     bash tools/build_sheet_library.sh            # with relaxation (slow, the real thing)
#     FAST=1 bash tools/build_sheet_library.sh     # skip relaxation, for a smoke test
#
# ORDER MATTERS in exactly one place: the MoS2 sulfur vacancy is generated FROM the imported
# MoS2 entry, so MoS2 has to be in the library before it is asked for.
#
# `a_experiment` IS FILLED IN ONLY WHERE IT IS MEASURED. `uma_sheet_adsorption` calls its
# lattice-constant gate the only external check it has that does not rest on somebody else's
# calculation, which is true exactly as long as that field holds a diffraction number. So it
# carries the measured in-plane constant of the layered bulk these monolayers exfoliate from,
# with the crystallographic citation, and is left out entirely for the materials that have no
# layered bulk parent or no measured free-standing monolayer -- antimonene, graphitic ZnO,
# g-C3N4, the MXenes, C2N, graphdiyne, and every generated rGO cell.

set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PHYSROUTE_UMA_PYTHON:-python3}"
RELAX="--relax"
[ "${FAST:-0}" = "1" ] && RELAX="--no-relax"

rm -f workers/_sheet_library_extra.json

entry () { "$PY" tools/sheet_entry.py "$@" --artifact-dir data/sheets --write >/dev/null; }

# ------------------------------------------------------------------ 2DMatPedia imports
# Already DFT-relaxed, so they come in as they are.
entry --import-2dmatpedia 2dm-3150 --code 2  --name "MoS2 monolayer (1H)"  --family tmd \
      --a-experiment 3.1602 --a-source "2H-MoS2, K. D. Bronsema, J. L. De Boer, F. Jellinek, Z. Anorg. Allg. Chem. 540 (1986) 15" --no-relax
entry --import-2dmatpedia 2dm-3409 --code 3  --name "MoSe2 monolayer (1H)" --family tmd \
      --a-experiment 3.2890 --a-source "2H-MoSe2, P. B. James, M. T. Lavik, Acta Cryst. 16 (1963) 1183" --no-relax
entry --import-2dmatpedia 2dm-3749 --code 4  --name "WS2 monolayer (1H)"   --family tmd \
      --a-experiment 3.1532 --a-source "2H-WS2, W. J. Schutte, J. L. De Boer, F. Jellinek, J. Solid State Chem. 70 (1987) 207" --no-relax
entry --import-2dmatpedia 2dm-3594 --code 5  --name "WSe2 monolayer (1H)"  --family tmd \
      --a-experiment 3.2820 --a-source "2H-WSe2, W. J. Schutte, J. L. De Boer, F. Jellinek, J. Solid State Chem. 70 (1987) 207" --no-relax
entry --import-2dmatpedia 2dm-5370 --code 6  --name "MoTe2 monolayer (1H)" --family tmd \
      --a-experiment 3.5182 --a-source "2H-MoTe2, D. Puotinen, R. E. Newnham, Acta Cryst. 14 (1961) 691" --no-relax
entry --import-2dmatpedia 2dm-3203 --code 7  --name "SnS2 monolayer (1T)"  --family chalcogenide \
      --a-experiment 3.6486 --a-source "2H-SnS2 (CdI2 type), B. Palosz, E. Salje, J. Appl. Cryst. 22 (1989) 622" --no-relax
# No measured free-standing in-plane constant: graphitic ZnO is not a layer of wurtzite, and
# the reported graphitic bilayers are substrate-supported.
entry --import-2dmatpedia 2dm-3277 --code 8  --name "ZnO monolayer (graphitic)" --family oxide --no-relax
entry --import-2dmatpedia 2dm-3404 --code 9  --name "phosphorene (black phosphorus monolayer)" --family pnictogen \
      --a-experiment 3.3136 --a-source "black phosphorus, A. Brown, S. Rundqvist, Acta Cryst. 19 (1965) 684; the zigzag axis. The armchair axis of the 2DMatPedia monolayer is 4.57 A against the bulk 4.376, which is the known PBE overestimate in that direction and is left as it is rather than squeezed" --no-relax
# Free-standing antimonene contracts about 4 % from bulk Sb and nobody has measured the
# free-standing sheet, so no measured constant is claimed.
entry --import-2dmatpedia 2dm-3356 --code 10 --name "antimonene (beta, buckled)" --family pnictogen --no-relax
entry --import-2dmatpedia 2dm-3263 --code 11 --name "In2Se3 monolayer (alpha)" --family chalcogenide \
      --a-experiment 4.0250 --a-source "alpha-In2Se3, J. Ye, S. Soeda, Y. Nakamura, O. Nittono, Jpn. J. Appl. Phys. 37 (1998) 4264" --no-relax
entry --import-2dmatpedia 2dm-4745 --code 12 --name "g-C3N4 monolayer (heptazine)" --family nitride --no-relax

# ------------------------------------------------------------------------- prototypes
# 2DMatPedia is built by exfoliating layered bulk Materials Project entries, so a 2-D
# material with no layered bulk parent is simply not in it. These five are that case.
entry --prototype ti3c2o2   --code 13 $RELAX
entry --prototype ti3c2f2   --code 14 $RELAX
entry --prototype ti3c2oh2  --code 15 $RELAX
entry --prototype c2n       --code 16 $RELAX
entry --prototype graphdiyne --code 17 $RELAX

# ------------------------------------------------------- generated: reduced graphene oxide
# The part no database has. A 6x6 graphene cell is the smallest that both clears the guest
# self-image gate for benzene (14.77 A across, 9.8 A of clear space) and divides exactly
# into 1/8 and 1/4 monolayer -- 72 carbons, so 9 and 18 groups.
entry --base graphene --decorate epoxide  --coverage 0.125 --seed 7  --code 18 $RELAX
entry --base graphene --decorate epoxide  --coverage 0.25  --seed 3  --code 19 $RELAX
entry --base graphene --decorate hydroxyl --coverage 0.125 --seed 7  --code 20 $RELAX
entry --base graphene --decorate hydroxyl --coverage 0.25  --seed 11 --code 21 $RELAX
# A carboxyl needs an edge, so this one is a ribbon rather than a sheet: periodic along its
# axis, with vacuum across it inside the same cell.
entry --base graphene --decorate carboxyl --supercell 5 --code 22 $RELAX
# The one entry that does not fully relax. A Stone-Wales pair wants to contract the lattice
# and the cell is held at pristine graphene's, so there is a residual it cannot work off:
# LBFGS stalls at 0.50 eV/A and the FIRE fallback gets it to 0.31, against a 0.05 criterion.
# It ships with `converged: false` on its record rather than being quietly rounded off. The
# geometry is sane (C-C 1.32-1.50 A) and the consuming engine freezes the sheet anyway, so
# it is usable for a physisorption screen -- but it is not a relaxed structure and nothing
# here pretends it is.
entry --base graphene --defect stone-wales --seed 5 --code 23 $RELAX
entry --base graphene --defect monovacancy --seed 2 --code 24 $RELAX

# ------------------------------------------------------------- generated: from an import
# The sulfur vacancy is the actual functionalisation site in thiol-decorated MoS2 sensors,
# so a screen that only sees the pristine basal plane is looking at the wrong surface.
entry --base "mos2-monolayer-1h" --defect chalcogen-vacancy --supercell 4 --seed 1 \
      --code 25 --family tmd_defect $RELAX

# The same 1/8 ML draw with the oxygen on the FAR face. This is not a duplicate: it is the
# only decorated cell `uma_sheet_adsorption` currently returns a supported verdict on.
# Measured, benzene on all four two-sided cells above: the engine's free-relaxation
# cross-check falls into a valley between the oxygens (1.86 A above the highest atom) while
# its rigid scan sits at 2.93 A, the two disagree, and it correctly says `inconclusive` --
# its height convention and its rigid scan both assume a flat sheet. On this one, with a
# clean sp2 face for the guest, all 17 gates pass: -0.3449 eV at 3.288 A against pristine
# graphene's -0.4123 eV at 3.48 A.
entry --base graphene --decorate epoxide --coverage 0.125 --seed 7 --face bottom \
      --code 26 --name "graphene + epoxide 0.125 ML, far face (seed 7)" $RELAX

"$PY" -c "
import sys; sys.path.insert(0, 'workers')
import _sheet_library as library
print(library.summary())
"
