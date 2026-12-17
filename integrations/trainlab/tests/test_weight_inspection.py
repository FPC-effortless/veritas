import importlib.util
import math
import unittest

from trainlab.weight_inspection import inspect_parameters


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class WeightInspectionTests(unittest.TestCase):
    def setUp(self):
        import torch

        self.torch = torch

    def model(self, values):
        t = self.torch
        model = t.nn.Linear(len(values[0]), len(values), bias=False, dtype=t.float64)
        with t.no_grad():
            model.weight.copy_(t.tensor(values, dtype=t.float64))
        return model.eval()

    def test_rank_and_zero_dimensions(self):
        model = self.model([[3, 0], [0, 0]])
        before = model.weight.detach().clone()
        report = inspect_parameters(model, parameter_names=["weight"], spectral_names=["weight"])
        row = report["records"][0]
        self.assertEqual(report["status"], "TESTED")
        self.assertEqual(row["statistics"]["exact_zero_elements"], 3)
        self.assertEqual(row["statistics"]["exact_zero_rows"], 1)
        self.assertEqual(row["statistics"]["exact_zero_columns"], 1)
        self.assertEqual(row["statistics"]["rms"], 1.5)
        self.assertEqual(row["spectrum"]["rank_at_machine_tolerance"], 1)
        self.assertEqual(row["spectrum"]["stable_rank"], 1)
        self.assertTrue(self.torch.equal(model.weight, before))

    def test_reference_delta(self):
        model = self.model([[3, 4]])
        reference = self.model([[0, 4]])
        report = inspect_parameters(model, parameter_names=["weight"], reference=reference)
        delta = report["records"][0]["comparison"]
        self.assertEqual(delta["exact_changed_elements"], 1)
        self.assertEqual(delta["l2_change"], 3)
        self.assertAlmostEqual(delta["relative_l2_change"], 0.6)

    def test_subnormal_relative_delta(self):
        tiny = math.ulp(0.0)
        model = self.model([[tiny, 0]])
        reference = self.model([[0, tiny]])
        result = inspect_parameters(model, parameter_names=["weight"], reference=reference)
        delta = result["records"][0]["comparison"]
        self.assertGreater(delta["l2_change"], 0)
        self.assertAlmostEqual(delta["relative_l2_change"], math.sqrt(2))
        self.assertEqual(delta["exact_changed_elements"], 2)

    def test_unrepresentable_relative_delta(self):
        model = self.model([[1e100, math.ulp(0.0)]])
        reference = self.model([[1e100, 0]])
        result = inspect_parameters(model, parameter_names=["weight"], reference=reference)
        delta = result["records"][0]["comparison"]
        self.assertIsNone(delta["relative_l2_change"])
        self.assertTrue(delta["relative_l2_underflow"])
        self.assertGreater(delta["l2_change"], 0)

    def test_nonfinite_not_success(self):
        model = self.model([[float("nan"), 0]])
        result = inspect_parameters(model, parameter_names=["weight"], spectral_names=["weight"])
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertIsNone(result["records"][0]["spectrum"])
        self.assertEqual(result["records"][0]["statistics"]["nonfinite_elements"], 1)

    def test_budget_and_shape_mismatch(self):
        model = self.model([[1, 2]])
        with self.assertRaises(ValueError):
            inspect_parameters(model, parameter_names=["weight"], max_elements=1)
        with self.assertRaises(ValueError):
            inspect_parameters(
                model, parameter_names=["weight"], reference=self.model([[1]])
            )
        with self.assertRaises(ValueError):
            inspect_parameters(model, parameter_names=["missing"])


if __name__ == "__main__":
    unittest.main()
