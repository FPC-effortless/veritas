import importlib.util
import math
import unittest

from trainlab.retention_spectrum import retention_spectrum


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class RetentionSpectrumTests(unittest.TestCase):
    def test_selective_overwrite(self):
        result = retention_spectrum(
            [[1, 0], [0, 0.5]], horizons=[0, 1, 2],
            contrasts=[
                {"id": "first", "difference": [[1], [0]]},
                {"id": "second", "difference": [[0], [1]]},
            ],
        )
        self.assertEqual(result["reports"][0]["singular_values"], [1, 1])
        self.assertEqual(result["reports"][1]["singular_values"], [1, 0])
        self.assertEqual(result["reports"][2]["singular_values"], [0.5, 0])
        self.assertEqual(result["reports"][2]["contrasts"][0]["conditional_l2_gain"], 0)
        self.assertEqual(result["reports"][2]["contrasts"][1]["conditional_l2_gain"], 0.5)

    def test_protection_does_not_renormalize_prediction_address(self):
        result = retention_spectrum(
            [[0.5, 0.5]], horizons=[1], protected_slots=[0],
            contrasts=[{"id": "first", "difference": [[1], [0]]}],
        )["reports"][0]
        self.assertTrue(result["protected_identity_rows"])
        self.assertAlmostEqual(
            result["contrasts"][0]["conditional_l2_gain"], math.hypot(1, 0.25)
        )

    def test_all_blocked_and_zero_contrast(self):
        result = retention_spectrum(
            [[0.4, 0.2]] * 20, horizons=[20], protected_slots=[0, 1],
            contrasts=[{"id": "zero", "difference": [[0], [0]]}],
        )["reports"][0]
        self.assertEqual(result["singular_values"], [1, 1])
        self.assertTrue(result["protected_identity_rows"])
        self.assertIsNone(result["contrasts"][0]["conditional_l2_gain"])

    def test_fixed_coefficients_agree_with_native_affine_recurrence(self):
        import torch

        alpha = [[0.2, 0.4], [0.5, 0.1], [0.1, 0.6]]
        base = torch.tensor([[0.5, -1.0], [2.0, 0.1]], dtype=torch.float64)
        contrast = torch.tensor([[0.1, 0.2], [-0.3, 0.4]], dtype=torch.float64)
        other = base + contrast
        for i, row in enumerate(alpha):
            a = torch.tensor(row, dtype=torch.float64)
            p = a / max(a.sum().item(), 1e-12)
            target = torch.tensor([i, -i], dtype=torch.float64)
            base = base + a[:, None] * (target - p @ base)
            other = other + a[:, None] * (target - p @ other)
        observed = ((other - base).norm() / contrast.norm()).item()
        result = retention_spectrum(
            alpha, horizons=[3],
            contrasts=[{"id": "delta", "difference": contrast.tolist()}],
        )["reports"][0]
        self.assertAlmostEqual(result["contrasts"][0]["conditional_l2_gain"], observed, places=14)

    def test_zero_and_small_coefficients(self):
        result = retention_spectrum(
            [[0, 0], [1e-20, 0]], horizons=[0, 1, 2]
        )
        self.assertEqual(result["reports"][1]["singular_values"], [1, 1])
        self.assertEqual(result["reports"][2]["singular_values"], [1, 1])

    def test_subnormal_contrast(self):
        result = retention_spectrum(
            [[0.5, 0]], horizons=[1],
            contrasts=[{"id": "tiny", "difference": [[math.ulp(0.0)], [0]]}],
        )["reports"][0]
        self.assertAlmostEqual(result["contrasts"][0]["conditional_l2_gain"], 0.5)

    def test_reject_invalid_inputs(self):
        for alpha, horizons in (
            ([[1.1, 0]], [1]), ([[0.6, 0.6]], [1]),
            ([[0.5, 0], [0.2]], [1]), ([[float("nan")]], [1]),
            ([[0.5]], [1, 0]), ([[0.5]], [2]),
        ):
            with self.subTest(alpha=alpha, horizons=horizons), self.assertRaises(ValueError):
                retention_spectrum(alpha, horizons=horizons)
        with self.assertRaises(ValueError):
            retention_spectrum([[0.5]], horizons=[1], protected_slots=[True])
        with self.assertRaises(ValueError):
            retention_spectrum(
                [[0.5]], horizons=[1],
                contrasts=[{"id": "lossy", "difference": [[2**53 + 1]]}],
            )

    def test_reject_excess_spectral_work(self):
        with self.assertRaises(ValueError):
            retention_spectrum([[0] * 256] * 10, horizons=list(range(11)))


if __name__ == "__main__":
    unittest.main()
