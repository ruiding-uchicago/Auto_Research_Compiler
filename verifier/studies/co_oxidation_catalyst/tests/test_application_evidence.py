from __future__ import annotations

import json
import math
import unittest

from candidate_lane_evidence import (
    APPLICATION_VALIDATION_ENGINES,
    BINDING_PATH,
    derive_application_requests,
    default_request,
)
from config import ROOT
from io_utils import canonical_sha256, sha256_file


class ApplicationEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not BINDING_PATH.is_file() or not (ROOT / "outputs/decision.json").is_file():
            raise unittest.SkipTest("run pipeline.py before application-evidence tests")
        cls.bindings = json.loads(BINDING_PATH.read_text(encoding="utf-8"))
        cls.decision = json.loads(
            (ROOT / "outputs/decision.json").read_text(encoding="utf-8")
        )

    @staticmethod
    def _record(engine: str) -> dict:
        return json.loads(
            (ROOT / f"outputs/candidate_lane_evidence/{engine}.json").read_text(
                encoding="utf-8"
            )
        )

    @staticmethod
    def _secondary(record: dict, name: str) -> float:
        matches = [
            item for item in record["secondary_observables"]
            if item["name"] == name
        ]
        if len(matches) != 1:
            raise AssertionError(f"expected one {name}, found {len(matches)}")
        return float(matches[0]["value"])

    def test_binding_document_is_current_and_selected_design_specific(self) -> None:
        payload = dict(self.bindings)
        claimed = payload.pop("canonical_result_sha256")
        self.assertEqual(canonical_sha256(payload), claimed)
        self.assertEqual(
            set(self.bindings["engines"]), set(APPLICATION_VALIDATION_ENGINES)
        )
        selected = self.bindings["selected_design_snapshot"]
        self.assertEqual(selected["catalyst"], "Pd")
        self.assertEqual(selected["surface"], "Pd(111)")
        self.assertEqual(selected["temperature_K"], 500.0)
        self.assertEqual(selected["particle_diameter_m"], 0.002)
        self.assertAlmostEqual(selected["superficial_velocity_m_per_s"], 0.5)
        self.assertAlmostEqual(selected["target_CO_conversion"], 0.9)
        for relative, metadata in self.bindings["upstream_records"].items():
            self.assertEqual(sha256_file(ROOT / relative), metadata["sha256"])

    def test_all_requests_are_non_default_and_rederived_from_retained_outputs(self) -> None:
        rederived = derive_application_requests()
        for engine in APPLICATION_VALIDATION_ENGINES:
            with self.subTest(engine=engine):
                spec = self.bindings["engines"][engine]
                params = spec["request_parameters"]
                record = self._record(engine)
                self.assertEqual(params, rederived["engines"][engine]["request_parameters"])
                self.assertEqual(spec["input_bindings"], rederived["engines"][engine]["input_bindings"])
                self.assertNotEqual(params, default_request(engine))
                self.assertTrue(spec["non_default_parameters"])
                self.assertTrue(spec["application_relevance"])
                self.assertNotIn("default", spec["application_relevance"].lower())
                self.assertEqual(record["engine"]["id"], engine)
                self.assertEqual(record["verdict"], "supported")
                self.assertEqual(record["request"]["supplied"], params)
                self.assertEqual(record["request_sha256"], spec["application_request_sha256"])
                self.assertEqual(
                    sha256_file(ROOT / spec["record_path"]), spec["record_file_hash"]
                )
                self.assertTrue(spec["application_validation"]["passed"])
                self.assertEqual(set(spec["input_bindings"]), set(params))
                retained_dependencies = 0
                for parameter, binding in spec["input_bindings"].items():
                    self.assertEqual(binding["result_value"], params[parameter])
                    self.assertTrue(binding["derivation"])
                    self.assertTrue(binding["dependencies"])
                    retained_dependencies += sum(
                        dependency["kind"] == "retained_output"
                        for dependency in binding["dependencies"]
                    )
                self.assertGreater(
                    retained_dependencies,
                    0,
                    f"{engine} has no retained selected-design input dependency",
                )

    def test_pmutt_replays_selected_CO_thermochemistry(self) -> None:
        record = self._record("pmutt_thermo")
        params = record["request"]["supplied"]
        thermo = json.loads(
            (ROOT / "outputs/cantera_thermo.json").read_text(encoding="utf-8")
        )
        self.assertEqual(params["temperature_K"], thermo["temperature_K"])
        self.assertEqual(
            params["molecular_mass_amu"],
            thermo["molecular_weight_kg_per_kmol"]["CO"],
        )
        entropy = self._secondary(record, "entropy_J_per_mol_K")
        self.assertLess(
            abs(entropy - thermo["standard_entropy_J_per_mol_K"]["CO"]), 1.0
        )

    def test_cantera_is_selected_CO_adsorption_replay_not_full_mechanism(self) -> None:
        record = self._record("cantera_kinetics")
        micro = json.loads(
            (ROOT / "outputs/microkinetic_records/Pd111.json").read_text(
                encoding="utf-8"
            )
        )
        params = record["request"]["supplied"]
        self.assertEqual(params["temperature_K"], micro["temperature_K"])
        self.assertEqual(
            params["pre_exponential_A"], micro["rate_constants"]["k1_forward_per_s"]
        )
        self.assertEqual(params["activation_energy_J_per_mol"], 0.0)
        kc = self._secondary(record, "equilibrium_constant_Kc")
        target = micro["rate_constants"]["K1_CO_adsorption"]
        self.assertLess(abs(kc - target) / target, 1.0e-9)
        boundary = self.bindings["engines"]["cantera_kinetics"]["scope_boundary"]
        self.assertIn("not the three-step surface mechanism", boundary)

    def test_openpnm_request_is_selected_particle_reaction_diffusion(self) -> None:
        record = self._record("openpnm_transport")
        params = record["request"]["supplied"]
        selected = json.loads(
            (ROOT / "outputs/reactor_design.json").read_text(encoding="utf-8")
        )["selected"]
        self.assertAlmostEqual(
            params["length_m"], 0.5 * selected["particle_diameter_m"]
        )
        self.assertAlmostEqual(
            params["area_m2"], math.pi * params["length_m"] ** 2
        )
        self.assertGreater(params["rate_constant_per_s"], 0.0)
        self.assertGreater(params["inlet_concentration_mol_per_m3"], params["outlet_concentration_mol_per_m3"])
        thiele = self._secondary(record, "thiele_modulus")
        self.assertGreater(thiele, 0.0)
        self.assertLess(thiele, 1.0)

    def test_pyscf_is_triplet_O2_feed_reference(self) -> None:
        record = self._record("pyscf_dft")
        params = record["request"]["supplied"]
        self.assertEqual(
            params,
            {
                "atom_a_atomic_number": 8,
                "atom_b_atomic_number": 8,
                "bond_length_angstrom": 1.2075,
                "functional_code": 1,
                "charge": 0,
                "unpaired_electrons": 2,
            },
        )
        relative_error = abs(float(record["observable"]["value"]) - 5.2132) / 5.2132
        self.assertLess(relative_error, 0.25)

    def test_skfem_heat_source_is_selected_productivity_times_reaction_enthalpy(self) -> None:
        record = self._record("skfem_poisson")
        params = record["request"]["supplied"]
        selected = json.loads(
            (ROOT / "outputs/reactor_design.json").read_text(encoding="utf-8")
        )["selected"]
        thermo = json.loads(
            (ROOT / "outputs/cantera_thermo.json").read_text(encoding="utf-8")
        )
        h = thermo["standard_enthalpy_J_per_mol"]
        delta_h = h["CO2"] - h["CO"] - 0.5 * h["O2"]
        expected_q = selected["converted_CO_productivity_mol_per_m3_bed_s"] * abs(delta_h)
        self.assertAlmostEqual(params["source_density"], expected_q)
        self.assertEqual(params["width_m"], selected["particle_diameter_m"])
        self.assertEqual(params["height_m"], selected["particle_diameter_m"])
        self.assertGreater(float(record["observable"]["value"]), 0.0)
        self.assertLess(float(record["observable"]["value"]), 0.1)

    def test_decision_exposes_relevance_request_and_binding_provenance(self) -> None:
        by_engine = {item["engine"]: item for item in self.decision["engine_evidence"]}
        for engine in APPLICATION_VALIDATION_ENGINES:
            with self.subTest(engine=engine):
                item = by_engine[engine]
                record = self._record(engine)
                self.assertEqual(item["role"], "independent_validation")
                self.assertTrue(item["application_relevance"])
                self.assertEqual(
                    item["application_request_parameters"], record["request"]["supplied"]
                )
                self.assertEqual(
                    item["application_request_sha256"], record["request_sha256"]
                )
                binding_path = ROOT / item["input_binding_record_path"]
                self.assertEqual(binding_path, BINDING_PATH)
                self.assertEqual(sha256_file(binding_path), item["input_binding_file_hash"])


if __name__ == "__main__":
    unittest.main()
