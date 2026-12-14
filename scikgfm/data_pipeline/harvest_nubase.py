"""Phase 0 harvest — AME2020 + NUBASE2020 nuclear ground-state properties (id="nubase").

Sources
-------
  AME2020 mass table : W.J. Huang, M. Wang, F.G. Kondev, G. Audi, S. Naimi,
                       Chin. Phys. C 45, 030002 (2021).  DOI: 10.1088/1674-1137/abddb0
  NUBASE2020          : F.G. Kondev, M. Wang, W.J. Huang, S. Naimi, G. Audi,
                       Chin. Phys. C 45, 030001 (2021).  DOI: 10.1088/1674-1137/abddae
  Joint evaluation   : M. Wang, W.J. Huang, F.G. Kondev, G. Audi, S. Naimi,
                       Chin. Phys. C 45, 030003 (2021).  DOI: 10.1088/1674-1137/abddaf
  Downloaded from    : https://www-nds.iaea.org/amdc/
    mass_1.mas20.txt  (AME2020 atomic masses)
    nubase_4.mas20.txt (NUBASE2020 ground-state + decay properties)

License
-------
  CC-BY-3.0, as stated in the cited publications.  The IAEA NDS page explicitly
  distributes the files for redistribution in original or derived form.

Schema (7 relation types)
-------------------------
  (nuclide:<A><sym>  has_element            elem:<sym>)           # periodic-table bridge
  (nuclide:<A><sym>  has_mass_excess_bin    bin:mass_excess_...)  # quartile bin
  (nuclide:<A><sym>  has_binding_energy_bin bin:binding_energy_per_a_...)  # quartile bin
  (nuclide:<A><sym>  has_half_life_bin      bin:half_life_...)    # quartile / stable / p-unst
  (nuclide:<A><sym>  has_spin_parity        class:jp_...)         # Jπ
  (nuclide:<A><sym>  decays_by              class:decay_...)      # decay channel
  (nuclide:<A><sym>  decays_to              nuclide:<A'><sym'>)   # daughter nuclide

Nuclide IDs  : nuclide:<A><sym_lower>  e.g. nuclide:56fe, nuclide:1h, nuclide:1n
Element IDs  : elem:<sym_lower>        reuses the corpus-wide periodic-table bridge

Binning
-------
  Mass excess and binding energy per A: quartile bins (very_low / low / high /
  very_high) over all ground-state nuclides with known values.  Bin edges are
  computed from the data and recorded in the bin entity IDs as rounded integers.

  Half-life: stable → bin:half_life_stable; particle-unstable → bin:half_life_punst;
  remaining measured half-lives → quartile bins of log10(seconds).

  All extrapolated values (NUBASE '#' flag) are included in the bins;
  genuinely unknown ('*') are omitted.

Coverage
--------
  ~3 340 nuclides from NUBASE2020 (GROUND STATES only; isomers excluded).
  Decay data yield decays_by + decays_to edges for all non-stable nuclides.

Run
---
  cd /path/to/project
  python data_pipeline/harvest_nubase.py
"""
from __future__ import annotations

import math
import os
import re

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
_HERE  = os.path.dirname(os.path.abspath(__file__))
PHASE0 = os.path.dirname(_HERE)
DATA_ROOT = os.environ.get("SCIKGFM_DATA") or os.path.join(PHASE0, "data")
RAW    = os.path.join(DATA_ROOT, "raw",       "nubase")
PROC   = os.path.join(DATA_ROOT, "processed", "nubase")

MASS_FILE   = os.path.join(RAW, "mass_1.mas20.txt")
NUBASE_FILE = os.path.join(RAW, "nubase_4.mas20.txt")

SOURCE_DOMAIN = "nubase"
KG_DOI  = "10.1088/1674-1137/abddaf"   # Wang et al. (II) — the mass-excess table
KG_YEAR = 2021

