import importlib.util
import math
import unittest

from trainlab.memory_subspaces import inspect_subspaces, patch_subspace


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class SubspaceTests(unittest.TestCase):
    def setUp(self):
        self.spec = {"singular_values": [1, 0.1], "right_vectors": [[1, 0], [0, 1]],
                     "threshold": 0.5}

    def test_initial_and_propagated_magnitudes(self):
        report = inspect_subspaces([[3], [4]], **self.spec)
        stable, boundary, vulnerable = report["bands"]
        self.assertAlmostEqual(stable["initial_l2_fraction"], 0.6)
        self.assertAlmostEqual(vulnerable["initial_l2_fraction"], 0.8)
        self.assertEqual(boundary["direction_indices"], [])
        self.assertAlmostEqual(vulnerable["conditional_gain"], 0.08)
        self.assertAlmostEqual(report["total_conditional_gain"], math.hypot(3, 0.4) / 5)
        self.assertEqual(report["relative_reconstruction_error"], 0)

    def test_rotated_basis_and_complementary_patches(self):
        q = math.sqrt(0.5)
        spec = {**self.spec, "right_vectors": [[q, q], [q, -q]]}
        for band, expected in (("stable", [[3], [4]]), ("vulnerable", [[3], [0]])):
            report = patch_subspace([[1], [2]], [[5], [2]], band=band, **spec)
            self.assertEqual(report["status"], "TESTED")
            for row, wanted in zip(report["patched_bank"], expected):
                self.assertAlmostEqual(row[0], wanted[0])

    def test_ambiguity_band_prevents_splitting_tied_directions(self):
        spec = {**self.spec, "singular_values": [0.50000000001, 0.49999999999]}
        report = inspect_subspaces([[3], [4]], **spec)
        self.assertEqual(report["bands"][1]["direction_indices"], [0, 1])
        patch = patch_subspace([[0], [0]], [[3], [4]], band="stable", **spec)
        self.assertEqual(patch["status"], "INCONCLUSIVE")
        self.assertIsNone(patch["patched_bank"])

    def test_chain_of_near_degenerate_values_stays_together(self):
        report = inspect_subspaces(
            [[1], [2], [3]], singular_values=[0.56, 0.51, 0.46],
            right_vectors=[[1, 0, 0], [0, 1, 0], [0, 0, 1]],
            threshold=0.5, margin=0.051,
        )
        self.assertEqual(report["bands"][1]["direction_indices"], [0, 1, 2])

    def test_zero_contrast_is_inconclusive(self):
        self.assertEqual(inspect_subspaces([[0], [0]], **self.spec)["status"], "INCONCLUSIVE")
        result = patch_subspace([[1], [2]], [[1], [2]], band="stable", **self.spec)
        self.assertIsNone(result["patched_bank"])

    def test_subnormal_contrast_preserves_magnitude_ratio(self):
        tiny = math.ulp(0.0)
        report = inspect_subspaces([[tiny], [tiny]], **self.spec)
        self.assertAlmostEqual(report["bands"][0]["initial_l2_fraction"], math.sqrt(0.5))
        patch = patch_subspace([[0], [0]], [[tiny], [0]], band="stable", **self.spec)
        self.assertEqual(patch["patched_bank"], [[tiny], [0]])

    def test_underflow_of_weighted_component_is_explicit(self):
        report = inspect_subspaces(
            [[1], [math.ulp(0.0)]], **{**self.spec, "singular_values": [1, 0.1]}
        )
        self.assertEqual(report["status"], "INCONCLUSIVE")
        self.assertTrue(report["bands"][2]["weighted_component_underflow"])
        self.assertIsNone(report["total_conditional_gain"])

    def test_patch_lost_to_recipient_rounding_is_not_success(self):
        q = math.sqrt(0.5)
        spec = {**self.spec, "right_vectors": [[q, q], [q, -q]]}
        result = patch_subspace([[1e90], [1e90]], [[1e90], [math.nextafter(1e90, math.inf)]],
                                band="stable", **spec)
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertIsNone(result["patched_bank"])

    def test_invalid_basis_shape_and_lossy_values(self):
        with self.assertRaises(ValueError):
            inspect_subspaces([[1], [2]], **{**self.spec, "right_vectors": [[1, 0], [1, 0]]})
        with self.assertRaises(ValueError):
            inspect_subspaces([[2**53 + 1], [0]], **self.spec)
        with self.assertRaises(ValueError):
            inspect_subspaces([[1e100], [math.ulp(0.0)]], **self.spec)
        with self.assertRaises(ValueError):
            patch_subspace([[1], [2]], [[1]], band="stable", **self.spec)


if __name__ == "__main__":
    unittest.main()
