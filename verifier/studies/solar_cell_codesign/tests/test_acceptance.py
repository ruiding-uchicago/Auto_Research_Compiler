#!/usr/bin/env python3
import importlib.util
import json
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("solar_verify", HERE / "verify.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class SolarAcceptance(unittest.TestCase):
    def test_positive_primary_decision_contract(self):
        decision = json.loads((HERE / "outputs" / "decision.json").read_text(encoding="utf-8"))
        self.assertEqual(decision["decision_status"], "design_selected")
        objective = decision["selection_objective"]
        self.assertTrue(objective)
        self.assertEqual(objective["used_candidates"], ["optical_06", "circuit_01"])
        self.assertEqual(
            [stage["metric"] for stage in objective["stages"]],
            ["spectral_Jsc_A_per_m2", "maximum_power_density"],
        )
        self.assertTrue(all(stage["direction"] == "maximize" for stage in objective["stages"]))
        self.assertTrue(decision["risk_flags"])
        risk_text = " ".join(decision["risk_flags"]).lower()
        self.assertIn("wavelength-independent", risk_text)
        self.assertIn("flat photon flux", risk_text)
        self.assertIn("two-diode", risk_text)

    def test_flat_engine_evidence_contract(self):
        decision = json.loads((HERE / "outputs" / "decision.json").read_text(encoding="utf-8"))
        evidence = decision["engine_evidence"]
        self.assertEqual({item["engine"] for item in evidence}, {"solcore_optics", "ngspice_circuit"})
        self.assertEqual(len(evidence), 2)
        for item in evidence:
            self.assertEqual(item["role"], "decision_path")
            self.assertTrue(item["selected"])
            self.assertTrue(item["record_path"])
            self.assertTrue(item["record_file_sha256"])
        self.assertEqual(
            {key: len(value) for key, value in decision["candidate_record_inventory"].items()},
            {"solcore_optics": 12, "ngspice_circuit": 3},
        )

    def test_owned_verification(self):
        self.assertEqual(MODULE.main(), 0)


if __name__ == "__main__":
    unittest.main()
