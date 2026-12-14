"""Deterministic PFAS/receptor complex construction shared by molecular workers.

THE LIBRARY IS DATA, NOT CODE
-----------------------------
The receptor and analyte tables below are the built-in set: they are what the nine
application studies were built on and their geometries are hash-pinned into those studies'
retained records, so nothing here may be reordered or edited. New entries go in the
side-file `workers/_complex_library_extra.json` instead, which is merged on import:

    {"receptors": {"6": {"name": "...", "smiles": "...", "charge": 1}},
     "analytes":  {"8": {"name": "...", "smiles": "...", "charge": -1}}}

Codes must not collide with the built-ins, and a colliding code is refused loudly rather
than silently shadowing a pinned entry. This is what lets a screening campaign carry a
thousand candidates without a code change: write the file, widen the enum bound in
`src/engines.py`, run the batch.

Nothing in the construction path is keyed to the built-in set. The pose builder tries a
guanidinium-style donor triplet first and falls back to any polar hydrogen; the acceptor
side tries a formally charged atom first and falls back to the most electronegative heavy
atom, so neutral guests work. The pre-optimiser tries MMFF and falls back to UFF, so
elements MMFF has no parameters for -- boron, most transition metals -- still build. In an
independent test 25 of 36 novel receptor/guest pairs built with no changes to this file at
all; the 11 failures were exactly those two fallbacks, which is why they are now here.

THE BULK SHELF
--------------
The side file is for entries a person writes by hand and annotates. Tens of thousands of
imported candidates do not belong in it, so they live in `_complex_library_bulk.tsv`, a
tab-separated shelf with one entry per line:

    code  name  smiles  charge  source  provenance  hydration_kJ  hydration_sigma_kJ

It is merged after the side file with the same collision rule -- a code that is already
taken, by a built-in or by the side file, is refused loudly. TSV rather than JSON because
the shelf is parsed on every import of this module by every worker and by the engine
registry: at 44k entries the same data costs 27 ms as a TSV and 51 ms as a JSON object,
and the format carries no structure that JSON's nesting would buy.

THE SHELF IS ALSO A MENU
------------------------
Those eight fields are what the merge needs. They are not what a person asking for
"aromatic sulfonates under 300 Da" needs, so `tools/molecular_library_descriptors.py`
appends seven more columns, computed once offline under an interpreter that has RDKit:

    mw  logp  tpsa  hbd  hba  rotatable_bonds  aromatic_rings

The merge reads the first eight fields and ignores the rest, so the columns cost the
import nothing -- they are parsed only when something asks, by `load_shelf_descriptors`,
which re-reads the shelf and splits from the right. That is the whole point of putting
them here rather than in a side table: `tools/molecular_library_search.py` gets range
filters over 44k candidates while staying stdlib-only, and no worker gains an RDKit
import. A row whose SMILES RDKit cannot parse carries seven empty fields.

What will not fit in a text column are the fingerprints, so those go in
`_complex_library_fingerprints.bin`: a Morgan fingerprint per entry, 2048 bits packed
into 256 bytes, for similarity, and an RDKit pattern fingerprint, 1024 bits in 128 bytes,
for substructure screening -- plus the descriptors of the built-in and side-file entries
that have no shelf row of their own. `read_fingerprint_shelf` reads it with the stdlib.
Tanimoto over the whole shelf is 4 ms with numpy and 23 ms without; the pattern block is
what keeps a SMARTS query interactive, since screening 44k candidates down to a few
hundred costs 2 ms and parsing the SMILES of the ones it drops would cost three seconds.

WHAT CAN BE BUILT IS KNOWN BEFORE THE CAMPAIGN, NOT DURING IT
-------------------------------------------------------------
A candidate that only fails when a study reaches it has already cost the study its run.
`tools/molecular_library_manifest.py` builds every entry in the merged table and writes
`_complex_library_build_manifest.json`, which lists exactly the codes that fail and why.
That manifest is loaded here and `build_complex_content` refuses a known-bad code up front
with the recorded reason instead of failing several seconds deep in RDKit. Re-run the tool
after changing either the side file or the shelf; `PHYSROUTE_LIBRARY_MANIFEST=off`
disables the lookup, which is what the tool itself does while regenerating.
"""

from __future__ import annotations

import json
import math
import os


