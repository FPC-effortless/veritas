import importlib.util
import math
import unittest

from trainlab.repair_controls import assess_repair, inspect_subspace_gradients
from trainlab.subspace_discovery import discover_subspace, matched_directional_controls


def panel(prefix, values):
    return [
        {"id": f"{prefix}{i}", "group": prefix + str(i),
         "label": label, "vector": vector}
        for i, (label, vector) in enumerate(values)
    ]


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class DiscoveryTests(unittest.TestCase):
    def test_held_out_discriminative_axis(self):
        train = panel("t", [
            ("a", [-3, 1]), ("a", [-3, -1]), ("a", [-3, 0]),
            ("b", [3, 1]), ("b", [3, -1]), ("b", [3, 0]),
        ])
        ev = panel("e", [("a", [-2, 0.5]), ("b", [2, -0.5])])
        result = discover_subspace(train, ev, rank=1)
        self.assertEqual(result["scores"]["discovered"]["accuracy"], 1)
        self.assertAlmostEqual(abs(result["basis_rows"][0][0]), 1)
        self.assertEqual(result["majority_accuracy"], 0.5)
        self.assertIsNotNone(result["scores"]["random_rank_matched"])

    def test_evaluation_never_changes_learned_basis(self):
        train = panel("t", [("a", [0, 0]), ("b", [1, 0])])
        a = discover_subspace(train, panel("e", [("a", [0, 0])]), rank=1)
        b = discover_subspace(train, panel("f", [("b", [0, 50])]), rank=1)
        self.assertEqual(a["basis_rows"], b["basis_rows"])
        self.assertEqual(a["train_scale"], b["train_scale"])

    def test_constant_decimal_features_not_discoverable(self):
        train = panel("t", [("a", [0.1, 0.3]), ("a", [0.1, 0.3]),
                            ("b", [0.1, 0.3])])
        result = discover_subspace(train, panel("e", [("a", [0.1, 0.3])]), rank=1)
        self.assertIsNone(result["basis_rows"])
        self.assertEqual(result["status"], "INCONCLUSIVE")

    def test_group_leakage_and_lossy_integer_rejected(self):
        train = panel("t", [("a", [0]), ("b", [1])])
        ev = panel("e", [("a", [0])])
        ev[0]["group"] = train[0]["group"]
        with self.assertRaises(ValueError):
            discover_subspace(train, ev, rank=1)
        with self.assertRaises(ValueError):
            discover_subspace(train, panel("e", [("a", [2**53 + 1])]), rank=1)

    def test_subnormal_feature_signal(self):
        tiny = math.ulp(0.0)
        train = panel("t", [("a", [0]), ("b", [tiny])])
        result = discover_subspace(train, panel("e", [("b", [tiny])]), rank=1)
        self.assertEqual(result["scores"]["discovered"]["accuracy"], 1)

    def test_norm_matched_random_controls(self):
        result = matched_directional_controls(
            [[0], [0], [0]], [[3], [4], [5]], basis_rows=[[1, 0, 0]], seeds=[1, 2, 3],
        )
        self.assertEqual(result["status"], "TESTED")
        self.assertEqual(result["rank"], 1)
        self.assertEqual(result["target_l2"], 3)
        for arm in result["records"]:
            self.assertAlmostEqual(math.hypot(*(r[0] for r in arm["bank"])), 3)
        self.assertEqual(result["records"][0]["bank"], [[3], [0], [0]])

    def test_zero_target_withholds_all_patches(self):
        result = matched_directional_controls(
            [[0], [0]], [[0], [1]], basis_rows=[[1, 0]], seeds=[1],
        )
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertTrue(all(r["bank"] is None for r in result["records"]))

    def test_reject_nonorthogonal_basis_and_duplicate_seeds(self):
        for basis, seeds in (([[1, 0], [1, 0]], [1]), ([[1, 0]], [1, 1])):
            with self.assertRaises(ValueError):
                matched_directional_controls(
                    [[0], [0]], [[1], [1]], basis_rows=basis, seeds=seeds,
                )

    def test_gradient_projection_of_actual_autograd(self):
        import torch

        state = torch.zeros((2, 1), dtype=torch.float64, requires_grad=True)
        loss = (state * torch.tensor([[3.0], [4.0]], dtype=torch.float64)).sum()
        gradient, = torch.autograd.grad(loss, state)
        report = inspect_subspace_gradients(gradient, basis_rows=[[1, 0]])
        self.assertEqual(report["gradient_l2"], 5)
        self.assertAlmostEqual(report["projected_l2_fraction"], 0.6)
        self.assertAlmostEqual(report["residual_l2_fraction"], 0.8)
        self.assertIsNone(state.grad)

    def test_zero_gradient_is_not_success(self):
        import torch

        result = inspect_subspace_gradients(torch.zeros((2, 1)), basis_rows=[[1, 0]])
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertIsNone(result["projected_l2_fraction"])


def repair_rows():
    return [
        {"id": "f", "slice": "focal", "target": "yes", "baseline": "no",
         "sham": "no", "candidate": "yes", "control": "no"},
        {"id": "c", "slice": "collateral", "target": "yes", "baseline": "yes",
         "sham": "yes", "candidate": "yes", "control": "yes"},
    ]


class RepairTests(unittest.TestCase):
    def screen(self, rows):
        return assess_repair(
            rows, required_ids=["f", "c"], min_focal_gain=0.5, max_collateral_damage=0,
        )

    def test_repair_must_help_and_beat_control(self):
        rows = repair_rows()
        self.assertEqual(self.screen(rows)["decision"], "MEETS_DECLARED_SCREEN")
        rows[0]["control"] = "yes"
        self.assertEqual(self.screen(rows)["status"], "FAILED")

    def test_collateral_damage_is_not_hidden(self):
        rows = repair_rows()
        rows[1]["candidate"] = "no"
        result = self.screen(rows)
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["slices"]["collateral"]["metrics"]["damaged_ids"], ["c"])

    def test_missing_and_sham_failure(self):
        rows = repair_rows()
        rows[0]["candidate"] = None
        self.assertEqual(self.screen(rows)["status"], "INCONCLUSIVE")
        rows[1]["sham"] = "wrong"
        self.assertEqual(self.screen(rows)["decision"], "SHAM_PARITY_FAILURE")

    def test_no_baseline_correct_collateral_is_inconclusive(self):
        rows = repair_rows()
        rows[1]["baseline"] = rows[1]["sham"] = "no"
        self.assertEqual(self.screen(rows)["status"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
