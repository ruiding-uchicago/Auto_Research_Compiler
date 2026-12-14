"""The lane's colorimetry shelf and its from-scratch CIE core.

WHY THIS FILE EXISTS AT ALL
---------------------------
There was no colorimetry anywhere in this lane -- `cie1931|cielab|ciede2000|colorimet`
matched zero files in `src/`, `workers/` and `tools/` -- and none of `colour`,
`colour-science` or `colormath` is installed in any interpreter the lane borrows. The
optics engines are per-wavelength: `grcwa_grating` and `meep_fdtd` both exclude dispersion
and `solcore_optics` takes one scalar n and k. Broadband colour was simply absent.

It is written from scratch, with no colour-library import anywhere, for a reason that is
not purity: the published libraries are the things being CHECKED. `colormath.delta_e_cie2000`
is the routine the reference loop's own code calls, and ruling it out as the source of a downstream
discrepancy required an independent implementation to rule it out against. Both agree with
the Sharma reference set -- ours to 3.553e-15, colormath 3.0.0 to 4.774e-14 -- so their
arithmetic is not the problem, and that had to be established before anything else could be
called theirs.

WHAT IS ON THE SHELF, AND WHERE IT CAME FROM
--------------------------------------------
Four tables, all plain CSV so a caller can read, diff or replace them, and one TSV:

  `_colorimetry_cmfs_cie_1931_2deg.csv`   CIE 1931 2 deg colour-matching functions,
                                          360-830 nm at 1 nm, 471 rows.
  `_colorimetry_cmfs_cie_2015_2deg.csv`   CIE 2015 2 deg (CIE 170-2, cone-fundamental
                                          based), 390-830 nm at 1 nm, 441 rows.
  `_colorimetry_illuminant_d65.csv`       CIE standard illuminant D65 relative SPD,
                                          300-780 nm at 5 nm, 97 rows.
  `_colorimetry_sharma_pairs.csv`         the 34 CIEDE2000 verification pairs of Sharma,
                                          Wu & Dalal, Color Res. Appl. 30(1) 21-30 (2005),
                                          with the accompanying spreadsheet's own
                                          full-precision dE2000, not the paper's 4-decimal
                                          print.
  `_colorimetry_spectra_bulk.tsv`         36 measured UV-Vis absorbance traces of copolymer
                                          solutions in chloroform, 351-799 nm at 1 nm,
                                          released by the source group.

The three CIE tables were exported from `colour-science` 0.4.7's published CIE datasets into
CSV. They are CIE tables; the export is a format change, not a source.

THE TWO OBSERVERS ARE NOT A CHOICE THIS FILE MAKES
---------------------------------------------------
Both are here because the pipeline this shelf exists to check uses BOTH: CIE 1931 2 deg in
the in-loop code, CIE 2015 2 deg in the methods section and the database. Measured over the
36 released spectra, the two disagree by 0.43 to 2.53 dE00, median 1.16 -- larger, at the
top, than the 2.3 the same group calls barely discernible. That disagreement is real, it is
theirs, and an engine publishing a dE without it publishes it narrower than the spread
already sitting inside their own code.

READING IT
----------
    import _colorimetry as col

    col.ciede2000(lab1, lab2)                  # the scalar reference implementation
    col.weights("cie_1931_2deg", "d65")        # precomputed integration weights
    col.labs_from_transmittance(T, w, wp)      # (n, n_grid) -> (n, 3), one call
    col.SPECTRA[7]                             # a shelf entry, a plain dict
    col.spectrum_codes()                       # every code, sorted
    col.sharma_pairs()                         # [(lab1, lab2, dE2000_reference), ...]

`PHYSROUTE_COLORIMETRY_SHELF=off` loads an empty spectrum table, the same escape hatch
`_polymer_library` and `_sheet_library` give theirs, so a rebuild does not read back the
file it is about to overwrite. The CIE tables are not switchable off: without them there is
no arithmetic to do.
"""