# ---------------------------------------------------------------------------
# AME2020  mass_1.mas20.txt  column slices (0-indexed Python slices)
# Fortran format: a1,i3,i5,i5,i5,1x,a3,a4,1x,f14.6,f12.6,f13.5,1x,f10.5,...
# Verified empirically against the neutron, H-1, and Fe-56 lines.
AME_Z    = slice(9,  14)   # i5   atomic number Z
AME_A    = slice(14, 19)   # i5   mass number A
AME_EL   = slice(20, 23)   # a3   element symbol (may be right-padded)
AME_FLAGS= slice(23, 27)   # a4   origin/flags  (#=extrapolated, *=unknown)
AME_MASS = slice(28, 42)   # f14.6 mass excess, keV
AME_BE   = slice(54, 67)   # f13.5 binding energy per nucleon, keV

# ---------------------------------------------------------------------------
# NUBASE2020  nubase_4.mas20.txt  column slices (0-indexed)
# (1-indexed header columns → subtract 1 for Python slice start)
# Verified against neutron (A=1,Z=0) and Fe-56 (A=56,Z=26) lines.
NUB_A       = slice(0, 3)    # col  1-3   mass number A
NUB_Z       = slice(4, 7)    # col  5-7   atomic number Z  (first 3 of ZZZi)
NUB_ISOM    = 7              # col  8     isomer index  0=gs, else excited
NUB_AEL     = slice(11, 16)  # col 12-16  'A El'  (5-char: A + element symbol)
NUB_SFLAG   = 16             # col 17     s-flag  (blank=gs, m/n=isomers, ...)
NUB_MASS    = slice(18, 31)  # col 19-31  mass excess, keV  (f13.6)
NUB_HL      = slice(69, 78)  # col 70-78  half-life value   (f9.4 / 'stbl' / 'p-unst')
NUB_UNIT    = slice(78, 80)  # col 79-80  half-life unit
NUB_JPI     = slice(88, 102) # col 89-102 spin-parity Jπ
NUB_DECAY   = slice(119, 209)# col 120-209 decay modes  (≤90 chars)

# ---------------------------------------------------------------------------
# Half-life unit → multiplier to convert to seconds
_HL_UNITS: dict[str, float] = {
    "ys": 1e-24, "zs": 1e-21, "as": 1e-18, "fs": 1e-15,
    "ps": 1e-12, "ns": 1e-9,  "us": 1e-6,  "ms": 1e-3,
    "s":  1.0,
    "m":  60.0,  "h":  3600.0, "d": 86400.0,
    "y":  3.15576e7,  "ky": 3.15576e10,
    "My": 3.15576e13, "Gy": 3.15576e16, "Ty": 3.15576e19,
}

# ---------------------------------------------------------------------------
# Decay mode → (ΔA, ΔZ) so daughter = (A+ΔA, Z+ΔZ).
# None → multiple or unknowable daughters (SF); skip decays_to.
_DECAY_DAUGHTER: dict[str, tuple[int, int] | None] = {
    "B-":    (0,  +1),
    "B+":    (0,  -1),
    "EC":    (0,  -1),
    "A":     (-4, -2),
    "p":     (-1, -1),
    "n":     (-1,  0),
    "2p":    (-2, -2),
    "2n":    (-2,  0),
    "3n":    (-3,  0),
    "4n":    (-4,  0),
    "3p":    (-3, -3),
    "d":     (-2, -1),    # deuteron emission
    "t":     (-3, -1),    # triton emission
    "3He":   (-3, -2),    # helium-3 emission
    "SF":    None,
    "B-n":   (-1, +1),
    "B-2n":  (-2, +1),
    "B-3n":  (-3, +1),
    "B-4n":  (-4, +1),
    "B-A":   (-4, -1),
    "B-p":   (-1,  0),
    "B-d":   (-2,  0),
    "B-t":   (-3,  0),
    "B-3He": (-3, -1),
    "B+p":   (-2, -2),
    "B+A":   (-5, -3),
    "B+2p":  (-3, -3),
    "B+3p":  (-4, -4),
    "B+d":   (-3, -3),
    "2B-":   (0,  +2),
    "2B+":   (0,  -2),
    "2EC":   (0,  -2),
    "2B-n":  (-1, +2),
    "IT":    None,         # isomeric transition — same Z,A; skip decays_to
}

