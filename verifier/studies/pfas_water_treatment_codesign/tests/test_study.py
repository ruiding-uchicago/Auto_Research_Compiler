#!/usr/bin/env python3
"""Owned tests for the positive PFAS water-treatment study."""

from __future__ import annotations

import json
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(LANE / "src"))

from contract import verify as verify_record  # noqa: E402
from verify import check  # noqa: E402


class PositiveStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decision = json.loads(
            (ROOT / "outputs" / "FINAL_DECISION.json").read_text(encoding="utf-8")
        )

    def test_owned_verifier_passes(self):
        self.assertEqual(check(), [])

    def test_required_primary_decision_contract(self):
        self.assertEqual(self.decision["decision_status"], "design_selected")
        self.assertEqual(
            self.decision["validation_status"],
            "in_silico_candidate_for_wet_lab",
        )
        self.assertTrue(self.decision["selected_design"])
        self.assertTrue(self.decision["engine_evidence"])
        self.assertEqual(
            self.decision["selection_objective"]["scored_roles"],
            ["decision_path"],
        )

    def test_required_engines_have_retained_records(self):
        required = {
            "uma_complex",
            "xtb_complex",
            "pyscf_complex",
            "binding_delta",
            "solution_chemistry",
            "pygaps_isotherm",
            "cadet_column",
            "uma_interaction",
            "xtb_molecular",
            "openpnm_transport",
        }
        evidence = {row["engine"]: row for row in self.decision["engine_evidence"]}
        self.assertTrue(required.issubset(evidence))
        for engine in required:
            self.assertTrue(evidence[engine]["record_path"])
            self.assertIn(
                evidence[engine]["role"],
                {"decision_path", "independent_validation", "negative_control"},
            )

    def test_selection_uses_only_decision_path_engines(self):
        evidence = {row["engine"]: row for row in self.decision["engine_evidence"]}
        used = {
            "uma_complex",
            "xtb_complex",
            "pyscf_complex",
            "binding_delta",
            "solution_chemistry",
            "pygaps_isotherm",
            "cadet_column",
        }
        self.assertTrue(all(evidence[engine]["role"] == "decision_path" for engine in used))
        self.assertTrue(all(
            evidence[engine]["role"] == "independent_validation"
            for engine in {"uma_interaction", "xtb_molecular", "openpnm_transport"}
        ))

    def test_evidence_file_hashes_and_objective_refs(self):
        evidence = {row["record_path"]: row for row in self.decision["engine_evidence"]}
        for path, row in evidence.items():
            actual = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            self.assertEqual(row["record_file_sha256"], actual)

        objective = self.decision["selection_objective"]
        self.assertEqual(objective["scored_roles"], ["decision_path"])
        self.assertFalse(objective["validation_evidence_used_for_selection"])
        refs = objective["scored_engine_evidence"]
        self.assertEqual(objective["scored_record_count"], len(refs))
        self.assertTrue(refs)
        for ref in refs:
            source = evidence[ref["record_path"]]
            self.assertEqual(source["role"], "decision_path")
            self.assertEqual(source["verdict"], "supported")
            self.assertEqual(ref["result_sha256"], source["result_sha256"])
            self.assertEqual(ref["record_file_sha256"], source["record_file_sha256"])

    def test_all_screen_candidates_are_real_supported_records(self):
        rows = self.decision["molecular_screen"]["rows"]
        self.assertEqual(len(rows), 27)
        for row in rows:
            self.assertEqual(row["uma"]["verdict"], "supported")
            self.assertEqual(row["xtb"]["verdict"], "supported")
            for item in (row["uma"], row["xtb"]):
                record = json.loads((ROOT / item["path"]).read_text(encoding="utf-8"))
                self.assertTrue(verify_record(record))

    def test_positive_equilibrium_and_column(self):
        equilibrium = self.decision["adsorption_equilibrium"]
        self.assertGreater(equilibrium["iast_selectivity_PFOA_over_PFBA"], 1.0)
        column = self.decision["column_design_sweep"]["selected"]
        self.assertEqual(column["verdict"], "supported")
        self.assertGreaterEqual(
            column["mean_residence_time_s"],
            self.decision["column_design_sweep"]["minimum_mean_residence_time_s"],
        )

    def test_mapping_does_not_relabel_energy_as_free_energy(self):
        text = json.dumps(self.decision["surface_affinity_mapping"], sort_keys=True)
        self.assertIn("not a computed standard free energy", text)
        self.assertIn("explicit assumed", text)

    def test_pfas_headgroup_proxy_replaces_water_dimer_controls(self):
        validation = {
            row["engine"]: row for row in self.decision["independent_validation"]
        }
        for engine in ("uma_interaction", "xtb_molecular"):
            row = validation[engine]
            self.assertEqual(row["request_parameters"]["system_code"], 3)
            self.assertEqual(row["observable"]["name"], "interaction_energy_kcal_per_mol")
            self.assertLess(row["observable"]["value"], 0.0)
            self.assertIn("carboxylate", row["application_relevance"])
            self.assertTrue(row["proxy_disclosure"]["limitations"])
            record = json.loads((ROOT / row["record_path"]).read_text(encoding="utf-8"))
            self.assertTrue(verify_record(record))
            self.assertEqual(record["diagnostics"]["system_class"], "application_proxy")
            self.assertEqual(record["diagnostics"]["fragment_charges"], {
                "monomer_a": 1,
                "monomer_b": -1,
                "complex": 0,
            })
        self.assertEqual(validation["xtb_molecular"]["request_parameters"]["solvent_code"], 1)
        summary = self.decision["headgroup_recognition_validation"]
        self.assertEqual(
            summary["directional_concordance"],
            "both_models_predict_attractive_contact",
        )
        self.assertEqual(summary["selection_effect"], "none_independent_validation_only")
        self.assertFalse(summary["magnitude_comparison_is_valid"])
        self.assertFalse(any(
            (ROOT / "outputs" / "records" / "validation" / name).exists()
            for name in (
                "uma_interaction__water_dimer_benchmark.json",
                "xtb_molecular__water_dimer_benchmark.json",
            )
        ))

    def test_one_rung_pyscf_basis_uncertainty_is_conservative_not_zero(self):
        policy = self.decision["surface_affinity_mapping"]["pyscf_basis_uncertainty"]
        self.assertEqual(policy["status"], "declared_conservative_single_rung_allowance")
        self.assertEqual(policy["engine_reported_basis_refinement_half_width_eV"], 0.0)
        self.assertGreater(policy["declared_single_rung_half_width_eV"], 0.0)
        self.assertGreater(policy["effective_basis_half_width_eV"], 0.0)
        self.assertGreater(
            policy["binding_delta_declared_model_discrepancy_eV"],
            policy["base_model_form_half_width_eV"],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
