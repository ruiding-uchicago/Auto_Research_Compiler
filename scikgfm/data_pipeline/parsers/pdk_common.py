"""Shared helpers for the open-PDK family of KGs (sky130, gf180mcu, ihp_sg13g2).

All three harvests convert a foundry Process Design Kit (a code repository of
SPICE model cards, technology files, design-rule tables and characterization
data) into the unified triple schema of ``data_pipeline/README.md``.

Design decisions shared by the three harvests
---------------------------------------------
* **Hierarchy, not flat attributes.**  The value of a PDK is the
  process -> device -> compact-model -> corner/temperature chain and the
  layer -> design-rule chain.  We never flatten to ``device has-property value``.
* **Numbers are binned** (the harvest conventions 3).  Bin edges are *physically
  meaningful* semiconductor ranges (standard CMOS voltage domains, decade-ish
  lithographic dimensions, JEDEC-style temperature ranges), never quantiles --
  a PDK's value distribution is an artifact of which devices the foundry chose
  to offer, so quantiles over it would not be meaningful.
* **Measurement events are reified** (the harvest conventions 4) wherever a measured value
  depends on temperature / bias / lot / wafer.

Bin ids follow ``bin:<property>_<lo>_<hi>_<unit>``; a leading ``m`` denotes a
negative edge (``m40`` = -40) because ids may not contain whitespace and we keep
them ASCII-safe.
"""
from __future__ import annotations

import math
import re
from typing import Sequence

# ---------------------------------------------------------------------------
# id / text normalization
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")
_BAD = re.compile(r"[^a-z0-9._+\-/]+")


def norm_id(text: str) -> str:
    """Lowercase, collapse whitespace to '_', strip characters that break ids."""
    s = _WS.sub("_", str(text).strip().lower())
    s = _BAD.sub("_", s)
    s = re.sub(r"_{2,}", "_", s).strip("_")
    return s


def mk(prefix: str, text: str) -> str:
    """Build a ``prefix:normalized`` entity id."""
    return f"{prefix}:{norm_id(text)}"


# ---------------------------------------------------------------------------
# numeric binning
# ---------------------------------------------------------------------------
def _edge(x: float) -> str:
    """Format one bin edge for use inside an entity id."""
    if x == -math.inf:
        return "min"
    if x == math.inf:
        return "max"
    s = f"{x:g}"
    return s.replace("-", "m").replace(".", "p")


def _edge_text(x: float) -> str:
    if x == -math.inf:
        return "<"
    if x == math.inf:
        return ">"
    return f"{x:g}"


def bin_value(prop: str, value: float, edges: Sequence[float], unit: str,
              unit_text: str | None = None) -> tuple[str, str] | None:
    """Bin ``value`` into ``edges`` -> ``(bin_id, bin_text)``.

    ``edges`` is an ascending sequence of cut points; the outer edges may be
    ``-inf`` / ``inf``.  Half-open ``[lo, hi)`` except the last bin, which is
    closed.  Returns ``None`` when the value is out of range or not finite, so
    callers can skip rather than fabricate.
    """
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(v):
        return None
    ut = unit_text if unit_text is not None else unit
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        last = i == len(edges) - 2
        if (lo <= v < hi) or (last and v == hi):
            bid = f"bin:{prop}_{_edge(lo)}_{_edge(hi)}_{unit}"
            if lo == -math.inf:
                btext = f"< {_edge_text(hi)} {ut}"
            elif hi == math.inf:
                btext = f"> {_edge_text(lo)} {ut}"
            else:
                btext = f"{_edge_text(lo)}-{_edge_text(hi)} {ut}"
            return bid, btext
    return None


# ---------------------------------------------------------------------------
# Physically meaningful bin edges, shared across the three PDKs so that the
# same physical quantity bins identically in every foundry's KG.
# ---------------------------------------------------------------------------

# Nominal operating-voltage domains offered by open PDKs span 1.2 V core logic
# up to 20 V drain-extended devices.  Edges follow the standard domain families.
VOLTAGE_EDGES = [0.0, 2.0, 4.0, 7.0, 15.0, 30.0]

# Lithographic dimensions (min width / spacing / enclosure), in micrometres.
# Decade-ish edges spanning sub-100 nm rules up to coarse top-metal rules.
DIMENSION_EDGES_UM = [0.0, 0.1, 0.2, 0.5, 1.0, 3.0, 10.0, math.inf]

# Temperature, degrees Celsius.  Edges are the standard commercial /
# industrial / automotive characterization points.
TEMPERATURE_EDGES_C = [-55.0, -40.0, 0.0, 27.0, 85.0, 125.0, 175.0]

# Sheet resistance, ohm/square -- decades.
SHEET_RES_EDGES = [0.0, 1.0, 10.0, 100.0, 1000.0, 10000.0, math.inf]

# Device channel length / width in micrometres (same decades as dimensions).
GEOMETRY_EDGES_UM = DIMENSION_EDGES_UM


def bin_voltage(v: float):
    return bin_value("voltage", v, VOLTAGE_EDGES, "v", "V")


