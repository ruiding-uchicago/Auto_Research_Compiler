from __future__ import annotations

import unittest
import hashlib
import json
from pathlib import Path

import numpy as np

from build_inputs import input_inventory
from fit_adapter import build_adapter, predict_models
from io_utils import envelope, verify_envelope
from molecular_model import geometry_diagnostics, geometry_gates
from run_device import BASELINE_GATES_V, _cross_operating_point
from source_data import build_payload as build_empirical_payload


class SourceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.empirical = build_empirical_payload()

    def test_machine_readable_records_and_exact_anchor(self):
        self.assertEqual(len(self.empirical["pfos_calibration"]), 13)
        self.assertEqual(len(self.empirical["equal_molar_selectivity"]), 11)
        point = next(
            row
            for row in self.empirical["pfos_calibration"]
            if row["added_PFOS_concentration_ppt"] == 0.5
        )
        self.assertAlmostEqual(point["delta_Vth_mV"], 56.7173831225654, places=12)
        self.assertAlmostEqual(
            self.empirical["representative_transfer"]["blank_tap_water_threshold_V"],
            0.75037670120281,
            places=12,
        )

    def test_figshare_and_publisher_files_are_byte_identical(self):
        checks = self.empirical["figshare_publisher_identity"]["member_checks"]
        self.assertEqual(len(checks), 3)
        self.assertTrue(all(item["byte_identical"] for item in checks))


class MolecularInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = input_inventory()

    def test_complete_unique_pose_matrix(self):
        candidates = self.inventory["candidates"]
        self.assertEqual(len(candidates), 9)
        self.assertEqual(len({item["geometry_sha256"] for item in candidates}), 9)
        self.assertEqual(
            {item["analyte"] for item in candidates}, {"PFOS", "SDS", "TCAA"}
        )

    def test_initial_geometries_pass_and_tcaa_is_anion(self):
        for candidate in self.inventory["candidates"]:
            diagnostics = geometry_diagnostics(
                candidate, np.asarray(candidate["positions_A"], dtype=float)
            )
            self.assertTrue(
                all(gate["status"] == "pass" for gate in geometry_gates(candidate, diagnostics)),
                candidate["candidate_id"],
            )
            self.assertEqual(candidate["total_charge"], -1)
        audit = self.inventory["source_structure_audit"]
        self.assertAlmostEqual(audit["guests"]["TCAA"]["source_topology_charge"], 0.0)
        self.assertEqual(audit["guests"]["TCAA"]["declared_charge"], -1)
        self.assertEqual(audit["negative_control"]["status"], "rejected_before_solver")


class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        empirical = envelope("pfos_bcd.empirical_data.v1", build_empirical_payload())
        cls.adapter = build_adapter(empirical)

    def test_holdout_is_not_in_training_and_failure_is_preserved(self):
        training = {
            row["added_PFOS_concentration_ppt"]
            for row in self.adapter["split"]["training_records"]
        }
        self.assertNotIn(10.0, training)
        self.assertEqual(self.adapter["selection_contract"]["role"], "decision_path")
        self.assertFalse(self.adapter["selection_contract"]["uses_held_out_records"])
        self.assertEqual(
            self.adapter["validation_contract"]["role"], "independent_validation"
        )
        self.assertFalse(self.adapter["validation_contract"]["influences_selection"])
        self.assertEqual(
            self.adapter["target"]["selection_delta_Vth_interval_mV"],
            self.adapter["target"]["raw_model_and_SEM_interval_mV"],
        )
        self.assertNotEqual(
            self.adapter["target"]["held_out_validation_diagnostic_interval_mV"],
            self.adapter["target"]["selection_delta_Vth_interval_mV"],
        )
        self.assertEqual(self.adapter["validation"]["log_linear"]["status"], "pass")
        self.assertEqual(self.adapter["validation"]["log_pchip"]["status"], "pass")
        self.assertEqual(self.adapter["validation"]["hill_3_parameter"]["status"], "fail")
        self.assertEqual(self.adapter["status"], "supported")
        self.assertEqual(self.adapter["selection_status"], "supported")
        self.assertEqual(self.adapter["validation_status"], "inconclusive")
        self.assertNotIn("held_out_validation_all_models", self.adapter["gates"])
        self.assertIn("held_out_validation_all_models", self.adapter["validation_gates"])

    def test_out_of_domain_is_fail_closed(self):
        x = np.asarray([0.25, 0.4, 0.5, 1.0, 50.0, 100.0])
        y = np.asarray([10.0, 20.0, 50.0, 75.0, 100.0, 120.0])
        sem = np.ones_like(x)
        with self.assertRaises(ValueError):
            predict_models(x, y, sem, 0.1)

    def test_adapter_envelope_is_content_addressed(self):
        record = envelope("test.v1", self.adapter)
        self.assertTrue(verify_envelope(record))


class DeviceSelectionTests(unittest.TestCase):
    def test_robust_selection_uses_worst_case(self):
        comparisons = {}
        for label, scale in (("low_response", 1.0), ("nominal", 2.0), ("high_response", 3.0)):
            points = []
            for index, gate in enumerate(BASELINE_GATES_V):
                points.append(
                    {
                        "gates_pass": True,
                        "relative_signal": scale * (index + 1) / 100.0,
                        "baseline_drain_current_A_per_cm": 1.0e-5,
                        "shifted_drain_current_A_per_cm": 1.1e-5,
                    }
                )
            comparisons[label] = {"points": points}
        selected = _cross_operating_point(comparisons)
        self.assertEqual(selected["status"], "recommended")
        self.assertEqual(selected["baseline_gate_voltage_V"], 0.8)
        self.assertAlmostEqual(selected["worst_case_absolute_relative_signal"], 0.09)


