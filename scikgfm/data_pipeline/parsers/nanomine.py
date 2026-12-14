"""NanoMine / MaterialsMine (APL Mater 2018; Whyis KG, RPI/Duke) — polymer
nanocomposites. Experimental samples curated from the literature against the
NanoMine PNC XML schema (~1126 samples, 182 papers, >100 polymer/filler types).

ACCESS NOTE (verified 2026-06): the live SPARQL endpoint advertised by the
MaterialsMine Observable notebook (https://materialsmine.org/wi/sparql) is dead
on the current deployment — every GET returns the SPA HTML shell and POST → 405
(nginx). The legacy nanomine.org/nmr/xml REST API and the MDCS instance
(129.105.90.149:8000) are also gone. The actual curated corpus survives as the
raw schema-conformant XML records mirrored at github:nfinan/xmlfiles
(materialsmine_xmls/, 1126 files). We ingest those directly and reconstruct the
same sample->(matrix/filler/processing/characterization/property) typed triples
the SPARQL KG exposed (cf. the notebook's PolymerNanocomposite/sio query).

Each <PolymerNanocomposite> record maps to one sample node nm:<ID>. We emit:
  has_matrix / has_filler        -> normalized polymer / filler chemical nodes
  filler_has_surface_treatment   -> ParticleSurfaceTreatment node
  has_filler_loading             -> bucketed vol/mass fraction (shared tails)
  processed_by                   -> processing-method node
  characterized_by               -> characterization-technique node
  measures_property              -> property *type* node (group/property)
  has_<property>                 -> bucketed scalar value of that property
  cites                          -> publication (DOI) node
  has_control                    -> the neat-polymer control sample (Control_ID)
Continuous values are binned so tails are shared across samples (useful KGE
structure), mirroring the property-table convention used by the other parsers.
"""
from __future__ import annotations

import glob
import os
import re
import subprocess

import pandas as pd
from lxml import etree

from ..schema import COLUMNS

# Mirror of the curated MaterialsMine PNC XML corpus (schema-conformant records).
REPO = "https://github.com/nfinan/xmlfiles.git"
XML_SUBDIR = "materialsmine_xmls"


# --------------------------------------------------------------------------- #
# download: clone the XML corpus into raw_dir/xml/                            #
# --------------------------------------------------------------------------- #
def download(raw_dir, meta):
    xml_dir = os.path.join(raw_dir, "xml")
    if os.path.isdir(xml_dir) and glob.glob(os.path.join(xml_dir, "*.xml")):
        n = len(glob.glob(os.path.join(xml_dir, "*.xml")))
        print(f"[skip] nanomine xml corpus exists ({n} records)")
        return
    clone_dir = os.path.join(raw_dir, "_xmlfiles_repo")
    if not os.path.isdir(clone_dir):
        print(f"[get ] git clone {REPO}")
        subprocess.run(["git", "clone", "--depth", "1", REPO, clone_dir], check=True)
    os.makedirs(xml_dir, exist_ok=True)
    src = os.path.join(clone_dir, XML_SUBDIR)
    n = 0
    for f in glob.glob(os.path.join(src, "*.xml")):
        os.replace(f, os.path.join(xml_dir, os.path.basename(f)))
        n += 1
    print(f"[done] nanomine xml corpus ({n} records) -> {xml_dir}")


# --------------------------------------------------------------------------- #
# helpers                                                                     #
# --------------------------------------------------------------------------- #
_WS = re.compile(r"\s+")


def _norm(s: str) -> str:
    """Normalize a free-text label so equivalent chemicals/methods share a node."""
    s = _WS.sub(" ", (s or "").strip()).lower()
    return s