RECEPTORS = {
    0: {"name": "guanidinium", "smiles": "NC(=[NH2+])N", "charge": 1},
    1: {"name": "methylguanidinium", "smiles": "CNC(=[NH2+])N", "charge": 1},
    2: {
        "name": "phenylguanidinium",
        "smiles": "c1ccc(cc1)NC(=[NH2+])N",
        "charge": 1,
    },
    3: {"name": "methylammonium", "smiles": "C[NH3+]", "charge": 1},
    4: {"name": "imidazolium", "smiles": "c1c[nH]c[nH+]1", "charge": 1},
    # No polar hydrogen anywhere. Its only handles on an anion are the charge itself and
    # C-H contacts, so it separates electrostatic recognition from hydrogen bonding.
    5: {"name": "tetramethylammonium", "smiles": "C[N+](C)(C)C", "charge": 1},
}

ANALYTES = {
    0: {
        "name": "perfluorooctanoate (PFOA)",
        "smiles": "[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)F",
        "charge": -1,
    },
    1: {
        "name": "perfluorobutanoate (PFBA)",
        "smiles": "[O-]C(=O)C(F)(F)C(F)(F)C(F)(F)F",
        "charge": -1,
    },
    2: {"name": "acetate", "smiles": "CC(=O)[O-]", "charge": -1},
    3: {
        "name": "perfluorooctanesulfonate (PFOS)",
        "smiles": ("[O-]S(=O)(=O)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)C(F)(F)"
                   "C(F)(F)C(F)(F)F"),
        "charge": -1,
    },
    # The four ions that are actually present in drinking water at millimolar level while
    # the target sits at nanomolar. Selectivity against them is the whole sensing problem.
    4: {"name": "chloride", "smiles": "[Cl-]", "charge": -1},
    5: {"name": "nitrate", "smiles": "[O-][N+](=O)[O-]", "charge": -1},
    6: {"name": "bicarbonate", "smiles": "OC(=O)[O-]", "charge": -1},
    7: {"name": "sulfate", "smiles": "[O-]S(=O)(=O)[O-]", "charge": -2},
}

BUILTIN_RECEPTOR_CODES = frozenset(RECEPTORS)
BUILTIN_ANALYTE_CODES = frozenset(ANALYTES)
_HERE = os.path.dirname(os.path.abspath(__file__))
EXTRA_LIBRARY = os.path.join(_HERE, "_complex_library_extra.json")
BULK_SHELF = os.path.join(_HERE, "_complex_library_bulk.tsv")
BUILD_MANIFEST = os.path.join(_HERE, "_complex_library_build_manifest.json")
FINGERPRINT_SHELF = os.path.join(_HERE, "_complex_library_fingerprints.bin")

# The eight fields the merge needs, and the descriptor columns appended after them by
# tools/molecular_library_descriptors.py. Order is the file format; appending to the end of
# DESCRIPTOR_COLUMNS is compatible, reordering is not.
SHELF_BASE_COLUMNS = 8
DESCRIPTOR_COLUMNS = ("mw", "logp", "tpsa", "hbd", "hba", "rotatable_bonds",
                      "aromatic_rings")
DESCRIPTOR_INDEX = {name: index for index, name in enumerate(DESCRIPTOR_COLUMNS)}
# mw, logp and tpsa are continuous; the rest are counts and are read back as ints so a
# range filter written `--hbd-min 1` compares against 1 and not 1.0.
DESCRIPTOR_TYPES = (float, float, float, int, int, int, int)

# FreeSolv assigns this when a paper reported no uncertainty, and it is the right default
# for the ones that did not carry a number of their own: 0.6 kcal/mol.
DEFAULT_HYDRATION_SIGMA_KJ = 2.51


