from __future__ import annotations

import json
import unittest

from config import CANDIDATES, ROOT
from hash_manifest import verify_manifest
from io_utils import sha256_file


class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        outputs = ROOT / "outputs"
        required = [
            "legacy_audit.json",
            "surface_screen.json",
            "calibration.json",
            "microkinetic_results.json",
            "reactor_results.json",
            "reactor_design.json",
            "uncertainty.json",
            "decision.json",
            "hash_manifest.json",
        ]
        missing = [name for name in required if not (outputs / name).is_file()]
        if missing:
            raise unittest.SkipTest(f"pipeline outputs absent: {missing}")
        cls.read = staticmethod(
            lambda name: json.loads((outputs / name).read_text(encoding="utf-8"))
        )

    def test_named_reaction_replaces_synthetic_worker(self) -> None:
        result = self.read("microkinetic_results.json")
        self.assertEqual(result["reaction"]["overall"], "CO(g) + 0.5 O2(g) -> CO2(g)")
        self.assertNotIn("A<=>B", json.dumps(result))
        self.assertEqual(len(result["nominal"]), len(CANDIDATES))

    def test_negative_controls(self) -> None:
        surface = self.read("surface_screen.json")
        reactor = self.read("reactor_results.json")
        self.assertTrue(surface["negative_control"]["control_passed"])
        self.assertTrue(reactor["zero_active_area_negative_control"]["control_passed"])
        stoichiometric = reactor["stoichiometric_infeasibility_negative_control"]
        self.assertTrue(stoichiometric["control_passed"])
        self.assertTrue(stoichiometric["fail_closed"])
        self.assertFalse(stoichiometric["passed"])
        self.assertTrue(reactor["primary_feed_preflight"]["passed"])

    def test_decision_selects_candidate_with_risk_score(self) -> None:
        decision = self.read("decision.json")
        self.assertEqual(decision["decision_status"], "design_selected")
        self.assertEqual(
            decision["validation_status"], "in_silico_candidate_for_wet_lab"
        )
        self.assertEqual(
            decision["decision"],
            "selected_conditional_catalyst_for_wet_lab_validation",
        )
        selected = decision["selected_design"]
        self.assertEqual(selected["catalyst"], "Pd")
        self.assertEqual(selected["surface"], "Pd(111)")
        point = selected["reactor_operating_point"]
        self.assertTrue(point["feasible"])
        self.assertLessEqual(point["target_pressure_drop_fraction"], 0.10)
        self.assertTrue(all(point["target_design_gates"].values()))
        self.assertGreater(selected["risk_score"], 0.0)
        self.assertEqual(len(decision["candidate_scores"]), len(CANDIDATES))
        self.assertTrue(
            all("score" in row and "normalized_components" in row
                for row in decision["candidate_scores"] if row["eligible"])
        )
        self.assertTrue(decision["uncertainty_does_not_block_selection"])
        self.assertFalse(decision["gates"]["local_DFT_is_matched_periodic_slab_calibration"])
        self.assertGreaterEqual(len(decision["validation_follow_up"]), 3)
        objective = decision["selection_objective"]
        self.assertIsInstance(objective, dict)
        self.assertTrue(objective)
        self.assertEqual(objective["score_name"], "weighted_integrated_co_design_score")
        self.assertEqual(objective["direction"], "maximize")
        self.assertEqual(
            objective["score_units"], "dimensionless_normalized_weighted_sum"
        )
        self.assertEqual(objective["score"], selected["risk_score"])
        self.assertEqual(objective["rule"], decision["selection_rule"])
        self.assertEqual(
            objective["score_components"], selected["risk_score_components"]
        )
        self.assertEqual(objective["score_weights"], selected["risk_score_weights"])
        self.assertEqual(
            objective["decision_path_inputs"], decision["selection_objective_inputs"]
        )
        self.assertEqual(
            objective["excluded_from_score"],
            decision["selection_objective_excludes"],
        )
        risk_flags = decision["risk_flags"]
        self.assertIsInstance(risk_flags, list)
        self.assertTrue(risk_flags)
        self.assertTrue(all(flag["selection_blocking"] is False for flag in risk_flags))
        self.assertEqual(
            {flag["code"] for flag in risk_flags},
            {
                "scenario_ranking_instability",
                "matched_periodic_slab_calibration_missing",
                "reactor_transport_model_scope",
                "no_experimental_rate_or_reactor_validation",
            },
        )

    def test_primary_decision_exposes_engine_evidence(self) -> None:
        decision = self.read("decision.json")
        self.assertTrue(decision["engine_evidence"])
        engines = {item["engine"] for item in decision["engine_evidence"]}
        self.assertEqual(
            engines,
            {
                "uma_surface",
                # The vibrational entropy and ZPE of the adsorbate. Without these the
                # microkinetic chain has to assume an adsorbed molecule has none, and that
                # assumption is worth 0.155-0.633 eV at 500 K and is metal-dependent --
                # 74.5 J/mol/K for CO/Pt(111) against 90.2 for CO/Pd(111), a difference
                # that acts in the direction which reverses this study's own Pd/Pt
                # ordering. It is decision-path evidence, not a decoration.
                "uma_vibrations",
                "study_cantera_thermo",
                "study_bep_calibration",
                "study_microkinetic_solver",
                "study_packed_bed_reactor",
                "study_reactor_design_sweep",
                "study_scenario_propagation",
                "pmutt_thermo",
                "cantera_kinetics",
                "openpnm_transport",
                "pyscf_dft",
                "skfem_poisson",
                "pyscf_cluster_bridge",
            },
        )
        wrapper_engines = {
            "uma_surface",
            "pmutt_thermo",
            "cantera_kinetics",
            "openpnm_transport",
            "pyscf_dft",
            "skfem_poisson",
        }
        for item in decision["engine_evidence"]:
            self.assertIn(item["role"],
                          {"decision_path", "independent_validation", "negative_control"})
            self.assertIn("record_path", item)
            self.assertIn("file_hash", item)
            self.assertNotIn("retained_record_path", item)
            self.assertNotIn("retained_record_sha256", item)
            path = (ROOT / item["record_path"]).resolve()
            self.assertTrue(ROOT.resolve() in path.parents, item["record_path"])
            self.assertTrue(path.is_file(), item["record_path"])
            self.assertEqual(sha256_file(path), item["file_hash"])
            if item["engine"] in wrapper_engines:
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(record["engine"]["id"], item["engine"])
                self.assertEqual(record["verdict"], "supported")
        self.assertEqual(
            {item["engine"] for item in decision["engine_evidence"]
             if item["role"] == "negative_control"},
            {"pyscf_cluster_bridge"},
        )
        self.assertTrue(decision["gates"]["registry_wrapper_candidate_evidence_supported"])
        self.assertEqual(
            set(decision["selection_objective_excludes"]),
            {
                "outputs/cluster_dft_selection.json",
                "outputs/candidate_lane_evidence/pmutt_thermo.json",
                "outputs/candidate_lane_evidence/cantera_kinetics.json",
                "outputs/candidate_lane_evidence/openpnm_transport.json",
                "outputs/candidate_lane_evidence/pyscf_dft.json",
                "outputs/candidate_lane_evidence/skfem_poisson.json",
            },
        )

    def test_cluster_bridge_is_rejected(self) -> None:
        selection = self.read("cluster_dft_selection.json")
        self.assertEqual(sorted(selection["attempted"]), sorted(selection["selected_metals"]))
        self.assertEqual(len(selection["attempted"]), 2)
        self.assertEqual(sorted(selection["failed"]), sorted(selection["selected_metals"]))
        self.assertEqual(selection["completed"], [])
        for result in selection["results"].values():
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["scope"], "M4")
            self.assertEqual(result["adsorption"], {})
            self.assertEqual(result["error"]["failed_label"], "clean_cluster")
            self.assertTrue(result["error"]["attempts"])
            self.assertTrue(
                all(not attempt["converged"] for attempt in result["error"]["attempts"])
            )
            self.assertEqual(
                result["bridge_decision"],
                "reject_cluster_as_quantitative_periodic_slab_calibration",
            )
            self.assertFalse(result["gates"]["periodic_surface_equivalence"])

    def test_reactor_design_uses_target_length_pressure_drop(self) -> None:
        design = self.read("reactor_design.json")
        self.assertEqual(design["grid_point_count"], 96)
        selected = design["selected"]
        self.assertIsNotNone(selected)
        self.assertTrue(all(selected["target_design_gates"].values()))
        self.assertIsNotNone(selected["target_length_m"])
        self.assertLessEqual(selected["target_pressure_drop_fraction"], 0.10)
        self.assertTrue(design["selected_robustness_corners"])
        self.assertTrue(
            all(corner["feasible"] for corner in design["selected_robustness_corners"])
        )

    def test_legacy_audit_is_self_contained(self) -> None:
        audit = self.read("legacy_audit.json")
        self.assertEqual(
            audit["legacy_directory"], "provenance/legacy_prototype"
        )
        self.assertTrue((ROOT / audit["legacy_directory"]).is_dir())

    def test_manifest_hashes(self) -> None:
        manifest = self.read("hash_manifest.json")
        self.assertEqual(verify_manifest(manifest), [])


if __name__ == "__main__":
    unittest.main()
