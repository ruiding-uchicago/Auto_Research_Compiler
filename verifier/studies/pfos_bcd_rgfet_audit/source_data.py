#!/usr/bin/env python3
"""Extract exact machine-readable empirical records from the pinned XLSX files."""

from __future__ import annotations

import json
import math
import zipfile
from pathlib import Path
from typing import Any

from io_utils import ROOT, envelope, file_record, sha256_bytes, write_json
from xlsx_minimal import read_workbook


RAW = ROOT / "sources" / "raw"
FIG1 = RAW / "nature_source_data_fig1.xlsx"
FIG2 = RAW / "nature_source_data_fig2.xlsx"
FIG3 = RAW / "nature_source_data_fig3.xlsx"


# --- measured-data extraction constants, lifted 2026-08-18 for config.json -------------
# The threshold-current definition used to read Vth off the published transfer curves.
# --- config hook: module-level inputs read from config.json ---
# Every module-level input below reads its value from `config.json` beside this file and
# falls back to the literal that was already here. Delete config.json and nothing changes.
import json as _json
import os as _os

# A multi-script study may keep some of its inputs in a subdirectory (studies/<id>/workers/).
# There is still ONE config.json, in the study root, so look in this file's own directory
# first and then one level up -- and no further, so a file can never reach another study's.
_STUDIO_CONFIG_DIR = _os.path.dirname(_os.path.abspath(__file__))
_STUDIO_CONFIG_PATH = _os.path.join(_STUDIO_CONFIG_DIR, "config.json")
if not _os.path.isfile(_STUDIO_CONFIG_PATH):
    _STUDIO_CONFIG_PATH = _os.path.join(
        _os.path.dirname(_STUDIO_CONFIG_DIR), "config.json")
try:
    with open(_STUDIO_CONFIG_PATH, encoding="utf-8") as _fh:
        _STUDIO_DOC = _json.load(_fh)
    _STUDIO_CONFIG = _STUDIO_DOC.get("values", {}) if isinstance(_STUDIO_DOC, dict) else {}
except Exception:
    _STUDIO_CONFIG = {}


def _coerce(value, default):
    """Restore the container types JSON cannot carry, using the in-source default as shape."""
    if isinstance(default, tuple):
        if isinstance(value, (list, tuple)):
            if len(value) == len(default):
                return tuple(_coerce(v, d) for v, d in zip(value, default))
            proto = default[0] if default else None
            return tuple(_coerce(v, proto) for v in value)
        return value
    if isinstance(default, set):
        return set(value) if isinstance(value, (list, tuple, set)) else value
    if isinstance(default, list) and isinstance(value, (list, tuple)):
        if len(value) == len(default):
            return [_coerce(v, d) for v, d in zip(value, default)]
        proto = default[0] if default else None
        return [_coerce(v, proto) for v in value]
    if isinstance(default, dict) and isinstance(value, dict):
        keymap = {str(k): k for k in default}
        out = {}
        for k, v in value.items():
            rk = keymap.get(k, k)
            out[rk] = _coerce(v, default.get(rk))
        return out
    return value


def _cfg(name, default):
    if name in _STUDIO_CONFIG:
        return _coerce(_STUDIO_CONFIG[name], default)
    return default


THRESHOLD_CURRENT_A = _cfg("THRESHOLD_CURRENT_A", 1.0e-6)
# Fig. 3a is an equal-molar selectivity panel; this is the concentration every analyte
# was tested at.
EQUAL_TEST_CONCENTRATION_NM = _cfg("EQUAL_TEST_CONCENTRATION_NM", 0.2)
# Fig. 2c must contain exactly this many finite calibration records.
CALIBRATION_ROW_COUNT = _cfg("CALIBRATION_ROW_COUNT", 13)
# The measurement context the paper reports, carried verbatim into the record.
MEASUREMENT_DRAIN_VOLTAGE_V = _cfg("MEASUREMENT_DRAIN_VOLTAGE_V", 0.05)
MEASUREMENT_GATE_SCAN_V = _cfg("MEASUREMENT_GATE_SCAN_V", [0.0, 1.5])  # the gate scan window the paper reports, V
MEASUREMENT_REPORTED_CYCLE = _cfg("MEASUREMENT_REPORTED_CYCLE", 20)  # which measurement cycle the reported curves come from


def _rows(path: Path, sheet: str) -> list[tuple[Any, ...]]:
    workbook = read_workbook(path)
    if sheet not in workbook:
        raise ValueError(f"{path}: missing sheet {sheet!r}")
    return workbook[sheet]


def _crossing(x: list[float], y: list[float], target: float) -> float:
    for x0, x1, y0, y1 in zip(x, x[1:], y, y[1:]):
        if (y0 - target) * (y1 - target) <= 0.0 and y1 != y0:
            return x0 + (target - y0) * (x1 - x0) / (y1 - y0)
    raise ValueError(f"curve does not bracket target current {target}")


def verify_figshare_archive() -> dict[str, Any]:
    archive_path = RAW / "figshare_source_data_29906609_v1.zip"
    members = {
        "Source Data for Figs 1-3/Source Data for Figure 1.xlsx": FIG1,
        "Source Data for Figs 1-3/Source Data for Figure 2.xlsx": FIG2,
        "Source Data for Figs 1-3/Source Data for Figure 3.xlsx": FIG3,
    }
    checks = []
    with zipfile.ZipFile(archive_path) as archive:
        for member, publisher_path in members.items():
            archived = archive.read(member)
            publisher = publisher_path.read_bytes()
            checks.append(
                {
                    "archive_member": member,
                    "publisher_path": str(publisher_path.relative_to(ROOT)),
                    "byte_identical": archived == publisher,
                    "sha256": sha256_bytes(archived),
                    "bytes": len(archived),
                }
            )
    if not all(item["byte_identical"] for item in checks):
        raise ValueError("Figshare archive members differ from publisher XLSX downloads")
    return {"archive": file_record(archive_path), "member_checks": checks}