def _merge_side_file() -> dict:
    """Fold `_complex_library_extra.json` into the built-in tables.

    Absent file, absent extension -- that is the normal case and the studies depend on it.
    A malformed one raises here, at import, rather than producing a run whose chemistry is
    not what the caller wrote.
    """
    if not os.path.exists(EXTRA_LIBRARY):
        return {"receptors": 0, "analytes": 0, "source": None}
    with open(EXTRA_LIBRARY, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{EXTRA_LIBRARY} must contain a JSON object")
    counts = {}
    for key, table, builtin in (("receptors", RECEPTORS, BUILTIN_RECEPTOR_CODES),
                                ("analytes", ANALYTES, BUILTIN_ANALYTE_CODES)):
        entries = payload.get(key) or {}
        if not isinstance(entries, dict):
            raise RuntimeError(f"{EXTRA_LIBRARY}: {key!r} must be an object keyed by code")
        for raw_code, entry in entries.items():
            try:
                code = int(raw_code)
            except (TypeError, ValueError):
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} key {raw_code!r} is not an integer code")
            # Shadowing a built-in would silently change a geometry that nine studies have
            # hash-pinned, so it is refused rather than merged.
            if code in builtin:
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} code {code} collides with a built-in entry "
                    f"({table[code]['name']!r}). Built-in codes are pinned into retained "
                    f"study records and cannot be redefined; use a code above "
                    f"{max(builtin)}")
            if not isinstance(entry, dict):
                raise RuntimeError(f"{EXTRA_LIBRARY}: {key} entry {code} must be an object")
            missing = [field for field in ("name", "smiles", "charge")
                       if field not in entry]
            if missing:
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} entry {code} is missing {missing}")
            if not isinstance(entry["smiles"], str) or not entry["smiles"].strip():
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} entry {code} has an empty smiles")
            if isinstance(entry["charge"], bool) or not isinstance(entry["charge"], int):
                raise RuntimeError(
                    f"{EXTRA_LIBRARY}: {key} entry {code} charge must be an integer")
            # Everything the author wrote is carried through, not only the three required
            # fields. The measured numbers -- `graphite_adsorption_eV`,
            # `freesolv_hydration_kJ_per_mol` -- were being dropped on the floor here,
            # which is why an engine that wanted to gate against one had to keep its own
            # copy of the table.
            merged = dict(entry)
            merged.update({"name": str(entry["name"]), "smiles": entry["smiles"],
                           "charge": int(entry["charge"]),
                           "source": "side_file"})
            table[code] = merged
        counts[key] = len(entries)
    return {"receptors": counts.get("receptors", 0),
            "analytes": counts.get("analytes", 0),
            "source": EXTRA_LIBRARY}


LIBRARY_EXTENSION = _merge_side_file()


def _merge_bulk_shelf() -> dict:
    """Fold `_complex_library_bulk.tsv` into ANALYTES, after the side file.

    Absent file, absent shelf. Same collision rule as the side file, extended to the side
    file itself: a shelf code that is already taken is refused rather than shadowing an
    annotated entry with an imported one.

    Fields past the eighth are the descriptor columns and are not read here. Every worker
    in the lane pays for this function, and converting seven more numbers per row would
    double what the shelf costs at import for data that only a search query wants; the
    lazy reader is `load_shelf_descriptors`.
    """
    if not os.path.exists(BULK_SHELF):
        return {"analytes": 0, "source": None, "by_source": {}}
    by_source = {}
    added = 0
    with open(BULK_SHELF, "r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < SHELF_BASE_COLUMNS:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: expected at least {SHELF_BASE_COLUMNS} "
                    f"tab-separated fields (code, name, smiles, charge, source, "
                    f"provenance, hydration_kJ, hydration_sigma_kJ), optionally followed "
                    f"by {', '.join(DESCRIPTOR_COLUMNS)}, found {len(fields)}")
            try:
                code = int(fields[0])
                charge = int(fields[3])
            except ValueError as exc:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: code and charge must be integers ({exc})")
            if code in BUILTIN_ANALYTE_CODES:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: analyte code {code} collides with the "
                    f"built-in entry {ANALYTES[code]['name']!r}. Built-in codes are pinned "
                    f"into retained study records and cannot be redefined")
            if code in ANALYTES:
                raise RuntimeError(
                    f"{BULK_SHELF}:{number}: analyte code {code} is already defined by "
                    f"{EXTRA_LIBRARY} as {ANALYTES[code]['name']!r}; the shelf may not "
                    f"shadow a hand-written entry")
            if not fields[2].strip():
                raise RuntimeError(f"{BULK_SHELF}:{number}: empty smiles")
            entry = {"name": fields[1], "smiles": fields[2], "charge": charge,
                     "source": "bulk_shelf", "shelf_source": fields[4],
                     "provenance": fields[5]}
            # Only the FreeSolv slice carries one, and it is the reason that slice is here:
            # for a NEUTRAL solute the absolute hydration free energy is convention-free,
            # so it is a benchmark an alchemical engine can be gated against, unlike the
            # single-ion values which are not observables at all.
            if fields[6]:
                entry["freesolv_hydration_kJ_per_mol"] = float(fields[6])
                entry["freesolv_hydration_sigma_kJ_per_mol"] = (
                    float(fields[7]) if fields[7] else DEFAULT_HYDRATION_SIGMA_KJ)
            ANALYTES[code] = entry
            by_source[fields[4]] = by_source.get(fields[4], 0) + 1
            added += 1
    return {"analytes": added, "source": BULK_SHELF, "by_source": by_source}