def bin_dimension(v_um: float, prop: str = "dimension"):
    return bin_value(prop, v_um, DIMENSION_EDGES_UM, "um", "um")


def bin_temperature(c: float):
    return bin_value("temperature", c, TEMPERATURE_EDGES_C, "c", "C")


def bin_sheet_res(r: float):
    return bin_value("sheet_resistance", r, SHEET_RES_EDGES, "ohm_sq", "ohm/sq")


def bin_geometry(v_um: float, prop: str):
    """Bin a device geometry (``prop`` is e.g. ``channel_length``)."""
    return bin_value(prop, v_um, GEOMETRY_EDGES_UM, "um", "um")


# ---------------------------------------------------------------------------
# signed decade bins, for electrical specs whose units and magnitudes vary
# wildly (V, uA/um, pA/um, mV/dec, ohm/sq, fF/um2 ...).
# ---------------------------------------------------------------------------
# Powers of ten, mirrored about zero.  Decades are the physically meaningful
# granularity for device electrical parameters, and tagging the bin with the
# parameter and unit keeps each bin interpretable (e.g. 100-1000 uA/um).
DECADE_EDGES = [-math.inf, -1000.0, -100.0, -10.0, -1.0, -0.1, -0.01, 0.0,
                0.01, 0.1, 1.0, 10.0, 100.0, 1000.0, math.inf]

_UNIT_MAP = {
    "v": "v", "mv": "mv", "uv": "uv",
    "ua/um": "ua_um", "μa/um": "ua_um", "ua/μm": "ua_um",
    "pa/um": "pa_um", "pa/μm": "pa_um", "na/um": "na_um",
    "mv/dec": "mv_dec", "v/um": "v_um",
    "ohm/sq": "ohm_sq", "□/sq": "ohm_sq", "ohm": "ohm",
    "ff/um2": "ff_um2", "af/um2": "af_um2",
    "%": "pct", "ppm/c": "ppm_c", "a": "a", "ma": "ma", "ua": "ua",
    "na": "na", "pa": "pa", "f": "f", "pf": "pf", "ff": "ff",
}


def norm_unit(unit: str) -> str:
    """Normalize a unit string to an id-safe token."""
    u = _WS.sub("", str(unit).strip().lower())
    u = u.replace("μ", "u").replace("µ", "u").replace("□", "ohm")
    if u in _UNIT_MAP:
        return _UNIT_MAP[u]
    return norm_id(u.replace("/", "_").replace("^", "")) or "unitless"


def bin_decade(prop: str, value: float, unit: str):
    """Bin an electrical value into signed decades, tagged with prop+unit."""
    u = norm_unit(unit)
    return bin_value(f"{prop}_{u}" if u else prop, value, DECADE_EDGES, "",
                     unit_text=str(unit).strip())


# ---------------------------------------------------------------------------
# voltage tokens embedded in open-PDK device names
# ---------------------------------------------------------------------------
# sky130 / gf180mcu encode the nominal voltage in the device name:
#   nfet_01v8 -> 1.8 V ;  nfet_03v3 -> 3.3 V ;  pfet_g5v0d10v5 -> 5.0 V gate,
#   10.5 V drain.  We take the FIRST token as the gate/nominal domain.
_VTOK = re.compile(r"(?<![a-z0-9])(\d{1,2})v(\d)(?![0-9])")


def voltage_tokens(name: str) -> list[float]:
    """Return every ``NNvM`` voltage encoded in a device name, in order."""
    return [float(f"{a}.{b}") for a, b in _VTOK.findall(str(name).lower())]


def nominal_voltage(name: str) -> float | None:
    """The nominal (gate) voltage encoded in a device name, if any."""
    vs = voltage_tokens(name)
    return vs[0] if vs else None


def voltage_domain_class(v: float) -> tuple[str, str]:
    """Discrete voltage-domain node, e.g. 1.8 -> (class:voltage_domain_1v8, ...).

    Kept alongside the numeric bin: the domain is a genuine *category* a foundry
    offers (a '3.3 V device'), and it is the node that recurs across foundries.
    """
    s = f"{v:g}".replace(".", "v")
    if "v" not in s:
        s = s + "v0"
    return f"class:voltage_domain_{s}", f"{v:g} V domain"


# ---------------------------------------------------------------------------
# process corners
# ---------------------------------------------------------------------------
CORNER_TEXT = {
    "tt": "typical-typical corner",
    "ff": "fast-fast corner",
    "ss": "slow-slow corner",
    "fs": "fast-nMOS slow-pMOS corner",
    "sf": "slow-nMOS fast-pMOS corner",
    "typical": "typical corner",
    "fast": "fast corner",
    "slow": "slow corner",
    "nom": "nominal corner",
    "min": "minimum corner",
    "max": "maximum corner",
    "hot": "hot corner",
    "cold": "cold corner",
    "mc": "monte-carlo statistical corner",
    "stat": "statistical corner",
    "mismatch": "mismatch corner",
}


def corner_node(tok: str) -> tuple[str, str]:
    t = norm_id(tok)
    return f"class:{t}_corner", CORNER_TEXT.get(t, f"{tok} corner")