class PositiveDecisionContractTests(unittest.TestCase):
    def test_primary_decision_selects_an_in_silico_candidate(self):
        record = json.loads(
            (Path(__file__).resolve().parents[1] / "outputs" / "FINAL_DECISION.json").read_text()
        )
        payload = record["payload"]
        self.assertEqual(record["selection_objective"], payload["design_score"])
        self.assertEqual(record["risk_flags"], payload["risk_flags"])
        self.assertTrue(record["risk_flags"])
        self.assertEqual(record["engine_evidence"], payload["engine_evidence"])
        for container in (record, payload):
            self.assertEqual(container["decision_status"], "design_selected")
            self.assertEqual(
                container["validation_status"], "in_silico_candidate_for_wet_lab"
            )
        self.assertIsInstance(payload["selected_design"], dict)
        self.assertEqual(
            payload["selected_design"]["baseline_gate_voltage_V"], -0.2
        )
        self.assertGreater(payload["design_score"]["score"], 0.0)
        self.assertTrue(payload["engine_evidence"])
        self.assertTrue(
            {item["role"] for item in payload["engine_evidence"]}
            <= {"decision_path", "independent_validation", "negative_control"}
        )
        required_engines = {
            "uma_complex",
            "xtb_complex",
            "pyscf_complex",
            "binding_delta",
            "competitive_binding",
            "solution_chemistry",
            "chemfet_transduction",
            "devsim_fet",
        }
        self.assertTrue(
            required_engines.issubset(
                {item["engine"] for item in payload["engine_evidence"]}
            )
        )
        for item in payload["engine_evidence"]:
            self.assertTrue(item["record_path"])
            self.assertTrue(item["record_payload_sha256"])
            self.assertTrue(item["record_file_sha256"])
            record_path = Path(__file__).resolve().parents[1] / item["record_path"]
            self.assertEqual(
                item["record_file_sha256"],
                hashlib.sha256(record_path.read_bytes()).hexdigest(),
            )
            record = json.loads(
                record_path.read_text()
            )
            self.assertEqual(
                item["record_payload_sha256"],
                record.get("payload_sha256", record.get("result_sha256")),
            )
            for retained in item.get("retained_records", []):
                self.assertTrue(retained["record_path"])
                self.assertTrue(retained["record_payload_sha256"])
                retained_record = json.loads(
                    (Path(__file__).resolve().parents[1] / retained["record_path"]).read_text()
                )
                self.assertEqual(
                    retained["record_payload_sha256"],
                    retained_record.get(
                        "payload_sha256", retained_record.get("result_sha256")
                    ),
                )
        self.assertEqual(payload["design_score"]["selection_objective_engine_roles"], ["decision_path"])
        self.assertTrue(
            any("PySCF" in item for item in payload["design_score"]["selection_objective_excludes"])
        )
        self.assertTrue(payload["risk_flags"])
        self.assertIn("equal_molar_organic_interferent_panel", payload["failed_gates"])
        self.assertIn("PFOS_over_SDS_QCM_separation", payload["failed_gates"])
        self.assertNotIn("adapter_held_out_validation_all_models", payload["failed_gates"])
        self.assertIn(
            "adapter_held_out_validation_all_models", payload["failed_validation_gates"]
        )

    def test_selection_objective_uses_exactly_declared_role(self):
        root = Path(__file__).resolve().parents[1]
        final = json.loads((root / "outputs" / "FINAL_DECISION.json").read_text())
        score = final["payload"]["design_score"]
        declared = score["selection_objective_engine_evidence"]
        self.assertTrue(declared)
        self.assertTrue(all(item["role"] == "decision_path" for item in declared))
        engine_evidence = final["payload"]["engine_evidence"]
        for item in declared:
            self.assertTrue(
                any(
                    observed["engine"] == item["engine"]
                    and observed["role"] == item["role"]
                    for observed in engine_evidence
                ),
                item,
            )
        component = score["components"]["adapter_model_form_stability"]
        self.assertEqual(component["selection_role"], "decision_path")
        self.assertFalse(component["held_out_validation_influences_score"])
        self.assertNotIn(10.0, component["selection_inputs"])
        self.assertIn(10.0, component["excluded_validation_inputs"])

    def test_independent_candidate_evidence_preserves_exact_application_bindings(self):
        root = Path(__file__).resolve().parents[1]
        final = json.loads((root / "outputs" / "FINAL_DECISION.json").read_text())
        candidate_descriptors = []
        for item in final["payload"]["engine_evidence"]:
            if item.get("role") != "independent_validation":
                continue
            record_path = root / item["record_path"]
            candidate_record = json.loads(record_path.read_text())
            if candidate_record.get("contract") != "physroute.candidate_result.v2":
                continue
            candidate_descriptors.append(item)
            self.assertTrue(item.get("application_relevance"), item)
            self.assertIn("application_input_bindings", item)
            self.assertEqual(
                item["application_input_bindings"],
                candidate_record["request"]["supplied"],
            )

        self.assertTrue(candidate_descriptors)
        devsim = next(
            item for item in candidate_descriptors if item["engine"] == "devsim_fet"
        )
        self.assertEqual(devsim["record_path"], "outputs/engine_evidence/devsim_fet__pfos_panel.json")


if __name__ == "__main__":
    unittest.main()