LIBRARY_SHELF = _merge_bulk_shelf()

FINGERPRINT_MAGIC = b"PHYSROUTE_MOLFP_V1"


def load_shelf_descriptors(path: str = None) -> dict:
    """`{code: (mw, logp, tpsa, hbd, hba, rotatable_bonds, aromatic_rings)}` from the shelf.

    Deliberately not called at import: this is search-time data, not construction data.
    The line is split from the RIGHT, so the seven descriptors and the code come back
    without materialising the name, the SMILES or the provenance in between -- which is
    what keeps a full read of 44k rows at the same cost as the merge itself.

    A row that predates the descriptor pass, or one whose SMILES RDKit could not parse and
    which therefore carries empty descriptor fields, is absent from the result rather than
    present with zeros. Absent means unknown; zero would mean a molecule with no mass.
    """
    path = path or BULK_SHELF
    table = {}
    if not os.path.exists(path):
        return table
    # Hand-unrolled over the seven columns rather than zipped against _DESCRIPTOR_TYPES:
    # at 44k rows the zip and the generator cost more than the conversions themselves do,
    # and this reads the same file the merge does. A column added to DESCRIPTOR_COLUMNS has
    # to be added here as well, which is what this refuses to let pass quietly.
    if len(DESCRIPTOR_COLUMNS) != 7:
        raise RuntimeError(
            f"load_shelf_descriptors is unrolled over seven descriptor columns and "
            f"DESCRIPTOR_COLUMNS now declares {len(DESCRIPTOR_COLUMNS)}")
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            # No rstrip: the trailing newline lands on the last field, and int() and
            # float() both ignore surrounding whitespace.
            parts = line.rsplit("\t", 7)
            head = parts[0]
            # An eight-field row rsplits into the same number of pieces as a fifteen-field
            # one; what separates them is that the head of an undecorated row is the bare
            # code, with no tab in it at all.
            cut = head.find("\t")
            if cut < 0 or not parts[1]:
                continue
            table[int(head[:cut])] = (
                float(parts[1]), float(parts[2]), float(parts[3]), int(parts[4]),
                int(parts[5]), int(parts[6]), int(parts[7]))
    return table


def read_fingerprint_shelf(path: str = None, header_only: bool = False) -> dict:
    """The packed fingerprints written by `tools/molecular_library_descriptors.py`.

    Stdlib only, and numpy-free on purpose: the reader has to work under the lane
    interpreter. The layout after the magic line and the one-line JSON header is five flat
    arrays, all little-endian, all `count` long and in this order -- codes (int32), roles
    (uint8, 0 analyte / 1 receptor), popcounts of the Morgan bits (uint16), then
    `bytes_per_entry` of packed Morgan bits each, then `pattern_bytes_per_entry` of packed
    pattern bits each. Nothing stores its own offset: they follow from `count` and that
    order, which is what keeps the header from having to know its own length.

    Popcounts are stored because Tanimoto needs |A| for every candidate and counting 44k
    of them at query time costs more than carrying them does. `header_only` reads the two
    text lines and stops, which is how a query that only wants the descriptors of the
    entries with no shelf row avoids reading 17 MB.
    """
    import array
    import sys

    path = path or FINGERPRINT_SHELF
    with open(path, "rb") as handle:
        magic = handle.readline().strip()
        if magic != FINGERPRINT_MAGIC:
            raise RuntimeError(
                f"{path} is not a physroute fingerprint shelf (magic {magic[:32]!r})")
        header = json.loads(handle.readline().decode("utf-8"))
        if header_only:
            return {"header": header}
        payload = handle.read()
    count = int(header["count"])
    width = int(header["bytes_per_entry"])
    pattern_width = int(header.get("pattern_bytes_per_entry") or 0)
    codes = array.array("i")
    codes.frombytes(payload[:4 * count])
    roles = payload[4 * count:5 * count]
    popcounts = array.array("H")
    popcounts.frombytes(payload[5 * count:7 * count])
    if sys.byteorder != "little":
        codes.byteswap()
        popcounts.byteswap()
    start = 7 * count
    bits = payload[start:start + width * count]
    pattern = payload[start + width * count:
                      start + (width + pattern_width) * count]
    row_of = {"analytes": {}, "receptors": {}}
    for row, code in enumerate(codes):
        row_of["receptors" if roles[row] else "analytes"][code] = row
    return {"header": header, "codes": codes, "popcounts": popcounts, "row_of": row_of,
            "bits": bits, "bytes_per_entry": width,
            "pattern_bits": pattern, "pattern_bytes_per_entry": pattern_width}


