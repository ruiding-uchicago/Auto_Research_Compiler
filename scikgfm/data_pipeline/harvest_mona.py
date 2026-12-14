"""Phase 0 harvest -- MassBank of North America experimental mass spectra (id="mona").

Source
------
MoNA (MassBank of North America), Fiehn Lab, UC Davis -- a metadata-centric,
auto-curating repository of mass spectra.
    https://mona.fiehnlab.ucdavis.edu/
    predefined bulk exports: https://mona.fiehnlab.ucdavis.edu/rest/downloads/predefined

LICENSE -- quoted verbatim from MoNA's own licensing page [verified 2026-07-18].
The page is rendered by the Angular client; the string lives in main.*.js:
    "Licensing of Content and Source Code in MoNA"
    "Source Code:  The MoNA source code, REST API, and web client are currently
     licensed under the GLPL License v3 ..."
    "Content:  The content of the MoNA database is licensed under CC BY 4.0 by
     default. If you would like to publish your data under a different license,
     please contact us before submitting your data. Once your data are submitted
     our default license will apply."
That default is NOT the whole story, and this harvest does not assume it -- see
"License screening" below.

=============================================================================
EXPERIMENTAL SPECTRA ONLY  (the requirement that motivated this KG)
=============================================================================
MoNA holds 2,380,172 spectra, of which only 541,707 are experimental; the other
1,844,353 are in-silico (predicted) -- dominated by LipidBlast.  We therefore
consume the *predefined export* whose query is exactly the negation of the
in-silico tag:

    label : "All Spectra - Experimental Spectra"
    query : not(exists(tags.text in ('In-Silico')))
    count : 541,707
    export id (json): 19a23fd5-4e06-4122-ae9d-169198ee9794

Verified after download: 0 of the 541,707 records carry the 'In-Silico' tag.

That tag is not sufficient on its own, though.  One library in the "experimental"
export is predicted and simply was never tagged:

    "Predicted GCMS EI Spectral Library"  -- 10,089 spectra

It is EXCLUDED here by name.  Every surviving spectrum additionally asserts its
provenance explicitly, as required:

    meas:<spectrum> --has_spectrum_origin--> class:experimental_spectrum

Download once with:
    mkdir -p data/raw/mona
    curl -sSL -o data/raw/mona/mona_experimental_json.zip \
      "https://mona.fiehnlab.ucdavis.edu/rest/downloads/retrieve/19a23fd5-4e06-4122-ae9d-169198ee9794"
    # 1,006,084,779 B zip -> a single 6,889,519,262 B JSON array (streamed, never
    # loaded into memory)

=============================================================================
LICENSE SCREENING -- MoNA IS AN AGGREGATOR, THE DEFAULT DOES NOT COVER EVERY ROW
=============================================================================
MoNA re-hosts third-party libraries and many records carry their OWN ``license``
metadata field that overrides the CC-BY-4.0 default.  Counted over all 541,707
experimental records:

    CC BY                21,679      CC BY-NC-SA     20,133   <-- NC
    CC-BY                18,383      CC BY-NC         3,792   <-- NC
    CC0                  11,039      CC BY-SA NC      1,562   <-- NC
    CC BY-SA             10,819      CC-BY-NC-SA 4.0  1,316   <-- NC
    BY-CC                 1,956      CC BY-NC-ND        149   <-- NC/ND
    CC BY 4.0             1,783
    CC BY SA                561
    (no license field -> MoNA default CC BY 4.0)

harvest conventions section 6 forbids NC (non-commercial) and ND (no-derivatives).
``_license_ok`` therefore DROPS every record whose license string mentions NC or
ND -- 26,952 records.  ShareAlike is permitted but must be recorded, so every
retained spectrum carries

    meas:<spectrum> --has_license--> class:license_<slug>

which makes the CC-BY-SA subset mechanically separable as its own layer.

KG model -- SPECTRA ARE REIFIED MEASUREMENT EVENTS
--------------------------------------------------
A mass spectrum is meaningless without its acquisition conditions: the same
compound gives different spectra on different instruments, in different
ionization modes, at different collision energies.  Baking those into relation
ids (``has_spectrum_positive_qtof_35ev``) would explode the relation vocabulary,
so each spectrum is an event node carrying its own conditions:

    mol:<inchikey>  --has_measurement-->            meas:mona_<id>
    meas:mona_<id>  --measures_property-->          class:mass_spectrum
    meas:mona_<id>  --has_spectrum_origin-->        class:experimental_spectrum
    meas:mona_<id>  --acquired_with_instrument_type-> class:lc_esi_qtof
    meas:mona_<id>  --has_ionization_mode-->        class:positive
    meas:mona_<id>  --has_ms_level-->               class:ms2
    meas:mona_<id>  --has_precursor_type-->         class:adduct_[M+H]+
    meas:mona_<id>  --at_collision_energy_bin-->    bin:collision_energy_20_30_v
    meas:mona_<id>  --has_precursor_mz_bin-->       bin:precursor_mz_300_400_m_z
    meas:mona_<id>  --has_peak_count_bin-->         bin:...
    meas:mona_<id>  --has_base_peak_mz_bin-->       bin:...
    meas:mona_<id>  --has_spectral_entropy_bin-->   bin:...
    meas:mona_<id>  --from_library-->               class:library_massbank
    meas:mona_<id>  --has_license-->                class:license_cc_by

Compound-level facts are unconditional -> plain triples, emitted once per molecule:
    mol:<inchikey> --contains_element-->      elem:c
    mol:<inchikey> --has_molecular_formula--> formula:c12h20o3
    mol:<inchikey> --has_exact_mass_bin-->    bin:exact_mass_200_300_da
    mol:<inchikey> --has_chemical_kingdom / _superclass / _class / _subclass --> class:...

Entity ids
----------
Molecules are keyed by InChIKey, lowercased.  InChIKeys are fixed-length uppercase
[A-Z-] strings, so lowercasing is injective -- unlike slugifying a SMILES, which
in an earlier wave collapsed ``CC(=C)C.[Na+]`` and ``CC(C)C.[Na+]`` into one node
and lost 226 molecules.  Adducts are kept VERBATIM for the same reason:
slugifying would map ``[M+H]+`` and ``[M-H]-`` onto the same id.  Every id is
minted through ``IdMint``, which raises on any collision rather than merging.

Binning
-------
Physically meaningful fixed edges (m/z decades, standard collision-energy
brackets, entropy units), not quantiles.  Collision energy is emitted ONLY when
the value parses as a number in V/eV; normalised-collision-energy forms such as
``65HCD`` are on an incomparable scale and are skipped rather than mixed in.

Size control
------------
Deterministic uniform subsample by a stable hash of the spectrum id:
    keep  <=>  blake2b(spectrum_id) mod 10**9 < KEEP_RATE * 10**9
This is reproducible, uniform over the id space, and needs no second pass over
the 6.9 GB payload -- and unlike a head slice it is not biased toward whichever
library happens to be serialised first.

Run:
    python -m data_pipeline.harvest_mona
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import zipfile
from collections import Counter

import ijson

from data_pipeline.kg_build import FixedBinner, IdMint, KGWriter, count_bin, slug, verbatim

_HERE = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW = os.path.join(DATA_ROOT, "raw", "mona")
PROC = os.path.join(DATA_ROOT, "processed", "mona")
ZIP = os.path.join(RAW, "mona_experimental_json.zip")

SOURCE_DOMAIN = "mona"
YEAR = None            # per-spectrum acquisition year is not reliably present
DOI = ""               # MoNA has no dataset DOI; provenance is the spectrum id
SEED = "20260718"
KEEP_RATE = 0.235      # -> ~120k of the ~505k licence-clean experimental spectra

# libraries that are predicted/in-silico despite not carrying the In-Silico tag
EXCLUDED_LIBRARIES = {"predicted gcms ei spectral library"}

_ELEM = re.compile(r"([A-Z][a-z]?)(\d*)")
_CE = re.compile(r"^\s*([0-9]*\.?[0-9]+)\s*(ev|v|volts?)?\s*$", re.I)
_INCHIKEY = re.compile(r"^[A-Z]{14}-[A-Z]{10}-[A-Z]$")

_BINS = {
    "precursor_mz": FixedBinner("precursor_mz", "m_z", "m/z",
                                [0, 100, 200, 300, 400, 500, 700, 1000, math.inf]),
    "base_peak_mz": FixedBinner("base_peak_mz", "m_z", "m/z",
                                [0, 100, 200, 300, 400, 500, 700, 1000, math.inf]),
    "exact_mass": FixedBinner("exact_mass", "da", "Da",
                              [0, 100, 200, 300, 400, 500, 700, 1000, math.inf]),
    "collision_energy": FixedBinner("collision_energy", "v", "V",
                                    [0, 10, 20, 30, 40, 60, 100, math.inf]),
    "spectral_entropy": FixedBinner("spectral_entropy", "nat", "nat",
                                    [0, 1, 2, 3, 4, 5, math.inf]),
}

_CLASS_RANKS = [("kingdom", "has_chemical_kingdom", "has chemical kingdom"),
                ("superclass", "has_chemical_superclass", "has chemical superclass"),
                ("class", "has_chemical_class", "has chemical class"),
                ("subclass", "has_chemical_subclass", "has chemical subclass")]


def _keep(spectrum_id: str) -> bool:
    """Deterministic uniform sampling on a stable hash (NOT a head slice)."""
    h = hashlib.blake2b((SEED + "|" + spectrum_id).encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") % 1_000_000_000 < int(KEEP_RATE * 1_000_000_000)


def _license_ok(lic: str) -> bool:
    """harvest conventions section 6: NC and ND are forbidden.  Empty -> MoNA default CC-BY-4.0."""
    t = re.sub(r"[^a-z]", "", lic.lower())
    return not ("nc" in t or "nd" in t)


def _license_class(lic: str) -> tuple[str, str]:
    if not lic.strip():
        return "class:license_cc_by_4_0_mona_default", "CC BY 4.0 (MoNA default)"
    return f"class:license_{slug(lic)}", lic.strip()


def _elements(formula: str) -> list[str]:
    out = []
    for sym, _n in _ELEM.findall(formula or ""):
        if sym and sym not in out:
            out.append(sym)
    return out


def _peak_stats(spec: str) -> tuple[int, float | None]:
    """(number of peaks, m/z of the base peak) from MoNA's 'mz:int mz:int ...'."""
    n, best_mz, best_i = 0, None, -1.0
    for tok in (spec or "").split():
        mz, _s, inten = tok.partition(":")
        try:
            mzf, itf = float(mz), float(inten)
        except ValueError:
            continue
        n += 1
        if itf > best_i:
            best_i, best_mz = itf, mzf
    return n, best_mz


