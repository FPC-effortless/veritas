import importlib.util
import unittest

from trainlab.neural_alignment import compare_representations
from trainlab.neural_retention import memory_trajectory


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class AlignmentTests(unittest.TestCase):
    def test_geometry_survives_rotation_and_translation(self):
        reference = [[1, 0], [0, 1], [-1, 0], [0, -1]]
        rows = [
            {"id": str(i), "group": str(i), "reference": [x, y],
             "candidate": [10 - 2*y, 5 + 2*x, 0]}
            for i, (x, y) in enumerate(reference)
        ]
        result = compare_representations(rows, required_ids=[str(i) for i in range(4)])
        self.assertAlmostEqual(result["linear_cka"], 1.0)
        self.assertEqual(result["widths"], {"reference": 2, "candidate": 3})
        self.assertEqual(result["scientific_qualification"], "NOT_QUALIFIED")

    def test_geometry_detects_collapse(self):
        rows = [
            {"id": str(i), "group": str(i), "reference": [i], "candidate": [1]}
            for i in range(4)
        ]
        result = compare_representations(rows, required_ids=[str(i) for i in range(4)])
        self.assertIsNone(result["linear_cka"])
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertTrue(result["zero_centered_candidate"])

    def test_constant_decimal_features_are_inconclusive(self):
        ids = [str(i) for i in range(5)]
        for constant_reference in (False, True):
            with self.subTest(constant_reference=constant_reference):
                rows = [
                    {"id": i, "group": i,
                     "reference": [0.1, 0.3, 0.7] if constant_reference else [int(i)],
                     "candidate": [0.1, 0.3, 0.7]}
                    for i in ids
                ]
                result = compare_representations(rows, required_ids=ids)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertIsNone(result["linear_cka"])
                self.assertTrue(result["zero_centered_candidate"])
                self.assertEqual(result["zero_centered_reference"], constant_reference)

    def test_tiny_variation_with_large_constant_offset(self):
        ids = [str(i) for i in range(5)]
        rows = [
            {"id": i, "group": i, "reference": [1e100, int(i) * 1e-300],
             "candidate": [int(i)]}
            for i in ids
        ]
        result = compare_representations(rows, required_ids=ids)
        self.assertEqual(result["status"], "TESTED")
        self.assertAlmostEqual(result["linear_cka"], 1.0)

    def test_budget_and_panel_mismatch(self):
        rows = [
            {"id": str(i), "group": str(i), "reference": [i], "candidate": [i]}
            for i in range(4)
        ]
        with self.assertRaises(ValueError):
            compare_representations(rows, required_ids=["0", "1", "2", "4"])
        with self.assertRaises(ValueError):
            compare_representations(rows, required_ids=list("0123"), max_gram_work=1)


def panel(age, sign):
    def rows(prefix):
        return [
            {"id": prefix + str(i), "group": prefix + str(i), "label": str(i % 2),
             "vector": [sign * (2 * (i % 2) - 1)]}
            for i in range(4)
        ]
    return {"age": age, "train": rows("t"), "evaluation": rows("e")}


class RetentionTests(unittest.TestCase):
    def run_panel(self, panels, **kwargs):
        return memory_trajectory(
            panels, ages=[0, 64, 128], train_ids=[f"t{i}" for i in range(4)],
            evaluation_ids=[f"e{i}" for i in range(4)], **kwargs
        )

    def test_distinguish_basis_drift_from_collapse(self):
        r = self.run_panel([panel(0, 1), panel(64, -1), panel(128, 0)], shared_basis=True)
        self.assertEqual(r["status"], "TESTED")
        points = r["points"]
        self.assertEqual(points[0]["fixed_anchor"]["accuracy"], 1)
        self.assertEqual(points[1]["refitted"]["accuracy"], 1)
        self.assertEqual(points[1]["fixed_anchor"]["accuracy"], 0)
        self.assertEqual(points[2]["refitted"]["accuracy"], 0.5)

    def test_missing_anchor_and_unsupported_transfer(self):
        r = self.run_panel([panel(64, 1)], shared_basis=True)
        self.assertEqual(r["status"], "INCONCLUSIVE")
        self.assertIsNone(r["points"][1]["fixed_anchor"])
        self.assertEqual(r["points"][0]["status"], "NOT_RUN")
        r = self.run_panel([panel(0, 1)])
        self.assertEqual(r["fixed_anchor_status"], "UNSUPPORTED")

    def test_panel_labels_must_not_change(self):
        p = panel(64, 1)
        p["evaluation"][0]["label"] = "1"
        with self.assertRaises(ValueError):
            self.run_panel([panel(0, 1), p])


if __name__ == "__main__":
    unittest.main()