def extract_calibration() -> list[dict[str, float]]:
    rows = _rows(FIG2, "panel c")
    if rows[0][1:4] != ("Concentrations )", "DeltaVth", "Standard Error"):
        # The literal source uses a Greek delta. Keep a tolerant exact alternative
        # because the minimal XML parser returns the Unicode string verbatim.
        if rows[0][1:4] != ("Concentrations )", "\u0394Vth", "Standard Error"):
            raise ValueError(f"unexpected Fig. 2c headers: {rows[0]}")
    if rows[1][1:4] != ("ng/L = ppt", "mV", "mV"):
        raise ValueError(f"unexpected Fig. 2c units: {rows[1]}")
    return [
        {
            "added_PFOS_concentration_ppt": float(row[1]),
            "delta_Vth_mV": float(row[2]),
            "standard_error_mV": float(row[3]),
        }
        for row in rows[2:]
        if row[1] is not None
    ]


def extract_representative_transfer() -> dict[str, Any]:
    rows = _rows(FIG2, "panel b")
    labels = list(rows[2][2:])
    gate = [float(row[1]) for row in rows[3:] if row[1] is not None]
    thresholds: dict[str, float] = {}
    for offset, label in enumerate(labels, start=2):
        current = [float(row[offset]) for row in rows[3:] if row[1] is not None]
        thresholds[str(label)] = _crossing(gate, current, THRESHOLD_CURRENT_A)
    return {
        "source_sheet": "Fig. 2 panel b",
        "threshold_definition_A": THRESHOLD_CURRENT_A,
        "representative_threshold_voltage_V": thresholds,
        "blank_tap_water_threshold_V": thresholds["blank tap water"],
        "point_count": len(gate),
    }


def extract_selectivity() -> list[dict[str, Any]]:
    rows = _rows(FIG3, "panel a")
    if rows[1][2:4] != (1, 1):
        raise ValueError(f"unexpected dimensionless Fig. 3a units: {rows[1]}")
    return [
        {
            "analyte": str(row[1]),
            "percent_of_PFOS_response": float(row[2]),
            "standard_error_percentage_points": float(row[3]),
            "equal_test_concentration_nM": EQUAL_TEST_CONCENTRATION_NM,
        }
        for row in rows[2:]
        if row[1] is not None
    ]


def extract_qcm() -> list[dict[str, Any]]:
    rows = _rows(FIG3, "panel d")
    labels = rows[2]
    analytes = [str(labels[index]) for index in (2, 4, 6, 8)]
    output = []
    for row in rows[3:]:
        for analyte_index, column in enumerate((2, 4, 6, 8)):
            output.append(
                {
                    "concentration_mM": float(row[1]),
                    "analyte": analytes[analyte_index],
                    "adsorbed_density_per_nm2": float(row[column]),
                    "standard_error_per_nm2": float(row[column + 1]),
                    "matrix": "tap water",
                }
            )
    return output


def build_payload() -> dict[str, Any]:
    claims_path = ROOT / "sources" / "literature_claims.json"
    claims = json.loads(claims_path.read_text(encoding="utf-8"))
    calibration = extract_calibration()
    if len(calibration) != CALIBRATION_ROW_COUNT or not all(
        math.isfinite(value)
        for row in calibration
        for value in row.values()
    ):
        raise ValueError("Fig. 2c calibration does not contain %d finite records"
                         % CALIBRATION_ROW_COUNT)
    return {
        "source_files": [file_record(path) for path in (FIG1, FIG2, FIG3, claims_path)],
        "figshare_publisher_identity": verify_figshare_archive(),
        "pfos_calibration": calibration,
        "representative_transfer": extract_representative_transfer(),
        "equal_molar_selectivity": extract_selectivity(),
        "qcm_adsorption": extract_qcm(),
        "enhanced_sampling": claims["nature_water"]["enhanced_sampling_table_1"],
        "measurement_context": {
            "concentration_basis": "PFOS additionally spiked into blank tap water",
            "blank_background_note": "The paper reports about 2 ppt PFOS already present and equilibrated in blank tap water.",
            "delta_Vth_definition": "Differential threshold shift between spiked and blank tap-water samples.",
            "drain_voltage_V": MEASUREMENT_DRAIN_VOLTAGE_V,
            "gate_scan_V": list(MEASUREMENT_GATE_SCAN_V),
            "threshold_current_A": THRESHOLD_CURRENT_A,
            "reported_cycle": MEASUREMENT_REPORTED_CYCLE,
        },
        "claim_boundary": [
            "The XLSX values are used without image digitization.",
            "SEM is an experimental summary, not a 95 percent interval.",
            "The enhanced-sampling constants are paper results and are not recomputed because trajectories are not included in the authors' public repository.",
            "No local UMA, xTB, or PySCF energy enters this empirical record.",
        ],
    }


def main() -> int:
    record = envelope("pfos_bcd.empirical_data.v1", build_payload())
    write_json(ROOT / "outputs" / "EMPIRICAL_DATA.json", record)
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