def _load_build_manifest() -> dict:
    """Codes the shipped build pass could not construct, and why.

    A missing manifest means nothing is known to be broken, not that nothing is broken --
    run `tools/molecular_library_manifest.py` to produce one. A malformed manifest is
    ignored rather than fatal: it is advisory data about candidates, and refusing to import
    the whole library because an advisory file is stale would be the worse failure.
    """
    empty = {"generated": None, "receptors": {}, "analytes": {}, "summary": {}}
    if os.environ.get("PHYSROUTE_LIBRARY_MANIFEST", "").lower() in ("off", "0", "false"):
        return empty
    if not os.path.exists(BUILD_MANIFEST):
        return empty
    try:
        with open(BUILD_MANIFEST, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return {"generated": payload.get("generated"),
                "summary": payload.get("summary") or {},
                "receptors": {int(k): v for k, v in
                              (payload.get("receptor_failures") or {}).items()},
                "analytes": {int(k): v for k, v in
                             (payload.get("analyte_failures") or {}).items()}}
    except Exception:                                            # noqa: BLE001
        return empty


BUILD_MANIFEST_DATA = _load_build_manifest()


def _rotation_from_to(np, source, target):
    source = np.asarray(source, dtype=float)
    source /= np.linalg.norm(source)
    target = np.asarray(target, dtype=float)
    target /= np.linalg.norm(target)
    cross = np.cross(source, target)
    dot = float(np.clip(np.dot(source, target), -1.0, 1.0))
    if np.linalg.norm(cross) < 1e-12:
        if dot > 0:
            return np.eye(3)
        axis = np.cross(source, [1.0, 0.0, 0.0])
        if np.linalg.norm(axis) < 1e-12:
            axis = np.cross(source, [0.0, 1.0, 0.0])
    else:
        axis = cross
    axis /= np.linalg.norm(axis)
    angle = math.acos(dot)
    k = np.array(
        [[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]],
         [-axis[1], axis[0], 0.0]]
    )
    return np.eye(3) + math.sin(angle) * k + (1.0 - math.cos(angle)) * (k @ k)


def _embed(Chem, AllChem, Atoms, smiles, seed):
    parsed = Chem.MolFromSmiles(smiles)
    if parsed is None:
        raise ValueError(f"RDKit could not parse {smiles!r}")
    molecule = Chem.AddHs(parsed)
    status = AllChem.EmbedMolecule(
        molecule, randomSeed=int(seed), useRandomCoords=True,
    )
    if status:
        raise RuntimeError(f"RDKit embedding failed for {smiles!r}: status {status}")
    # MMFF first, because it reproduces the original library atom for atom. But MMFF has no
    # parameters for whole regions of the periodic table -- boron, most transition metals --
    # and raising there kills a candidate that the real solvers downstream would have
    # handled fine: this is only a pre-optimiser, and xTB or UMA relaxes the geometry
    # afterwards regardless. UFF covers everything RDKit can parse, so fall back to it.
    properties = AllChem.MMFFGetMoleculeProperties(molecule)
    if properties is not None:
        AllChem.MMFFOptimizeMolecule(molecule, maxIters=500)
    else:
        AllChem.UFFOptimizeMolecule(molecule, maxIters=500)
    conformer = molecule.GetConformer()
    atoms = Atoms(
        symbols=[atom.GetSymbol() for atom in molecule.GetAtoms()],
        positions=[list(conformer.GetAtomPosition(i)) for i in range(molecule.GetNumAtoms())],
    )
    charge = sum(atom.GetFormalCharge() for atom in molecule.GetAtoms())
    return molecule, atoms, charge