from __future__ import annotations

import math
import os

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))

CMF_FILES = {
    "cie_1931_2deg": os.path.join(_HERE, "_colorimetry_cmfs_cie_1931_2deg.csv"),
    "cie_2015_2deg": os.path.join(_HERE, "_colorimetry_cmfs_cie_2015_2deg.csv"),
}
ILLUMINANT_FILES = {
    "d65": os.path.join(_HERE, "_colorimetry_illuminant_d65.csv"),
}
SHARMA_FILE = os.path.join(_HERE, "_colorimetry_sharma_pairs.csv")
SPECTRA_SHELF = os.path.join(_HERE, "_colorimetry_spectra_bulk.tsv")

#: Codes the registry and the workers use for the observer, in the order they are declared.
OBSERVER_CODES = ("cie_1931_2deg", "cie_2015_2deg")
#: Codes for the reference-white convention. See `whitepoint` for why this is not a default.
WHITEPOINT_CODES = ("chromaticity", "integrated")
#: Codes for what happens outside the measured support. See `resample_absorbance`.
OUT_OF_BAND_CODES = ("hold_the_end_values", "zero")


# ---------------------------------------------------------------------------
# CIEDE2000, Sharma / Wu / Dalal 2005 formulation
# ---------------------------------------------------------------------------

