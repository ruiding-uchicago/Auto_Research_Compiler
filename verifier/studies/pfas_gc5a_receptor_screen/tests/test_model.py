from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from io_utils import content_hash, verify_envelope  # noqa: E402
from pfas_model import ANALYTES, POSES, build_gc5a_graph, build_inventory  # noqa: E402


class GC5AConstructionTests(unittest.TestCase):
    def test_named_receptor_graph(self) -> None:
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors

        molecule, indices = build_gc5a_graph()
        molecule = Chem.AddHs(molecule)
        self.assertEqual(Chem.GetFormalCharge(molecule), 5)
        self.assertEqual(rdMolDescriptors.CalcMolFormula(molecule), "C70H110N15O5+5")
        self.assertEqual(len(indices.aromatic_core), 30)
        self.assertEqual(len(indices.bridge_carbons), 5)
        self.assertEqual(len(indices.lower_oxygens), 5)
        self.assertEqual(len(indices.upper_aromatic_carbons), 5)
        self.assertEqual(len(indices.guanidinium_carbons), 5)

    def test_inventory_is_complete_and_deterministic(self) -> None:
        first_inventory, first_cases = build_inventory()
        second_inventory, second_cases = build_inventory()
        self.assertEqual(len(first_cases), len(ANALYTES) * len(POSES))
        self.assertEqual(content_hash(first_inventory), content_hash(second_inventory))
        self.assertEqual(content_hash(first_cases), content_hash(second_cases))
        cone = first_inventory["receptor_metadata"]["selected_cone_metrics_after_orientation"]
        self.assertEqual(cone["cone_oriented_ring_count"], 5)
        self.assertGreater(cone["upper_aromatic_min_height_A"], 0.0)
        self.assertLess(cone["lower_oxygen_max_height_A"], 0.0)
        for geometry in first_cases.values():
            self.assertEqual(geometry["total_charge"], 4)
            self.assertEqual(len(geometry["fragments"]), 2)
            self.assertGreaterEqual(
                geometry["construction"]["pose_model"][
                    "initial_minimum_interfragment_heavy_distance_A"
                ],
                0.95,
            )

    def test_written_records_verify_when_present(self) -> None:
        inventory_path = ROOT / "outputs" / "INPUT_INVENTORY.json"
        if not inventory_path.exists():
            self.skipTest("input inventory has not been generated")
        inventory = json.loads(inventory_path.read_text())
        self.assertTrue(verify_envelope(inventory))
        for item in inventory["payload"]["geometry_records"]:
            record = json.loads((ROOT / item["path"]).read_text())
            self.assertTrue(verify_envelope(record))
            self.assertEqual(content_hash(record["payload"]["geometry"]), item["geometry_sha256"])


if __name__ == "__main__":
    unittest.main()