# Readable name for common decay modes
_MODE_NAME: dict[str, str] = {
    "B-":  "beta-minus decay",
    "B+":  "beta-plus (positron) decay",
    "EC":  "electron capture",
    "A":   "alpha decay",
    "p":   "proton emission",
    "n":   "neutron emission",
    "2p":  "two-proton emission",
    "2n":  "two-neutron emission",
    "3n":  "three-neutron emission",
    "4n":  "four-neutron emission",
    "d":   "deuteron emission",
    "t":   "triton emission",
    "3He": "helium-3 emission",
    "SF":  "spontaneous fission",
    "IT":  "isomeric transition",
    "B-n":   "beta-minus + neutron",
    "B-2n":  "beta-minus + 2 neutrons",
    "B-3n":  "beta-minus + 3 neutrons",
    "B-4n":  "beta-minus + 4 neutrons",
    "B-A":   "beta-minus + alpha",
    "B-p":   "beta-minus + proton",
    "B-d":   "beta-minus + deuteron",
    "B-t":   "beta-minus + triton",
    "B+p":   "beta-plus + proton",
    "B+A":   "beta-plus + alpha",
    "B+2p":  "beta-plus + 2 protons",
    "2B-":   "double beta-minus",
    "2B+":   "double beta-plus",
    "2EC":   "double electron capture",
}


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _parse_float(s: str) -> float | None:
    """Strip NUBASE markers (#=extrapolated, *=unknown) and parse to float."""
    s = s.strip().replace("#", "").replace("*", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _hl_seconds(hl_str: str, unit_str: str) -> tuple[float | None, bool, bool]:
    """Convert half-life field to (seconds, is_stable, is_punst)."""
    v = hl_str.strip()
    u = unit_str.strip()
    if "stbl" in v:
        return None, True, False
    if "p-unst" in v or v == "unst":
        return None, False, True
    if not v:
        return None, False, False
    val = _parse_float(v)
    if val is None or val <= 0:
        return None, False, False
    mult = _HL_UNITS.get(u)
    if mult is None:
        return None, False, False
    return val * mult, False, False


def _clean_jpi(raw: str) -> str | None:
    """Normalise spin-parity string. Returns None if empty or unparseable."""
    s = raw.strip()
    if not s:
        return None
    # Drop isospin assignment  T=...
    s = re.sub(r"\s+T=\S+", "", s).strip()
    # Drop measurement-quality markers (* = directly measured, # = systematics)
    s = s.rstrip("*#").strip()
    # Drop parentheses around tentative assignments
    s = s.replace("(", "").replace(")", "")
    # Keep only first value when multiple are listed  "1/2-,3/2-"
    s = s.split(",")[0].strip()
    # Clean residual trailing whitespace
    return s or None


def _jpi_id(jpi: str) -> str | None:
    """Convert cleaned Jπ to a safe entity-ID suffix."""
    s = jpi
    # Parity indicator at end: '+' → 'p', '-' → 'm'
    if s.endswith("+"):
        s = s[:-1] + "p"
    elif s.endswith("-"):
        s = s[:-1] + "m"
    # Fraction separator  '/' → '_'
    s = s.replace("/", "_")
    # Replace remaining non-alphanumeric with '_', collapse repeats
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_").lower()
    return s or None


def _mode_id(mode: str) -> str | None:
    """Convert decay mode string to a safe entity-ID suffix."""
    # Common look-up for clean names
    _MAP = {
        "B-": "beta_minus",      "B+": "beta_plus",
        "EC": "ec",              "A":  "alpha",
        "SF": "sf",              "IT": "it",
        "p":  "p",               "n":  "n",
        "2p": "2p",              "2n": "2n",
        "3n": "3n",              "4n": "4n",
        "3p": "3p",              "d":  "d",
        "t":  "t",               "3He":"3he",
        "B-n":   "beta_minus_n",   "B-2n": "beta_minus_2n",
        "B-3n":  "beta_minus_3n",  "B-4n": "beta_minus_4n",
        "B-A":   "beta_minus_a",   "B-p":  "beta_minus_p",
        "B-d":   "beta_minus_d",   "B-t":  "beta_minus_t",
        "B-3He": "beta_minus_3he",
        "B+p":   "beta_plus_p",    "B+A":  "beta_plus_a",
        "B+2p":  "beta_plus_2p",   "B+3p": "beta_plus_3p",
        "B+d":   "beta_plus_d",
        "2B-":   "double_beta_minus",
        "2B+":   "double_beta_plus",
        "2EC":   "double_ec",
        "2B-n":  "double_beta_minus_n",
    }
    if mode in _MAP:
        return _MAP[mode]
    # Generic fallback: sanitise
    s = re.sub(r"[^A-Za-z0-9]", "_", mode).strip("_").lower()
    return s or None


def _slug(v: float) -> str:
    """Float → safe ID slug. Uses 'neg' prefix for negative integers."""
    iv = int(round(v))
    return f"neg{abs(iv)}" if iv < 0 else str(iv)


def _sym_title(sym: str) -> str:
    """Canonicalise element symbol capitalisation (Fe, He, Og). 'n' stays 'n'."""
    if sym == "n":
        return "n"
    return sym[0].upper() + sym[1:].lower()


# ---------------------------------------------------------------------------
# File parsers
# ---------------------------------------------------------------------------

def _parse_ame(path: str) -> dict[tuple[int, int], float]:
    """Parse AME2020 mass_1.mas20.txt.

    Returns {(A, Z): binding_energy_per_nucleon_keV} for A > 1 ground states.
    A=1 nuclides have BE/A = 0 by definition and are excluded.
    """
    result: dict[tuple[int, int], float] = {}
    with open(path, encoding="latin-1") as fh:
        for line in fh:
            if len(line) < 70:
                continue
            z_s = line[AME_Z].strip()
            a_s = line[AME_A].strip()
            if not (z_s.lstrip("-").isdigit() and a_s.isdigit()):
                continue
            try:
                Z, A = int(z_s), int(a_s)
            except ValueError:
                continue
            if Z < 0 or A <= 1:
                continue
            be = _parse_float(line[AME_BE])
            if be is not None:
                result[(A, Z)] = be
    print(f"[ame2020]    {len(result):,} BE/A entries loaded")
    return result


def _parse_nubase(path: str) -> list[dict]:
    """Parse NUBASE2020 nubase_4.mas20.txt.

    Returns list of ground-state records only (isomer index = '0', s-flag blank).
    """
    records = []
    with open(path, encoding="latin-1") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            if len(line) < 90:
                continue
            # Ground-state filter
            if len(line) <= NUB_ISOM or line[NUB_ISOM] != "0":
                continue
            if len(line) > NUB_SFLAG and line[NUB_SFLAG].strip() not in ("", " "):
                continue

            a_s = line[NUB_A].strip()
            z_s = line[NUB_Z].strip()
            if not (a_s.isdigit() and z_s.isdigit()):
                continue
            A, Z = int(a_s), int(z_s)
            if A <= 0 or Z < 0:
                continue

            # Element symbol: strip leading digits from the 'A El' field
            ael = line[NUB_AEL].strip() if len(line) > 16 else ""
            sym = re.sub(r"^\d+", "", ael).strip()
            if not sym:
                sym = "n" if Z == 0 else "X"

            mass_ex = _parse_float(line[NUB_MASS]) if len(line) > 30 else None

            hl_str   = line[NUB_HL]   if len(line) > 78  else "   "
            unit_str = line[NUB_UNIT] if len(line) > 80  else "  "
            hl_s, is_stable, is_punst = _hl_seconds(hl_str, unit_str)

            jpi = _clean_jpi(line[NUB_JPI]) if len(line) > 102 else None

            decay_raw = line[NUB_DECAY].rstrip() if len(line) > 120 else ""

            records.append({
                "A": A, "Z": Z, "sym": sym,
                "mass_ex": mass_ex,
                "hl_s": hl_s, "is_stable": is_stable, "is_punst": is_punst,
                "jpi": jpi, "decay_raw": decay_raw,
            })

    print(f"[nubase2020] {len(records):,} ground-state records loaded")
    return records


def _parse_modes(decay_raw: str) -> list[str]:
    """Extract unique decay mode names from a NUBASE decay-modes string.

    NUBASE uses several separators between mode and intensity:
      '='  exact value (B-=100)
      '~'  approximate  (A~100)
      '<'  upper limit  (B+<0.0015)
      '>'  lower limit  (EC>30)
    We split on any of these to recover the bare mode name.
    """
    modes: list[str] = []
    for part in decay_raw.split(";"):
        part = part.strip()
        if not part:
            continue
        # Split on the first occurrence of any separator: = ~ < >
        mode = re.split(r"[=~<>]", part)[0].strip()
        # Strip trailing '?' (unknown-intensity marker) and spaces.
        # Needed both when no separator was found ('B+ ?') and after
        # splitting ('B-~?? ' → 'B-'). This replaces the old fallback.
        mode = mode.rstrip("? ").strip()
        if not mode:
            continue
        if mode in ("IS", "2IS"):     # isotopic abundance, not a decay mode
            continue
        if mode not in modes:
            modes.append(mode)
    return modes


# ---------------------------------------------------------------------------
# Main harvest
# ---------------------------------------------------------------------------

def harvest_nubase() -> None:
    os.makedirs(PROC, exist_ok=True)

    for path in (MASS_FILE, NUBASE_FILE):
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"\nMissing raw file: {path}\n"
                "Download once with:\n"
                f"  curl -sL https://www-nds.iaea.org/amdc/ame2020/mass_1.mas20.txt "
                f"-o {MASS_FILE}\n"
                f"  curl -sL https://www-nds.iaea.org/amdc/ame2020/nubase_4.mas20.txt "
                f"-o {NUBASE_FILE}"
            )

    be_map   = _parse_ame(MASS_FILE)
    records  = _parse_nubase(NUBASE_FILE)

    # ── Z → canonical symbol map ────────────────────────────────────────────
    z_sym: dict[int, str] = {}
    for r in records:
        z = r["Z"]
        if z not in z_sym:
            z_sym[z] = _sym_title(r["sym"])

    # ── Quartile bin computation ─────────────────────────────────────────────
    def _qbins(vals: list[float], prop: str, unit_slug: str, unit_label: str):
        """Compute quartile boundaries and return (q25, q50, q75, bin_dict).

        bin_dict: label → (bin_id, bin_text, "Bin")
        """
        if len(vals) < 4:
            return None, None, None, {}
        q25, q50, q75 = float(np.percentile(vals, 25)), \
                        float(np.percentile(vals, 50)), \
                        float(np.percentile(vals, 75))
        vmin, vmax = min(vals), max(vals)

        def _b(lo: float, hi: float, label: str):
            bid  = f"bin:{prop}_{_slug(lo)}_{_slug(hi)}_{unit_slug}"
            txt  = (f"{label} {prop.replace('_',' ')} "
                    f"({unit_label}: {int(round(lo))} to {int(round(hi))})")
            return bid, txt, "Bin"

        return q25, q50, q75, {
            "very_low":  _b(vmin, q25, "very low"),
            "low":       _b(q25,  q50, "low"),
            "high":      _b(q50,  q75, "high"),
            "very_high": _b(q75, vmax, "very high"),
        }

    def _assign(val: float, q25: float, q50: float, q75: float, bins: dict):
        if val < q25: return bins["very_low"]
        if val < q50: return bins["low"]
        if val < q75: return bins["high"]
        return bins["very_high"]

    # Mass excess (keV)
    me_vals = [r["mass_ex"] for r in records if r["mass_ex"] is not None]
    me_q25, me_q50, me_q75, me_bins = _qbins(me_vals, "mass_excess", "kev", "keV")

    # Binding energy per nucleon (keV/A) — from AME2020
    be_vals = [be_map[(r["A"], r["Z"])]
               for r in records if (r["A"], r["Z"]) in be_map]
    be_q25, be_q50, be_q75, be_bins = _qbins(
        be_vals, "binding_energy_per_a", "kev", "keV/A")

    # Half-life: quartiles of log10(seconds) for finite, positive T½
    hl_vals = [math.log10(r["hl_s"])
               for r in records
               if r["hl_s"] is not None and r["hl_s"] > 0]
    hl_q25, hl_q50, hl_q75, hl_bins = _qbins(
        hl_vals, "half_life_log10s", "log10s", "log10(s)")

    print(f"[bins] mass_excess     Q=[{me_q25:.0f}, {me_q50:.0f}, {me_q75:.0f}] keV  "
          f"(n={len(me_vals)})")
    print(f"[bins] binding_E/A     Q=[{be_q25:.1f}, {be_q50:.1f}, {be_q75:.1f}] keV/A  "
          f"(n={len(be_vals)})")
    print(f"[bins] log10(HL/s)     Q=[{hl_q25:.2f}, {hl_q50:.2f}, {hl_q75:.2f}]  "
          f"(n={len(hl_vals)})")

    # ── Triple emission ──────────────────────────────────────────────────────
    ent:  dict[str, tuple[str, str]] = {}
    rels: dict[str, str] = {}
    rows: list[tuple] = []

    def _reg(eid: str, txt: str, etype: str) -> str:
        ent.setdefault(eid, (txt, etype))
        return eid

    def _emit(h_id, h_txt, h_ty, rid, rtxt, t_id, t_txt, t_ty, prov):
        ent.setdefault(h_id, (h_txt, h_ty))
        ent.setdefault(t_id, (t_txt, t_ty))
        rels.setdefault(rid, rtxt)
        rows.append((h_id, rid, t_id, h_txt, rtxt, t_txt,
                     h_ty, t_ty, SOURCE_DOMAIN, prov, KG_YEAR, KG_DOI))

    def _nuc_txt(sym: str, A: int, Z: int) -> str:
        if Z == 0 and sym == "n":
            return f"n-{A}"
        return f"{_sym_title(sym)}-{A}"

    for rec in records:
        A, Z, sym = rec["A"], rec["Z"], rec["sym"]
        sym_lo  = sym.lower()
        nuc_id  = f"nuclide:{A}{sym_lo}"
        nuc_txt = _nuc_txt(sym, A, Z)
        prov    = f"nubase2020#{A}{sym_lo}"
        _reg(nuc_id, nuc_txt, "Nuclide")

        # 1. has_element  (periodic-table bridge)
        elem_id  = f"elem:{sym_lo}"
        elem_txt = _sym_title(sym) if Z > 0 else "n"
        _emit(nuc_id, nuc_txt, "Nuclide", "has_element", "has element",
              elem_id, elem_txt, "Element", prov)

        # 2. has_mass_excess_bin
        me = rec["mass_ex"]
        if me is not None and me_bins and me_q25 is not None:
            bi = _assign(me, me_q25, me_q50, me_q75, me_bins)
            _emit(nuc_id, nuc_txt, "Nuclide",
                  "has_mass_excess_bin", "has mass excess bin",
                  bi[0], bi[1], "Bin", prov)

        # 3. has_binding_energy_bin  (only for A > 1)
        be = be_map.get((A, Z))
        if be is not None and be_bins and be_q25 is not None:
            bi = _assign(be, be_q25, be_q50, be_q75, be_bins)
            _emit(nuc_id, nuc_txt, "Nuclide",
                  "has_binding_energy_bin", "has binding energy bin",
                  bi[0], bi[1], "Bin", prov)

        # 4. has_half_life_bin
        if rec["is_stable"]:
            _emit(nuc_id, nuc_txt, "Nuclide",
                  "has_half_life_bin", "has half life bin",
                  "bin:half_life_stable", "stable (T½ = ∞)", "Bin", prov)
        elif rec["is_punst"]:
            _emit(nuc_id, nuc_txt, "Nuclide",
                  "has_half_life_bin", "has half life bin",
                  "bin:half_life_punst", "particle unstable (no T½)", "Bin", prov)
        elif rec["hl_s"] is not None and rec["hl_s"] > 0 \
                and hl_bins and hl_q25 is not None:
            log_hl = math.log10(rec["hl_s"])
            bi     = _assign(log_hl, hl_q25, hl_q50, hl_q75, hl_bins)
            _emit(nuc_id, nuc_txt, "Nuclide",
                  "has_half_life_bin", "has half life bin",
                  bi[0], bi[1], "Bin", prov)

        # 5. has_spin_parity
        jpi = rec["jpi"]
        if jpi:
            jp_sfx = _jpi_id(jpi)
            if jp_sfx:
                jp_id = f"class:jp_{jp_sfx}"
                _emit(nuc_id, nuc_txt, "Nuclide",
                      "has_spin_parity", "has spin parity",
                      jp_id, f"Jπ = {jpi}", "Class", prov)

        # 6 & 7.  decays_by  +  decays_to
        if rec["decay_raw"]:
            for mode in _parse_modes(rec["decay_raw"]):
                mode_sfx = _mode_id(mode)
                if not mode_sfx:
                    continue

                mode_id  = f"class:decay_{mode_sfx}"
                mode_txt = _MODE_NAME.get(mode, f"{mode} decay")
                _emit(nuc_id, nuc_txt, "Nuclide", "decays_by", "decays by",
                      mode_id, mode_txt, "Class", prov)

                dAZ = _DECAY_DAUGHTER.get(mode)
                if dAZ is not None:
                    dA, dZ = A + dAZ[0], Z + dAZ[1]
                    if dA > 0 and dZ >= 0 and dA >= dZ:
                        d_sym = z_sym.get(dZ)
                        if d_sym:
                            d_lo  = d_sym.lower()
                            d_id  = f"nuclide:{dA}{d_lo}"
                            d_txt = _nuc_txt(d_sym, dA, dZ)
                            _emit(nuc_id, nuc_txt, "Nuclide",
                                  "decays_to", "decays to",
                                  d_id, d_txt, "Nuclide", prov)

    # ── Write outputs ────────────────────────────────────────────────────────
    df = pd.DataFrame(rows, columns=[
        "head_id", "relation_id", "tail_id",
        "head_text", "relation_text", "tail_text",
        "head_type", "tail_type",
        "source_domain", "provenance", "year", "doi",
    ])
    df = df.drop_duplicates()
    df["year"] = df["year"].astype("Int64")

    # Ensure no nulls (validate_kg.py requires this)
    for col in ["head_id", "relation_id", "tail_id",
                "head_text", "relation_text", "tail_text",
                "head_type", "tail_type", "source_domain", "provenance", "doi"]:
        assert df[col].notna().all(), f"null found in {col}"

    df.to_parquet(os.path.join(PROC, "triples.parquet"), index=False)
    print(f"\n[output] triples.parquet written  ({len(df):,} rows)")

    ent_df = (pd.DataFrame([(k, v[0], v[1]) for k, v in ent.items()],
                           columns=["id", "text", "type"])
              .sort_values("id"))
    ent_df.to_csv(os.path.join(PROC, "entities.tsv"), sep="\t", index=False)
    print(f"[output] entities.tsv written      ({len(ent_df):,} rows)")

    rel_df = pd.DataFrame(sorted(rels.items()),
                          columns=["relation_id", "relation_text"])
    rel_df.to_csv(os.path.join(PROC, "relations.tsv"), sep="\t", index=False)
    print(f"[output] relations.tsv written     ({len(rel_df):,} rows)")

    print(f"\n=== SUMMARY ===")
    print(f"triples  : {len(df):,}")
    print(f"entities : {len(ent_df):,}")
    print(f"relations: {len(rel_df)}")
    print("\nRelation counts:")
    print(df["relation_id"].value_counts().to_string())


if __name__ == "__main__":
    harvest_nubase()
