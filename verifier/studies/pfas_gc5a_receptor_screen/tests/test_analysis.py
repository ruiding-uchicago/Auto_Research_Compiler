from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from finalize_screen import corrected_decision  # noqa: E402
from io_utils import content_hash, verify_envelope  # noqa: E402
from pfas_model import ANALYTES, POSES  # noqa: E402
from prepare_dft import _extract_local_motif, summarize_rows  # noqa: E402


def matrix_rows(values):
    rows = []
    for analyte in ANALYTES:
        for pose, value in zip(POSES, values[analyte]):
            rows.append(
                {
                    "case_id": f"gc5a6c__{analyte}__{pose}",
                    "status": "supported",
                    "analyte_key": analyte,
                    "pose_key": pose,
                    "energy_eV": value,
                    "record_sha256": "test",
                }
            )
    return rows


class ScreenAnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.values = {
            "pfoa": [-1.2, -1.1, -1.0],
            "pfba": [-0.8, -0.7, -0.6],
            "acetate": [-0.6, -0.5, -0.4],
        }

    def test_raw_margin_sign_and_conservative_decision(self) -> None:
        result = summarize_rows(matrix_rows(self.values))
        self.assertTrue(result["complete"])
        self.assertEqual(result["raw_xtb_decision"]["status"], "screening_supported")
        self.assertEqual(result["raw_xtb_decision"]["strongest_interferent"], "pfba")
        self.assertAlmostEqual(result["raw_xtb_decision"]["nominal_margin_eV"], 0.4)
        self.assertAlmostEqual(result["raw_xtb_decision"]["conservative_margin_eV"], 0.2)

    def test_raw_failure_and_incomplete_abstention(self) -> None:
        failed_values = dict(self.values)
        failed_values["acetate"] = [-1.4, -1.3, -1.2]
        failed = summarize_rows(matrix_rows(failed_values))
        self.assertEqual(failed["raw_xtb_decision"]["status"], "failed")
        incomplete = summarize_rows(matrix_rows(self.values)[:-1])
        self.assertFalse(incomplete["complete"])
        self.assertEqual(incomplete["raw_xtb_decision"]["status"], "abstain")

    def test_delta_and_basis_interval_propagation(self) -> None:
        screen = summarize_rows(matrix_rows(self.values))
        neutral = {
            analyte: {"delta_eV": 0.0, "basis_half_width_eV": 0.01}
            for analyte in ANALYTES
        }
        supported = corrected_decision(screen, neutral)
        self.assertEqual(supported["status"], "screening_supported")
        shifted = {key: dict(value) for key, value in neutral.items()}
        shifted["pfba"]["delta_eV"] = -1.0
        failed = corrected_decision(screen, shifted)
        self.assertEqual(failed["status"], "failed")

    def test_local_motif_is_capped_and_content_addressed(self) -> None:
        path = ROOT / "outputs" / "inputs" / "gc5a6c__pfoa__thread_center.json"
        if not path.exists():
            self.skipTest("frozen input geometry has not been generated")
        record = json.loads(path.read_text())
        self.assertTrue(verify_envelope(record))
        motif = _extract_local_motif(record["payload"]["geometry"], "pfoa")
        receptor = motif["fragments"][0]
        receptor_symbols = [motif["symbols"][index] for index in receptor["atom_indices"]]
        self.assertEqual(len(receptor_symbols), 10)
        self.assertEqual(receptor_symbols.count("C"), 1)
        self.assertEqual(receptor_symbols.count("N"), 3)
        self.assertEqual(receptor_symbols.count("H"), 6)
        self.assertEqual(motif["total_charge"], 0)
        self.assertEqual([fragment["charge"] for fragment in motif["fragments"]], [1, -1])
        unhashed = {key: value for key, value in motif.items() if key != "geometry_sha256"}
        self.assertEqual(motif["geometry_sha256"], content_hash(unhashed))

    def test_all_durable_json_envelopes_verify(self) -> None:
        paths = sorted((ROOT / "outputs").rglob("*.json"))
        paths.extend(sorted((ROOT / "rejected_geometry_attempt_1").rglob("*.json")))
        paths.extend(sorted((ROOT / "rejected_engine_smoke").rglob("*.json")))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertTrue(verify_envelope(json.loads(path.read_text())))


if __name__ == "__main__":
    unittest.main()