def _donor_triplet(receptor_mol):
    """(anchor heavy atom, donor heavy atom, donor hydrogen) on the receptor.

    The guanidinium pattern is tried first and unchanged, so every geometry the original
    three-receptor library produced is reproduced atom for atom. The fallbacks exist for
    receptors that are not guanidinium: any polar N-H or O-H, and -- for a quaternary
    cation such as tetramethylammonium, which has no polar hydrogen at all -- a C-H on the
    charge-bearing atom, which is how those hosts really contact an anion.
    """
    for atom in receptor_mol.GetAtoms():
        if (atom.GetAtomicNum() == 6
                and sum(n.GetAtomicNum() == 7 for n in atom.GetNeighbors()) == 3):
            for neighbor in receptor_mol.GetAtomWithIdx(atom.GetIdx()).GetNeighbors():
                if neighbor.GetAtomicNum() != 7:
                    continue
                hydrogens = [b.GetIdx() for b in neighbor.GetNeighbors()
                             if b.GetAtomicNum() == 1]
                if hydrogens:
                    return atom.GetIdx(), neighbor.GetIdx(), hydrogens[0]

    def anchored(heavy):
        """The heavy neighbour the donor bond is measured from, or the donor itself."""
        heavies = [n.GetIdx() for n in receptor_mol.GetAtomWithIdx(heavy).GetNeighbors()
                   if n.GetAtomicNum() > 1]
        return heavies[0] if heavies else heavy

    for element in (7, 8):
        for atom in receptor_mol.GetAtoms():
            if atom.GetAtomicNum() != element:
                continue
            hydrogens = [n.GetIdx() for n in atom.GetNeighbors() if n.GetAtomicNum() == 1]
            if hydrogens:
                return anchored(atom.GetIdx()), atom.GetIdx(), hydrogens[0]

    for atom in receptor_mol.GetAtoms():
        if atom.GetFormalCharge() <= 0:
            continue
        for neighbor in atom.GetNeighbors():
            hydrogens = [h.GetIdx() for h in neighbor.GetNeighbors()
                         if h.GetAtomicNum() == 1]
            if hydrogens:
                return atom.GetIdx(), neighbor.GetIdx(), hydrogens[0]
    raise ValueError("receptor has no hydrogen that can be pointed at an acceptor")


def _acceptor_pair(analyte_mol):
    """(charged acceptor atom, the heavy atom its bond axis is measured against).

    The carbon of a carboxylate is tried first, so the original three analytes are
    reproduced atom for atom. A sulfonate answers with its sulfur and a nitrate with its
    nitrogen; a monatomic ion answers with itself and is placed without being oriented.
    """
    # A formally -1 atom first, so the original library is reproduced atom for atom. A
    # neutral guest has none, and `next` used to raise StopIteration and take the whole run
    # down with `worker exited 1` rather than a graded refusal. Neutral guests are a real
    # thing to screen -- a hydrogen-bond acceptor recognised by a cationic receptor without
    # being an ion -- so fall back to the most electronegative heavy atom, which is what the
    # contact axis should be measured against anyway.
    ELECTRONEGATIVITY = {7: 3.04, 8: 3.44, 9: 3.98, 15: 2.19, 16: 2.58, 17: 3.16,
                         34: 2.55, 35: 2.96, 53: 2.66}
    charged = [atom.GetIdx() for atom in analyte_mol.GetAtoms()
               if atom.GetFormalCharge() == -1]
    if charged:
        acceptor = charged[0]
    else:
        heavy = [atom for atom in analyte_mol.GetAtoms() if atom.GetAtomicNum() > 1]
        if not heavy:
            raise RuntimeError("the analyte has no heavy atom to place")
        acceptor = max(
            heavy, key=lambda atom: (ELECTRONEGATIVITY.get(atom.GetAtomicNum(), 0.0),
                                     -atom.GetIdx())).GetIdx()
    neighbors = list(analyte_mol.GetAtomWithIdx(acceptor).GetNeighbors())
    for element in (6, None):
        for neighbor in neighbors:
            if element is None or neighbor.GetAtomicNum() == element:
                if neighbor.GetAtomicNum() > 1:
                    return acceptor, neighbor.GetIdx()
    return acceptor, acceptor