def ciede2000(lab1, lab2, k_L=1.0, k_C=1.0, k_H=1.0):
    """CIEDE2000 colour difference between two CIE L*a*b* triples.

    Follows Sharma, Wu & Dalal, *Color Res. Appl.* 30(1) 21-30 (2005), including the three
    branch conditions their paper adds to CIE 142-2001: the hue difference wrap, the mean-hue
    wrap, and the C1'C2' = 0 degenerate case where hue is undefined and the hue terms drop out.

    Two of those branches are NOT verified by the 34-pair set and this docstring will not
    claim they are: with C1'C2' = 0, dH' = 2*sqrt(C1'C2')*sin(dh'/2) is zero whatever dh' is,
    so the hue term drops out of dE and S_H never enters. Deleting either branch leaves the
    reference check passing at 3.6e-15. They are kept because the standard specifies them and
    a caller may read h' out of this file directly, not because the set covers them.
    """
    L1, a1, b1 = (float(v) for v in lab1)
    L2, a2, b2 = (float(v) for v in lab2)

    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)

    C_bar7 = C_bar ** 7
    G = 0.5 * (1.0 - math.sqrt(C_bar7 / (C_bar7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = math.hypot(a1p, b1)
    C2p = math.hypot(a2p, b2)

    # hue angles in [0, 360); undefined -- and by convention zero -- when a' and b' both vanish
    h1p = 0.0 if (a1p == 0.0 and b1 == 0.0) else math.degrees(math.atan2(b1, a1p)) % 360.0
    h2p = 0.0 if (a2p == 0.0 and b2 == 0.0) else math.degrees(math.atan2(b2, a2p)) % 360.0

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p == 0.0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180.0:
        dhp = h2p - h1p
    elif h2p - h1p > 180.0:
        dhp = h2p - h1p - 360.0
    else:
        dhp = h2p - h1p + 360.0
    dHp = 2.0 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) / 2.0)

    Lp_bar = 0.5 * (L1 + L2)
    Cp_bar = 0.5 * (C1p + C2p)

    if C1p * C2p == 0.0:
        hp_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180.0:
        hp_bar = 0.5 * (h1p + h2p)
    elif h1p + h2p < 360.0:
        hp_bar = 0.5 * (h1p + h2p + 360.0)
    else:
        hp_bar = 0.5 * (h1p + h2p - 360.0)

    T = (1.0
         - 0.17 * math.cos(math.radians(hp_bar - 30.0))
         + 0.24 * math.cos(math.radians(2.0 * hp_bar))
         + 0.32 * math.cos(math.radians(3.0 * hp_bar + 6.0))
         - 0.20 * math.cos(math.radians(4.0 * hp_bar - 63.0)))

    d_theta = 30.0 * math.exp(-(((hp_bar - 275.0) / 25.0) ** 2))
    Cp_bar7 = Cp_bar ** 7
    R_C = 2.0 * math.sqrt(Cp_bar7 / (Cp_bar7 + 25.0 ** 7))

    S_L = 1.0 + (0.015 * (Lp_bar - 50.0) ** 2) / math.sqrt(20.0 + (Lp_bar - 50.0) ** 2)
    S_C = 1.0 + 0.045 * Cp_bar
    S_H = 1.0 + 0.015 * Cp_bar * T
    R_T = -math.sin(math.radians(2.0 * d_theta)) * R_C

    tL = dLp / (k_L * S_L)
    tC = dCp / (k_C * S_C)
    tH = dHp / (k_H * S_H)
    return math.sqrt(tL * tL + tC * tC + tH * tH + R_T * tC * tH)


# ---------------------------------------------------------------------------
# CIE XYZ -> CIE L*a*b*
# ---------------------------------------------------------------------------

LAB_EPS = 216.0 / 24389.0     # (6/29)^3, the CIE 15 exact rational form
LAB_KAPPA = 24389.0 / 27.0    # (29/3)^3


def _lab_f(t):
    return np.where(t > LAB_EPS, np.cbrt(t), (LAB_KAPPA * t + 16.0) / 116.0)


def xyz_to_lab(XYZ, whitepoint_xyz):
    """CIE L*a*b* from tristimulus values, both on the same 0-1 (or both 0-100) scale.

    Accepts a single triple or an (n, 3) block; returns the same shape.
    """
    XYZ = np.atleast_2d(np.asarray(XYZ, dtype=float))
    f = _lab_f(XYZ / np.asarray(whitepoint_xyz, dtype=float)[None, :])
    out = np.column_stack([116.0 * f[:, 1] - 16.0,
                           500.0 * (f[:, 0] - f[:, 1]),
                           200.0 * (f[:, 1] - f[:, 2])])
    return out


# ---------------------------------------------------------------------------
# the spectral tables
# ---------------------------------------------------------------------------

def _load_csv(path):
    raw = np.loadtxt(path, delimiter=",", skiprows=1)
    return raw[:, 0], raw[:, 1:]


def cmfs(observer):
    """Colour-matching functions on their own native 1 nm grid, as (grid, (x, y, z))."""
    if observer not in CMF_FILES:
        raise ValueError("unknown observer %r; this shelf carries %s"
                         % (observer, list(CMF_FILES)))
    return _load_csv(CMF_FILES[observer])


def illuminant(name):
    if name not in ILLUMINANT_FILES:
        raise ValueError("unknown illuminant %r; this shelf carries %s"
                         % (name, list(ILLUMINANT_FILES)))
    grid, cols = _load_csv(ILLUMINANT_FILES[name])
    return grid, cols[:, 0]


def weights(observer="cie_1931_2deg", illuminant_name="d65", grid_step_nm=1.0):
    """Integration grid and the three weights k*S(l)*xbar(l) on it, 0-100 scale.

    X = k int S(l) T(l) xbar(l) dl with k = 100 / int S(l) ybar(l) dl, by the rectangle
    rule on a uniform grid -- what a 1 nm table makes exact to the width of the table, and
    the summation the CIE itself specifies. Pulling the weights out of the per-spectrum
    path is what makes the reachability sweep below affordable: a Lab is then one matrix
    product, not a resample and three interpolations per candidate.
    """
    cmf_grid, cmf_cols = cmfs(observer)
    ill_grid, ill_vals = illuminant(illuminant_name)

    lo = max(cmf_grid[0], ill_grid[0])
    hi = min(cmf_grid[-1], ill_grid[-1])
    grid = np.arange(lo, hi + 0.5 * grid_step_nm, grid_step_nm)

    S = np.interp(grid, ill_grid, ill_vals)
    bars = np.column_stack([np.interp(grid, cmf_grid, cmf_cols[:, i]) for i in range(3)])
    k = 100.0 / np.sum(S * bars[:, 1])
    return grid, k * S[:, None] * bars


# CIE 15 published chromaticity of D65. This is the whitepoint `colour.XYZ_to_Lab` uses by
# default, and therefore the one the reference loop used without saying so.
CHROMATICITY_XY = {
    ("cie_1931_2deg", "d65"): (0.3127, 0.3290),
    ("cie_2015_2deg", "d65"): (0.3127, 0.3290),
}


def whitepoint(observer="cie_1931_2deg", illuminant_name="d65", grid_step_nm=1.0,
               convention="chromaticity"):
    """Reference-white tristimulus for an observer/illuminant pair, 0-100 scale.

    THIS IS A NAMED ARGUMENT AND NOT A DEFAULT ANYWHERE ABOVE IT, and that is a measured
    decision rather than a stylistic one: on the source group's own 36 spectra the two
    conventions are the difference between reproducing their Lab to 4.6e-9 dE00 and missing
    it by 0.59, and which one they used is stated nowhere in their code.

    `"integrated"` integrates the perfect diffuser through the same tables the sample went
    through -- self-consistent by construction. `"chromaticity"` uses the CIE's own
    published xy for the illuminant, which is what `colour.XYZ_to_Lab` defaults to and hence
    what their loop got; reproducing their Lab requires it.
    """
    if convention == "integrated":
        grid, w = weights(observer, illuminant_name, grid_step_nm)
        return w.sum(axis=0)
    if convention == "chromaticity":
        x, y = CHROMATICITY_XY[(observer, illuminant_name)]
        return np.array([x / y, 1.0, (1.0 - x - y) / y]) * 100.0
    raise ValueError("unknown whitepoint convention %r; this shelf carries %s"
                     % (convention, list(WHITEPOINT_CODES)))


def resample_absorbance(wavelength_nm, absorbance, grid, out_of_band="hold_the_end_values"):
    """Linear resample of an absorbance trace onto `grid`, with a declared out-of-band rule.

    `"hold_the_end_values"` continues the measured end values, the CIE 15 recommendation for
    a truncated measurement. `"zero"` treats the unmeasured region as transparent. There is
    no third choice that is not a guess, and the caller has to say which one it wants --
    which is why this is an argument and why the engine above turns a gate on it.
    """
    wl = np.asarray(wavelength_nm, dtype=float)
    a = np.asarray(absorbance, dtype=float)
    if out_of_band == "hold_the_end_values":
        left, right = a[0], a[-1]
    elif out_of_band == "zero":
        left = right = 0.0
    else:
        raise ValueError("unknown out-of-band rule %r; this shelf carries %s"
                         % (out_of_band, list(OUT_OF_BAND_CODES)))
    return np.interp(grid, wl, a, left=left, right=right)


def absorbance_to_transmittance(absorbance, blank_absorbance=2.0):
    """The reference loop's transmittance convention, T = 10^(blank - A) / 100.

    `blank_absorbance = 2.0` is their literal `10**(2-A)` followed by their `/100`, which
    together are plain Beer-Lambert T = 10^-A. Any other blank is not, and the engine gates
    on the consequence: a blank above the trace's own floor puts T above one, which is a
    sample that emits more light than was shone at it.
    """
    return 10.0 ** (blank_absorbance - np.asarray(absorbance, dtype=float)) / 100.0


def labs_from_transmittance(transmittance, w, whitepoint_xyz):
    """Lab for one transmittance row or an (n, n_grid) block, in one matrix product."""
    T = np.atleast_2d(np.asarray(transmittance, dtype=float))
    return xyz_to_lab(T @ w, whitepoint_xyz)


# ---------------------------------------------------------------------------
# the Sharma verification set
# ---------------------------------------------------------------------------

def sharma_pairs():
    """The 34 verification pairs as [(lab1, lab2, reference_dE2000), ...].

    The reference column is the spreadsheet's full-precision value from Sharma's own page,
    not the paper's 4-decimal print, so a check against it means what it says.
    """
    out = []
    with open(SHARMA_FILE, "r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split(",")
        idx = {name: i for i, name in enumerate(header)}
        for line in handle:
            if not line.strip():
                continue
            v = line.rstrip("\n").split(",")
            out.append((
                [float(v[idx["L1"]]), float(v[idx["a1"]]), float(v[idx["b1"]])],
                [float(v[idx["L2"]]), float(v[idx["a2"]]), float(v[idx["b2"]])],
                float(v[idx["dE2000_spreadsheet"]]),
            ))
    return out


# ---------------------------------------------------------------------------
# the spectrum shelf
# ---------------------------------------------------------------------------

SHELF_FIELDS = ("code", "name", "source_row", "loop_group",
                "smiles_a", "percent_a", "smiles_b", "percent_b", "smiles_c", "percent_c",
                "wavelength_start_nm", "wavelength_step_nm", "n_points",
                "absorbance_normalisation", "reference_L", "reference_a", "reference_b",
                "reference_lab_pairing", "recovered_target_L", "recovered_target_a",
                "recovered_target_b", "absorbance")

_FLOAT_FIELDS = ("percent_a", "percent_b", "percent_c", "wavelength_start_nm",
                 "wavelength_step_nm", "reference_L", "reference_a", "reference_b",
                 "recovered_target_L", "recovered_target_a", "recovered_target_b")
_INT_FIELDS = ("code", "source_row", "n_points")


def _shelf_disabled():
    return os.environ.get("PHYSROUTE_COLORIMETRY_SHELF", "").strip().lower() in (
        "off", "0", "false", "no")


def _load_spectra():
    if _shelf_disabled() or not os.path.exists(SPECTRA_SHELF):
        return {}
    out = {}
    with open(SPECTRA_SHELF, "r", encoding="utf-8") as handle:
        header = None
        for number, line in enumerate(handle, 1):
            if line.startswith("#") or not line.strip():
                continue
            values = line.rstrip("\n").split("\t")
            if header is None:
                header = tuple(values)
                if header != SHELF_FIELDS:
                    raise RuntimeError("%s: header is %s, expected %s"
                                       % (SPECTRA_SHELF, list(header), list(SHELF_FIELDS)))
                continue
            if len(values) != len(SHELF_FIELDS):
                raise RuntimeError("%s:%d: expected %d columns, found %d"
                                   % (SPECTRA_SHELF, number, len(SHELF_FIELDS), len(values)))
            entry = {}
            for field, text in zip(SHELF_FIELDS, values):
                if field == "absorbance":
                    entry[field] = [float(x) for x in text.split(",")]
                elif field in _INT_FIELDS:
                    entry[field] = int(text)
                elif field in _FLOAT_FIELDS:
                    entry[field] = float(text) if text != "" else None
                else:
                    entry[field] = text
            code = entry["code"]
            if code in out:
                raise RuntimeError("%s:%d: spectrum code %d is already defined"
                                   % (SPECTRA_SHELF, number, code))
            out[code] = entry
    return out


SPECTRA = _load_spectra()


def spectrum_codes():
    return sorted(SPECTRA)


def spectrum(code):
    """The shelf entry for `code`, with its wavelength axis expanded, or a KeyError."""
    entry = dict(SPECTRA[int(code)])
    n = entry["n_points"]
    entry["wavelength_nm"] = (entry["wavelength_start_nm"]
                              + entry["wavelength_step_nm"] * np.arange(n))
    entry["absorbance"] = np.asarray(entry["absorbance"], dtype=float)
    return entry