def _slug(s: str, maxlen: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", _norm(s)).strip("_")
    return s[:maxlen] or "na"


def _text(el):
    if el is None or el.text is None:
        return ""
    return _WS.sub(" ", el.text.strip())


def _first_text(node, *paths):
    for p in paths:
        el = node.find(p)
        t = _text(el)
        if t:
            return t
    return ""


def _to_float(s):
    if not s:
        return None
    s = s.strip().replace("%", "")
    # handle ranges / lists like "0.270 to 2.703" or "0.8, 0.2" -> take first number
    m = re.search(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _bin(v, edges, labels):
    if v is None:
        return None
    for e, lab in zip(edges, labels):
        if v < e:
            return lab
    return labels[-1]


# Loading (volume/mass fraction, as a fraction 0..1) -> shared buckets.
def _loading_class(frac):
    if frac is None:
        return None
    # some records store percent; normalize >1.5 as percent
    if frac > 1.5:
        frac = frac / 100.0
    return _bin(frac, [0.005, 0.01, 0.02, 0.05, 0.10, 0.20],
                ["<0.5%", "0.5-1%", "1-2%", "2-5%", "5-10%", "10-20%", ">=20%"])


# Per-property scalar binning. edges in the property's native unit (Celsius, MPa,
# S/m on log scale, W/mK, etc.). Keeps tails shared while staying physical.
def _prop_class(group, prop, v):
    if v is None:
        return None
    key = f"{group}/{prop}"
    if prop == "GlassTransitionTemperature":
        return _bin(v, [0, 50, 100, 150, 200],
                    ["sub-zero", "0-50C", "50-100C", "100-150C", "150-200C", ">=200C"])
    if prop in ("MeltingTemperature", "CrystalizationTemperature",
                "ThermalDecompositionTemperature", "ThermlDecompositionTemperature"):
        return _bin(v, [100, 200, 300, 400, 500],
                    ["<100C", "100-200C", "200-300C", "300-400C", "400-500C", ">=500C"])
    if prop == "ThermalConductivity":
        return _bin(v, [0.2, 0.5, 1.0, 5.0],
                    ["<0.2", "0.2-0.5", "0.5-1", "1-5", ">=5 W/mK"])
    if prop == "ElectricConductivity":
        # span many orders of magnitude -> log decades
        import math
        if v <= 0:
            return "insulating"
        d = math.floor(math.log10(v))
        return f"1e{d} S/m"
    if prop in ("VolumeResistivity", "SurfaceResistivity"):
        import math
        if v <= 0:
            return None
        d = math.floor(math.log10(v))
        return f"1e{d} ohm"
    if prop in ("DC_DielectricConstant",):
        return _bin(v, [3, 5, 10, 50],
                    ["<3", "3-5", "5-10", "10-50", ">=50"])
    if prop == "DielectricBreakdownStrength":
        return _bin(v, [50, 100, 200, 400],
                    ["<50", "50-100", "100-200", "200-400", ">=400 kV/mm-ish"])
    if prop == "Tensile":
        return _bin(v, [10, 30, 60, 100, 1000],
                    ["<10", "10-30", "30-60", "60-100", "100-1000", ">=1000 MPa"])
    if prop in ("Flexural", "Compression", "Impact"):
        return _bin(v, [10, 50, 100, 500],
                    ["<10", "10-50", "50-100", "100-500", ">=500"])
    if prop == "Crystallinity":
        f = v / 100.0 if v > 1.5 else v
        return _bin(f, [0.2, 0.4, 0.6, 0.8],
                    ["<20%", "20-40%", "40-60%", "60-80%", ">=80%"])
    if prop == "Density":
        return _bin(v, [1.0, 1.5, 2.0, 3.0],
                    ["<1", "1-1.5", "1.5-2", "2-3", ">=3 g/cc"])
    # generic fallback: order-of-magnitude bucket
    import math
    av = abs(v)
    if av == 0:
        return "0"
    d = math.floor(math.log10(av))
    return f"~1e{d}"


# Processing technique tags (children of the processing-type containers).
_PROC_TYPE_TAGS = {
    "SolutionProcessing", "MeltMixing", "InSituPolymerization", "Extrusion",
    "Other", "Calendaring", "DirectMixing", "ChooseParameter",
}
_PROC_METHOD_TAGS = {
    "MixingMethod", "ExtrusionType", "MoldingMode", "PolymerizationType",
}

_CHAR_TECHNIQUES = {
    "Transmission_Electron_Microscopy", "Scanning_Electron_Microscopy",
    "Atomic_Force_Microscopy", "XRay_Diffraction_and_Scattering",
    "Differential_Scanning_Calorimetry", "Dynamic_Mechanical_Analysis",
    "Thermogravimetric_Analysis", "Fourier_Transform_Infrared_Spectroscopy",
    "Raman_Spectroscopy", "Nuclear_Magnetic_Resonance",
    "Dielectric_and_Impedance_Spectroscopy_Analysis",
    "Small_Angle_XRay_Scattering", "Wide_Angle_XRay_Scattering",
    "XRay_Photoelectron_Spectroscopy", "Pulsed_NMR", "Rheometry",
    "Ultraviolet_Visible_Spectroscopy",
}


def _humanize(tag: str) -> str:
    return tag.replace("_", " ").strip()


# --------------------------------------------------------------------------- #
# parse                                                                       #
# --------------------------------------------------------------------------- #
def parse(raw_dir, meta) -> pd.DataFrame:
    xml_dir = os.path.join(raw_dir, "xml")
    files = sorted(glob.glob(os.path.join(xml_dir, "*.xml")))
    rows = []

    def add(hid, rel, tid, htext, ttext, htype, ttype, prov):
        rows.append((hid, rel, tid, htext, rel.replace("_", " "), ttext,
                     htype, ttype, "nanomine", prov))

    for path in files:
        try:
            root = etree.parse(path).getroot()
        except Exception:
            continue
        if root.tag != "PolymerNanocomposite":
            continue
        sid = _first_text(root, "ID") or os.path.splitext(os.path.basename(path))[0]
        hid = f"nm:{sid}"
        htext = sid
        HT = "PolymerNanocomposite"
        prov = f"nanomine:{os.path.basename(path)}"

        # ---- citation / DOI ----
        doi = _first_text(root, ".//DATA_SOURCE//DOI")
        title = _first_text(root, ".//DATA_SOURCE//Title")
        if doi:
            did = f"doi:{_norm(doi)}"
            add(hid, "cites", did, htext, title or doi, HT, "Publication", prov)
        year = _first_text(root, ".//DATA_SOURCE//PublicationYear")
        if year:
            add(hid, "published_in_year", f"year:{_slug(year,8)}", htext, year,
                HT, "Year", prov)

        # ---- control sample link ----
        for cid_el in root.findall("Control_ID"):
            cid = _text(cid_el)
            if cid and cid.lower() != sid.lower():
                add(hid, "has_control", f"nm:{cid}", htext, cid,
                    HT, "PolymerNanocomposite", prov)

        # ---- matrix polymer(s) ----
        for mc in root.findall(".//MATERIALS/Matrix/MatrixComponent"):
            name = _first_text(mc, "ChemicalName")
            if name:
                add(hid, "has_matrix", f"polymer:{_slug(name)}", htext, name,
                    HT, "Polymer", prov)
            abbr = _first_text(mc, "Abbreviation")
            if abbr and len(abbr) <= 20:
                add(hid, "has_matrix", f"polymer:{_slug(abbr)}", htext, abbr,
                    HT, "Polymer", prov)
            ptype = _first_text(mc, "PolymerType")
            if ptype:
                add(f"polymer:{_slug(name or abbr)}", "polymer_class",
                    f"polyclass:{_slug(ptype)}", name or abbr, ptype,
                    "Polymer", "PolymerClass", prov)
            pubchem = _first_text(mc, "PubChemRef")
            if pubchem and name:
                add(f"polymer:{_slug(name)}", "pubchem_ref", f"CID:{_slug(pubchem,12)}",
                    name, pubchem, "Polymer", "PubChemCID", prov)

        # ---- filler(s) ----
        for fc in root.findall(".//MATERIALS/Filler/FillerComponent"):
            fname = _first_text(fc, "ChemicalName")
            fnode = None
            if fname:
                fnode = f"filler:{_slug(fname)}"
                add(hid, "has_filler", fnode, htext, fname, HT, "Filler", prov)
            fabbr = _first_text(fc, "Abbreviation")
            if fabbr and len(fabbr) <= 25:
                add(hid, "has_filler", f"filler:{_slug(fabbr)}", htext, fabbr,
                    HT, "Filler", prov)
            pubchem = _first_text(fc, "PubChemRef")
            if pubchem and fnode:
                add(fnode, "pubchem_ref", f"CID:{_slug(pubchem,12)}", fname, pubchem,
                    "Filler", "PubChemCID", prov)
            # particle shape / dimension hint
            for dimtag in ("SphericalParticleDiameter", "NonSphericalShape",
                           "ParticleAspectRatio"):
                if fc.find(dimtag) is not None and fnode:
                    add(fnode, "filler_geometry", f"geom:{_slug(dimtag)}", fname,
                        _humanize(dimtag), "Filler", "FillerGeometry", prov)
                    break

        # ---- particle surface treatment (PST) ----
        for pst in root.findall(".//ParticleSurfaceTreatment"):
            # treatment is often named via child ChemicalName / Description
            tname = (_first_text(pst, "ChemicalName")
                     or _first_text(pst, ".//ChemicalName")
                     or _first_text(pst, "Description"))
            if not tname:
                # presence-only
                add(hid, "filler_surface_treated", "pst:treated", htext,
                    "surface treated", HT, "SurfaceTreatment", prov)
            else:
                add(hid, "filler_surface_treatment", f"pst:{_slug(tname)}", htext,
                    tname, HT, "SurfaceTreatment", prov)

        # ---- filler loading (volume / mass fraction) ----
        for frac in root.findall(".//FillerComposition/Fraction"):
            vol = _to_float(_first_text(frac, "volume"))
            mass = _to_float(_first_text(frac, "mass"))
            cls = _loading_class(vol if vol is not None else
                                 (mass / 1.0 if mass is not None else None))
            if cls:
                kind = "volume" if vol is not None else "mass"
                add(hid, "has_filler_loading", f"load:{_slug(cls)}", htext,
                    f"{cls} ({kind} frac)", HT, "FillerLoading", prov)

        # ---- processing ----
        proc = root.find("PROCESSING")
        if proc is not None:
            ep = _first_text(proc, "ExperimentalProcedure")
            # only use short procedure labels as nodes (long ones are paragraphs)
            if ep and len(ep) <= 60:
                add(hid, "processed_by", f"proc:{_slug(ep)}", htext, ep,
                    HT, "ProcessingMethod", prov)
            # processing-type containers present (SolutionProcessing, MeltMixing...)
            for child in proc:
                t = child.tag if isinstance(child.tag, str) else ""
                if t in _PROC_TYPE_TAGS and t != "ChooseParameter":
                    add(hid, "processed_by", f"proc:{_slug(t)}", htext, _humanize(t),
                        HT, "ProcessingMethod", prov)
            # explicit method tags anywhere under processing
            for m in proc.iter():
                t = m.tag if isinstance(m.tag, str) else ""
                if t in _PROC_METHOD_TAGS:
                    val = _text(m)
                    if val:
                        add(hid, "processing_step", f"step:{_slug(val)}", htext, val,
                            HT, "ProcessingStep", prov)

        # ---- characterization ----
        char = root.find("CHARACTERIZATION")
        if char is not None:
            for m in char.iter():
                t = m.tag if isinstance(m.tag, str) else ""
                if t in _CHAR_TECHNIQUES:
                    add(hid, "characterized_by", f"char:{_slug(t)}", htext,
                        _humanize(t), HT, "CharacterizationTechnique", prov)

        # ---- properties ----
        props = root.find("PROPERTIES")
        if props is not None:
            for group in props:
                gtag = group.tag if isinstance(group.tag, str) else ""
                for prop in group:
                    ptag = prop.tag if isinstance(prop.tag, str) else ""
                    if not ptag:
                        continue
                    # property TYPE node (shared across samples)
                    add(hid, "measures_property", f"prop:{_slug(gtag)}_{_slug(ptag)}",
                        htext, _humanize(ptag), HT, "PropertyType", prov)
                    # a representative scalar value (first direct <value>)
                    vtext = (_first_text(prop, "value")
                             or _first_text(prop, "./*/value"))
                    v = _to_float(vtext)
                    cls = _prop_class(gtag, ptag, v)
                    if cls:
                        add(hid, f"has_{_slug(ptag)}", f"val:{_slug(ptag)}:{_slug(cls)}",
                            htext, cls, HT, "PropertyValue", prov)

    return pd.DataFrame(rows, columns=COLUMNS)