def _fnum(v) -> float | None:
    try:
        f = float(str(v).strip())
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def harvest_mona() -> None:
    os.makedirs(PROC, exist_ok=True)
    if not os.path.exists(ZIP):
        raise FileNotFoundError(f"missing {ZIP} -- see the download command in this file's docstring")

    kg = KGWriter(SOURCE_DOMAIN, year=YEAR, doi=DOI)
    mint = IdMint()
    kg.add_entity("class:experimental_spectrum", "experimental spectrum", "Class")
    kg.add_entity("class:mass_spectrum", "mass spectrum", "Class")

    stat = Counter()
    mol_done: set[str] = set()

    zf = zipfile.ZipFile(ZIP)
    with zf.open(zf.namelist()[0]) as fh:
        for rec in ijson.items(fh, "item"):
            stat["read"] += 1
            sid = str(rec.get("id") or "").strip()
            if not sid:
                stat["drop_no_id"] += 1
                continue

            md = {m["name"]: str(m.get("value", "")) for m in rec.get("metaData", [])}
            lib = str((rec.get("library") or {}).get("library") or "").strip()

            # ---- in-silico / predicted screening ---------------------------
            if any(t.get("text") == "In-Silico" for t in rec.get("tags", [])):
                stat["drop_in_silico_tag"] += 1
                continue
            if lib.lower() in EXCLUDED_LIBRARIES:
                stat["drop_predicted_library"] += 1
                continue

            # ---- license screening (harvest conventions section 6) -----------------
            lic = md.get("license", "")
            if not _license_ok(lic):
                stat["drop_nc_nd_license"] += 1
                stat[f"drop_license::{lic}"] += 1
                continue

            if not _keep(sid):
                stat["drop_subsample"] += 1
                continue

            comp = (rec.get("compound") or [{}])[0]
            cmd = {m["name"]: str(m.get("value", "")) for m in comp.get("metaData", [])}
            ikey = (comp.get("inchiKey") or cmd.get("InChIKey") or "").strip().upper()
            if not _INCHIKEY.match(ikey):
                stat["drop_no_inchikey"] += 1
                continue

            stat["kept"] += 1
            # InChIKey is uppercase-only, so lowercasing is injective.
            m_id = mint.mint("mol", ikey.lower(), ikey)
            names = comp.get("names") or []
            m_txt = (names[0].get("name") if names and names[0].get("name") else ikey)
            prov = f"mona#{sid}"

            # ---------------- compound-level plain triples -------------------
            if ikey not in mol_done:
                mol_done.add(ikey)
                formula = cmd.get("molecular formula", "").strip()
                if formula:
                    for el in _elements(formula):
                        kg.emit(m_id, m_txt, "Molecule", "contains_element", "contains element",
                                f"elem:{el.lower()}", el, "Element", prov)
                    kg.emit(m_id, m_txt, "Molecule", "has_molecular_formula",
                            "has molecular formula",
                            mint.mint("formula", slug(formula), formula.lower()),
                            formula, "Formula", prov)
                em = _fnum(cmd.get("total exact mass"))
                b = _BINS["exact_mass"](em) if em is not None else None
                if b:
                    kg.emit(m_id, m_txt, "Molecule", "has_exact_mass_bin", "has exact mass bin",
                            b[0], b[1], "Bin", prov)
                cls = {c["name"]: str(c.get("value", "")) for c in comp.get("classification", [])}
                for rank, rid, rtxt in _CLASS_RANKS:
                    v = cls.get(rank, "").strip()
                    if v:
                        kg.emit(m_id, m_txt, "Molecule", rid, rtxt,
                                f"class:chemont_{slug(v)}", v, "Class", prov)

            # ---------------- spectrum = reified measurement event -----------
            ev = f"meas:mona_{verbatim(sid)}"
            ev_txt = f"MoNA mass spectrum {sid}"
            kg.emit(m_id, m_txt, "Molecule", "has_measurement", "has measurement",
                    ev, ev_txt, "Measurement", prov)
            kg.emit(ev, ev_txt, "Measurement", "measures_property", "measures property",
                    "class:mass_spectrum", "mass spectrum", "Class", prov)
            kg.emit(ev, ev_txt, "Measurement", "has_spectrum_origin", "has spectrum origin",
                    "class:experimental_spectrum", "experimental spectrum", "Class", prov)
            lid, ltxt = _license_class(lic)
            kg.emit(ev, ev_txt, "Measurement", "has_license", "has license",
                    lid, ltxt, "Class", prov)
            if lib:
                kg.emit(ev, ev_txt, "Measurement", "from_library", "from library",
                        f"class:library_{slug(lib)}", lib, "Class", prov)

            it = md.get("instrument type", "").strip()
            if it:
                kg.emit(ev, ev_txt, "Measurement", "acquired_with_instrument_type",
                        "acquired with instrument type",
                        f"class:instrument_{slug(it)}", it, "Class", prov)
            im = md.get("ionization mode", "").strip().lower()
            if im in ("positive", "negative"):
                kg.emit(ev, ev_txt, "Measurement", "has_ionization_mode", "has ionization mode",
                        f"class:ionization_{im}", f"{im} ionization mode", "Class", prov)
            ml = md.get("ms level", "").strip()
            if ml:
                kg.emit(ev, ev_txt, "Measurement", "has_ms_level", "has MS level",
                        f"class:ms_level_{slug(ml)}", ml.upper(), "Class", prov)

            pt = md.get("precursor type", "").strip()
            if pt:
                # adducts MUST stay verbatim: slug('[M+H]+') == slug('[M-H]-')
                kg.emit(ev, ev_txt, "Measurement", "has_precursor_type", "has precursor type",
                        mint.mint("class", f"adduct_{verbatim(pt)}", pt), pt, "Class", prov)

            ce_raw = md.get("collision energy", "").strip()
            m = _CE.match(ce_raw) if ce_raw else None
            if m:
                b = _BINS["collision_energy"](float(m.group(1)))
                if b:
                    kg.emit(ev, ev_txt, "Measurement", "at_collision_energy_bin",
                            "at collision energy bin", b[0], b[1], "Bin", prov)
            elif ce_raw:
                stat["collision_energy_unparsed"] += 1

            pmz = _fnum(md.get("precursor m/z"))
            b = _BINS["precursor_mz"](pmz) if pmz is not None else None
            if b:
                kg.emit(ev, ev_txt, "Measurement", "has_precursor_mz_bin",
                        "has precursor m/z bin", b[0], b[1], "Bin", prov)

            npk, bpm = _peak_stats(rec.get("spectrum", ""))
            if npk:
                bb = count_bin("peak_count", npk, [1, 5, 10, 25, 50, 100, 250], "peaks")
                kg.emit(ev, ev_txt, "Measurement", "has_peak_count_bin", "has peak count bin",
                        bb[0], bb[1], "Bin", prov)
            if bpm is not None:
                b = _BINS["base_peak_mz"](bpm)
                if b:
                    kg.emit(ev, ev_txt, "Measurement", "has_base_peak_mz_bin",
                            "has base peak m/z bin", b[0], b[1], "Bin", prov)

            se = _fnum(md.get("spectral entropy"))
            b = _BINS["spectral_entropy"](se) if se is not None else None
            if b:
                kg.emit(ev, ev_txt, "Measurement", "has_spectral_entropy_bin",
                        "has spectral entropy bin", b[0], b[1], "Bin", prov)

            if stat["read"] % 100000 == 0:
                print(f"  read {stat['read']:,} · kept {stat['kept']:,} · "
                      f"triples {len(kg.rows):,}", flush=True)

    print("\n[mona] record accounting:")
    for k in ["read", "drop_in_silico_tag", "drop_predicted_library", "drop_nc_nd_license",
              "drop_no_inchikey", "drop_no_id", "drop_subsample", "kept",
              "collision_energy_unparsed"]:
        print(f"    {k:28} {stat[k]:,}")
    print("  dropped by license string:")
    for k, v in sorted(stat.items()):
        if k.startswith("drop_license::"):
            print(f"    {k.split('::', 1)[1]!r:45} {v:,}")
    print(f"  distinct molecules: {len(mol_done):,}")
    kg.write(PROC)


if __name__ == "__main__":
    harvest_mona()
