from __future__ import annotations

import hashlib
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bep import fit_relations, literature_adsorption_energies
from cluster_dft import adsorbate_geometry, cluster_geometry
from config import CATMAP_RATIO_NEGATIVE_CONTROL_FEED, OPERATING_CONDITIONS, ROOT
from io_utils import canonical_sha256, require_inside_root
import hash_manifest
from microkinetic import Energetics, build_rate_constants, evaluate, fcc111_site_density
from reactor import reactor_preflight, run_packed_bed, wakao_funazkri_coefficients
from thermo import run_cantera_thermo


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.thermo = run_cantera_thermo()
        cls.fits = fit_relations()

    def test_paths_cannot_escape_root(self) -> None:
        self.assertEqual(require_inside_root(ROOT / "outputs"), ROOT / "outputs")
        with self.assertRaises(ValueError):
            require_inside_root(ROOT.parent / "catalysis" / "README.md")

    def test_stable_hash_ignores_key_order(self) -> None:
        self.assertEqual(canonical_sha256({"b": 2, "a": 1}), canonical_sha256({"a": 1, "b": 2}))

    def test_manifest_rejects_unexpected_files(self) -> None:
        original_root = hash_manifest.ROOT
        try:
            with tempfile.TemporaryDirectory() as directory:
                hash_manifest.ROOT = Path(directory)
                local_sha256 = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
                with mock.patch.object(hash_manifest, "sha256_file", local_sha256):
                    (hash_manifest.ROOT / "registered.txt").write_text("pinned\n")
                    manifest = hash_manifest.build_manifest()
                    (hash_manifest.ROOT / "unregistered.txt").write_text("extra\n")
                    self.assertEqual(
                        hash_manifest.verify_manifest(manifest),
                        ["unexpected:unregistered.txt"],
                    )
        finally:
            hash_manifest.ROOT = original_root

    def test_periodic_dft_reference_conversion(self) -> None:
        values = literature_adsorption_energies("Pt")
        self.assertAlmostEqual(values["CO"], -1.04, places=12)
        self.assertAlmostEqual(values["O"], -1.09, places=12)

    def test_bep_regressions_are_reconstructed(self) -> None:
        self.assertAlmostEqual(self.fits["O_CO"].slope, 0.67384428, places=7)
        self.assertAlmostEqual(self.fits["O_O"].slope, 0.71592617, places=7)
        self.assertLess(self.fits["O_CO"].loo_rmse_eV, 0.35)
        self.assertLess(self.fits["O_O"].loo_rmse_eV, 0.35)

    def _pt_energetics(self) -> Energetics:
        values = literature_adsorption_energies("Pt")
        return Energetics(
            metal="Pt",
            adsorption_CO_eV=values["CO"],
            adsorption_O_eV=values["O"],
            lattice_constant_angstrom=3.92,
            bep_O_CO_slope=self.fits["O_CO"].slope,
            bep_O_CO_intercept_eV=self.fits["O_CO"].intercept_eV,
            bep_O_O_slope=self.fits["O_O"].slope,
            bep_O_O_intercept_eV=self.fits["O_O"].intercept_eV,
        )

    def _pd_energetics(self) -> Energetics:
        values = literature_adsorption_energies("Pd")
        return Energetics(
            metal="Pd",
            adsorption_CO_eV=values["CO"],
            adsorption_O_eV=values["O"],
            lattice_constant_angstrom=3.89,
            bep_O_CO_slope=self.fits["O_CO"].slope,
            bep_O_CO_intercept_eV=self.fits["O_CO"].intercept_eV,
            bep_O_O_slope=self.fits["O_O"].slope,
            bep_O_O_intercept_eV=self.fits["O_O"].intercept_eV,
        )

    def test_site_density_is_physical(self) -> None:
        sites, molar = fcc111_site_density(3.92)
        self.assertGreater(sites, 1.0e19)
        self.assertLess(sites, 2.0e19)
        self.assertAlmostEqual(molar, sites / 6.02214076e23)

    def test_microkinetic_detailed_balance_and_site_balance(self) -> None:
        activities = {"CO": 0.01, "O2": 0.003333, "CO2": 1.0e-12, "N2": 0.986667}
        result = evaluate(self._pt_energetics(), activities, 500.0, self.thermo)
        self.assertTrue(result["gates"]["atom_balance"])
        self.assertTrue(result["gates"]["site_balance"])
        self.assertTrue(result["gates"]["detailed_balance"])
        self.assertGreaterEqual(result["net_CO2_TOF_per_site_per_s"], 0.0)

    def test_equilibrium_constant_cycle_closes(self) -> None:
        constants = build_rate_constants(self._pt_energetics(), 500.0, self.thermo)
        product = (
            constants["K1_CO_adsorption"]
            * math.sqrt(constants["K2_O2_dissociative_adsorption"])
            * constants["K3_surface_reaction"]
        )
        self.assertAlmostEqual(product / constants["K_overall_gas_reaction"], 1.0, places=12)

    def test_wakao_domain_and_zero_area_control(self) -> None:
        composition = {"CO": 0.01, "O2": 0.003333333333, "CO2": 1.0e-12, "N2": 0.986666666666}
        transfer = wakao_funazkri_coefficients(0.8, 101325.0, composition, self.thermo)
        self.assertTrue(transfer["correlation_in_reported_Re_domain"])
        reactor = run_packed_bed(
            self._pt_energetics(), self.thermo, composition, active_area_multiplier=0.0
        )
        self.assertAlmostEqual(reactor["nominal_CO_conversion"], 0.0, places=12)
        self.assertAlmostEqual(reactor["stoichiometric_CO_conversion_limit"], 2.0 / 3.0)
        self.assertFalse(reactor["target_stoichiometrically_feasible"])
        self.assertIn("stoichiometry", reactor["target_nonachievement_reason"])

    def test_reactor_preflight_fails_closed_on_impossible_target(self) -> None:
        failed = reactor_preflight(CATMAP_RATIO_NEGATIVE_CONTROL_FEED)
        self.assertFalse(failed["passed"])
        self.assertTrue(failed["fail_closed"])
        self.assertAlmostEqual(failed["stoichiometric_CO_conversion_limit"], 2.0 / 3.0)
        self.assertFalse(failed["checks"]["target_stoichiometrically_feasible"])

        production = reactor_preflight(OPERATING_CONDITIONS["mole_fractions"])
        self.assertTrue(production["passed"])
        self.assertEqual(production["stoichiometric_CO_conversion_limit"], 1.0)
        self.assertTrue(production["checks"]["dilute_reactant_film_closure"])

    def test_target_design_does_not_use_nominal_length_pressure_drop(self) -> None:
        record = run_packed_bed(
            self._pd_energetics(),
            self.thermo,
            OPERATING_CONDITIONS["mole_fractions"],
            particle_diameter_m=0.001,
            superficial_velocity_m_per_s=0.8,
        )
        self.assertLess(record["nominal_pressure_drop_fraction"], 0.10)
        self.assertEqual(record["integration_stop_reason"], "pressure_drop_limit_reached")
        self.assertIsNone(record["length_for_target_conversion_m"])
        self.assertIsNone(record["target_pressure_drop_fraction"])
        self.assertFalse(record["target_design_gates"]["target_conversion_reached"])
        self.assertFalse(
            record["target_design_gates"][
                "pressure_drop_at_target_below_declared_limit"
            ]
        )

    def test_cluster_geometry_and_far_separation(self) -> None:
        cluster = cluster_geometry("Pt", 3.92)
        self.assertEqual(len(cluster), 4)
        near = adsorbate_geometry(cluster, "CO", 1.8)
        far = adsorbate_geometry(cluster, "CO", 8.0)
        self.assertEqual(len(near), 6)
        self.assertGreater(far[-2][1][2] - near[-2][1][2], 6.0)


if __name__ == "__main__":
    unittest.main()