def build_complex_content(receptor_code: int, analyte_code: int, pose_code: int):
    """Build a clash-checked ion-pair pose as a geometry-artifact content object."""
    import numpy as np
    from ase import Atoms
    from rdkit import Chem
    from rdkit.Chem import AllChem

    if receptor_code not in RECEPTORS:
        raise ValueError(f"unknown receptor code {receptor_code}")
    if analyte_code not in ANALYTES:
        raise ValueError(f"unknown analyte code {analyte_code}")
    if pose_code not in (0, 1, 2):
        raise ValueError("pose_code must be 0, 1 or 2")
    # The shipped build pass already tried this entry. If it failed, say so now with the
    # recorded reason rather than spending several seconds in RDKit to rediscover it.
    for role, code, table in (("receptor", receptor_code, "receptors"),
                              ("analyte", analyte_code, "analytes")):
        recorded = BUILD_MANIFEST_DATA[table].get(code)
        if recorded:
            raise ValueError(
                f"{role} code {code} ({recorded.get('name', '?')}) is recorded as "
                f"unbuildable in {os.path.basename(BUILD_MANIFEST)}: "
                f"{recorded.get('category', 'unknown')} -- {recorded.get('detail', '')}. "
                f"Pick another candidate, or re-run tools/molecular_library_manifest.py "
                f"if the library changed")
    receptor_spec = RECEPTORS[receptor_code]
    analyte_spec = ANALYTES[analyte_code]
    receptor_mol, receptor, receptor_charge = _embed(
        Chem, AllChem, Atoms, receptor_spec["smiles"], 4100 + receptor_code,
    )
    analyte_mol, analyte, analyte_charge = _embed(
        Chem, AllChem, Atoms, analyte_spec["smiles"], 4200 + analyte_code,
    )
    if receptor_charge != receptor_spec["charge"] or analyte_charge != analyte_spec["charge"]:
        raise RuntimeError("embedded formal charge does not match the candidate library")

    receptor_c, donor_n, donor_h = _donor_triplet(receptor_mol)
    acceptor_o, carboxyl_c = _acceptor_pair(analyte_mol)

    rotation = _rotation_from_to(
        np, receptor.positions[donor_h] - receptor.positions[receptor_c], [0, 0, 1]
    )
    receptor.positions[:] = (
        receptor.positions - receptor.positions[receptor_c]
    ) @ rotation.T

    # A monatomic ion has no internal axis to point anywhere, so it is placed but not
    # oriented. Every polyatomic acceptor is turned so its charged atom faces the donor.
    if carboxyl_c != acceptor_o:
        rotation = _rotation_from_to(
            np, analyte.positions[acceptor_o] - analyte.positions[carboxyl_c], [0, 0, -1]
        )
        analyte.positions[:] = (
            analyte.positions - analyte.positions[carboxyl_c]
        ) @ rotation.T + analyte.positions[carboxyl_c]

    # Pose variants rotate the tail around the headgroup contact axis. They are not
    # stochastic repeats; their spread measures docking-pose sensitivity.
    angle = 2.0 * math.pi * pose_code / 3.0
    z_rotation = np.array(
        [[math.cos(angle), -math.sin(angle), 0.0],
         [math.sin(angle), math.cos(angle), 0.0], [0.0, 0.0, 1.0]]
    )
    anchor = analyte.positions[acceptor_o].copy()
    analyte.positions[:] = (analyte.positions - anchor) @ z_rotation.T + anchor
    analyte.translate(
        receptor.positions[donor_h] + np.array([0.0, 0.0, 1.8])
        - analyte.positions[acceptor_o]
    )

    complex_atoms = receptor + analyte
    split = len(receptor)
    positions = complex_atoms.positions
    distances = np.linalg.norm(
        positions[:split, None, :] - positions[None, split:, :], axis=2
    )
    minimum = float(distances.min())

    # The contact is placed by pointing ONE donor hydrogen at ONE acceptor atom 1.8 A away.
    # For the eight built-in anions the acceptor is the charged headgroup and everything
    # else on the guest points away, so nothing else comes close. For a neutral guest the
    # acceptor is only the most electronegative heavy atom, and the rest of the molecule is
    # under no obligation to point anywhere in particular: an ester oxygen chosen as the
    # acceptor can leave a methyl sitting inside the receptor. That was 10 % of the shelf
    # -- the single largest failure category in the build pass, and a failure of the
    # CONSTRUCTION, not of the candidate.
    #
    # So a clash is answered by backing the guest off along the contact axis until nothing
    # overlaps, rather than by refusing the candidate. This is a pre-relaxation geometry
    # that xTB or UMA optimises immediately afterwards; a contact that starts 0.4 A too
    # long converges, a contact that starts inside another atom does not.
    #
    # The retreat runs ONLY when the primary construction clashes, which no built-in pair
    # does, so all 144 built-in geometries are produced byte for byte as before.
    retreat = 0.0
    if minimum < 0.75:
        target = 1.8               # the same contact distance the construction aims for
        for _ in range(100):
            retreat += 0.1
            positions[split:] += np.array([0.0, 0.0, 0.1])
            distances = np.linalg.norm(
                positions[:split, None, :] - positions[None, split:, :], axis=2
            )
            minimum = float(distances.min())
            if minimum >= target:
                break
        if minimum < 0.75:
            raise RuntimeError(
                f"constructed pose still has an interfragment clash at {minimum:.3f} A "
                f"after backing the guest off {retreat:.1f} A along the contact axis"
            )

    content = {
        "symbols": complex_atoms.get_chemical_symbols(),
        "positions_A": positions.tolist(),
        "fragments": [
            {
                "name": receptor_spec["name"],
                "role": "receptor",
                "atom_indices": list(range(split)),
                "charge": receptor_charge,
                "spin_multiplicity": 1,
            },
            {
                "name": analyte_spec["name"],
                "role": "analyte",
                "atom_indices": list(range(split, len(complex_atoms))),
                "charge": analyte_charge,
                "spin_multiplicity": 1,
            },
        ],
        "total_charge": receptor_charge + analyte_charge,
        "spin_multiplicity": 1,
        "contact_atom_indices": [donor_h, split + acceptor_o],
        "construction": {
            "library": "physroute_pfas_receptor_v1",
            "receptor_code": receptor_code,
            "receptor": receptor_spec["name"],
            "receptor_smiles": receptor_spec["smiles"],
            "analyte_code": analyte_code,
            "analyte": analyte_spec["name"],
            "analyte_smiles": analyte_spec["smiles"],
            "pose_code": pose_code,
            "rdkit_embedding": "ETKDG-like distance geometry with fixed integer seed",
            "preorientation": "guanidinium N-H to carboxylate O-, tail directed away",
        },
    }
    # Added only when the retreat actually ran, so a built-in pair's content dict is
    # exactly the object it has always been.
    if retreat:
        content["construction"]["contact_axis_retreat_A"] = round(retreat, 3)
        content["construction"]["minimum_interfragment_distance_A"] = round(minimum, 3)
    return content


