#!/usr/bin/env python3
import importlib.util
import json
import math
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("photonic_verify", HERE / "verify.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class PhotonicAcceptance(unittest.TestCase):
    def test_positive_primary_decision_contract(self):
        decision = json.loads((HERE / "outputs" / "decision.json").read_text(encoding="utf-8"))
        self.assertEqual(decision["decision_status"], "design_selected")
        objective = decision["selection_objective"]
        self.assertTrue(objective)
        self.assertEqual(objective["used_candidates"], ["grating_04"])
        self.assertEqual(objective["validation_only_candidates"], ["mapped_01_grating_04"])
        self.assertEqual(objective["stages"][0]["metric"], "zeroth_order_transmittance")
        self.assertEqual(objective["excluded_evidence_roles"], ["independent_validation"])
        self.assertTrue(decision["risk_flags"])
        risk_text = " ".join(decision["risk_flags"]).lower()
        self.assertIn("26.2%", risk_text)
        self.assertIn("validation-only", risk_text)
        self.assertIn("not geometry-identical", risk_text)

    def test_flat_engine_evidence_contract(self):
        decision = json.loads((HERE / "outputs" / "decision.json").read_text(encoding="utf-8"))
        evidence = decision["engine_evidence"]
        self.assertEqual({item["engine"] for item in evidence}, {"grcwa_grating", "meep_fdtd"})
        self.assertEqual(len(evidence), 2)
        expected_roles = {
            "grcwa_grating": "decision_path",
            "meep_fdtd": "independent_validation",
        }
        for item in evidence:
            self.assertEqual(item["role"], expected_roles[item["engine"]])
            self.assertTrue(item["selected"])
            self.assertTrue(item["record_path"])
            self.assertTrue(item["record_file_sha256"])
        self.assertEqual(
            {key: len(value) for key, value in decision["candidate_record_inventory"].items()},
            {"grcwa_grating": 12, "meep_fdtd": 3},
        )

    def test_selected_meep_request_is_rederived_from_selected_grcwa(self):
        decision = json.loads((HERE / "outputs" / "decision.json").read_text(encoding="utf-8"))
        by_engine = {item["engine"]: item for item in decision["engine_evidence"]}
        grcwa_item = by_engine["grcwa_grating"]
        meep_item = by_engine["meep_fdtd"]
        grcwa_envelope = json.loads((HERE / grcwa_item["record_path"]).read_text(encoding="utf-8"))
        meep_envelope = json.loads((HERE / meep_item["record_path"]).read_text(encoding="utf-8"))
        source = grcwa_envelope["record"]["request"]["supplied"]
        expected = {
            "slab_refractive_index": math.sqrt(
                source["fill_factor"]
                * (complex(
                    source["ridge_refractive_index"],
                    source["ridge_extinction_coefficient"],
                ) ** 2).real
                + (1.0 - source["fill_factor"])
            ),
            "slab_extinction_coefficient": source["ridge_extinction_coefficient"],
            "slab_thickness_um": source["grating_thickness_um"],
            "wavelength_um": source["wavelength_um"],
            "resolution_pixels_per_um": 240,
        }
        supplied = meep_envelope["record"]["request"]["supplied"]
        self.assertEqual(set(supplied), set(expected))
        for name, value in expected.items():
            self.assertAlmostEqual(supplied[name], value, places=12)
        self.assertEqual(meep_item["application_input_bindings"], supplied)
        self.assertEqual(meep_item["application_request_parameters"], supplied)
        self.assertEqual(meep_item["application_request_sha256"], meep_envelope["record"]["request_sha256"])
        self.assertTrue(meep_item["application_relevance"].strip())

        binding_path = HERE / meep_item["input_binding_record_path"]
        binding_document = json.loads(binding_path.read_text(encoding="utf-8"))
        binding = next(
            row for row in binding_document["candidates"]
            if row["mapped_candidate_id"] == meep_item["candidate_id"]
        )
        self.assertEqual(binding["source_candidate_id"], grcwa_item["candidate_id"])
        self.assertEqual(binding["source_record_sha256"], grcwa_envelope["record"]["result_sha256"])
        self.assertEqual(binding["application_input_bindings"], expected)
        self.assertEqual(binding["application_request_parameters"], supplied)
        self.assertEqual(
            meep_item["application_binding_provenance"]["source_record_sha256"],
            binding["source_record_sha256"],
        )

        drifted = dict(expected)
        drifted["slab_thickness_um"] += 0.001
        self.assertNotEqual(drifted, meep_item["application_input_bindings"])

    def test_owned_verification(self):
        self.assertEqual(MODULE.main(), 0)


if __name__ == "__main__":
    unittest.main()