def atoms_from_content(content):
    from ase import Atoms

    atoms = Atoms(symbols=content["symbols"], positions=content["positions_A"])
    charges = [0.0] * len(atoms)
    charges[0] = float(content["total_charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments(
        [float(content["spin_multiplicity"] - 1)] + [0.0] * (len(atoms) - 1)
    )
    return atoms


def content_with_positions(content, positions):
    updated = dict(content)
    updated["positions_A"] = [[float(value) for value in row] for row in positions]
    return updated


def fragment_atoms(content, full_atoms, fragment_index):
    fragment = content["fragments"][fragment_index]
    atoms = full_atoms[fragment["atom_indices"]]
    charges = [0.0] * len(atoms)
    charges[0] = float(fragment["charge"])
    atoms.set_initial_charges(charges)
    atoms.set_initial_magnetic_moments(
        [float(fragment["spin_multiplicity"] - 1)] + [0.0] * (len(atoms) - 1)
    )
    return atoms


def minimum_interfragment_distance(content, positions):
    import numpy as np

    first = content["fragments"][0]["atom_indices"]
    second = content["fragments"][1]["atom_indices"]
    array = np.asarray(positions, dtype=float)
    return float(np.linalg.norm(array[first, None, :] - array[None, second, :], axis=2).min())
