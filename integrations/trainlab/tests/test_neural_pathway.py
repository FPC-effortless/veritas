import math
import unittest

from trainlab.neural_pathway import frozen_centroid_probe, paired_pathway


class PathwayTests(unittest.TestCase):
    def test_collapse_despite_distinct_captures(self):
        rows = [{"id": "a", "original_target": "red", "edited_target": "blue",
                 "original_answer": "red", "edited_answer": "red",
                 "no_evidence_answer": "red", "captures": {
                     "write": {"original": [1, 0], "edited": [0, 1]},
                     "read": {"original": [1, 0], "edited": [1, 0]}}}]
        r = paired_pathway(rows, required_ids=["a"], stages=["write", "read"])
        self.assertEqual(r["paired_accuracy"], 0)
        self.assertEqual(r["answers"]["all_three_same"], 1)
        self.assertGreater(r["stages"][0]["mean_relative_l2"], 1)
        self.assertEqual(r["stages"][1]["mean_relative_l2"], 0)
        self.assertEqual(r["scientific_qualification"], "NOT_QUALIFIED")

    def test_tiny_distinct_vectors_remain_distinct(self):
        for scale in (1e-200, 1e-320, math.ulp(0.0), 1e100):
            with self.subTest(scale=scale):
                rows = [{"id": "a", "original_target": "x", "edited_target": "y",
                         "captures": {"write": {"original": [scale, 0],
                                                "edited": [0, scale]}}}]
                report = paired_pathway(rows, required_ids=["a"], stages=["write"])
                distance = report["cases"][0]["distances"]["write"]
                self.assertEqual(distance["l2"], math.hypot(scale, scale))
                self.assertGreater(distance["l2"], 0)
                self.assertAlmostEqual(distance["relative_l2"], math.sqrt(2))
                self.assertAlmostEqual(report["stages"][0]["mean_relative_l2"], math.sqrt(2))
                self.assertFalse(distance["relative_l2_underflow"])

    def test_unrepresentable_ratio_is_not_zero(self):
        tiny = math.ulp(0.0)
        rows = [{"id": "a", "original_target": "x", "edited_target": "y",
                 "captures": {"write": {"original": [1e100, 0],
                                        "edited": [1e100, tiny]}}}]
        report = paired_pathway(rows, required_ids=["a"], stages=["write"])
        distance = report["cases"][0]["distances"]["write"]
        self.assertEqual(distance["l2"], tiny)
        self.assertIsNone(distance["relative_l2"])
        self.assertTrue(distance["relative_l2_underflow"])
        self.assertEqual(report["stages"][0]["observed"], 1)
        self.assertEqual(report["stages"][0]["relative_l2_underflow_cases"], 1)
        self.assertIsNone(report["stages"][0]["mean_relative_l2"])

    def test_unrepresentable_mean_is_not_zero(self):
        tiny = math.ulp(0.0)
        rows = [
            {"id": i, "original_target": "x", "edited_target": "y",
             "captures": {"write": {"original": [1, 0], "edited": [1, delta]}}}
            for i, delta in (("a", tiny), ("b", 0))
        ]
        report = paired_pathway(rows, required_ids=["a", "b"], stages=["write"])
        self.assertEqual(report["cases"][0]["distances"]["write"]["relative_l2"], tiny)
        self.assertEqual(report["cases"][1]["distances"]["write"]["relative_l2"], 0)
        self.assertIsNone(report["stages"][0]["mean_relative_l2"])
        self.assertTrue(report["stages"][0]["mean_relative_l2_underflow"])

    def test_centroid_scoring_preserves_tiny_separation(self):
        train = [{"id": "a", "group": "g1", "label": "x", "vector": [0]},
                 {"id": "b", "group": "g2", "label": "y", "vector": [1e-200]}]
        ev = [{"id": "c", "group": "g3", "label": "x", "vector": [0]},
              {"id": "d", "group": "g4", "label": "y", "vector": [1e-200]}]
        self.assertEqual(frozen_centroid_probe(train, ev)["accuracy"], 1)

    def test_missing_is_not_success_or_zero(self):
        rows = [{"id": "a", "original_target": "red", "edited_target": "blue"}]
        r = paired_pathway(rows, required_ids=["a"], stages=["write"])
        self.assertEqual(r["capture_status"], "INCONCLUSIVE")
        self.assertIsNone(r["paired_accuracy"])
        self.assertIsNone(r["stages"][0]["mean_relative_l2"])
        with self.assertRaises(ValueError):
            paired_pathway(rows, required_ids=["b"], stages=["write"])

    def test_reject_nonfinite(self):
        rows = [{"id": "a", "original_target": "red", "edited_target": "blue",
                 "captures": {"write": {"original": [float("nan")], "edited": [0]}}}]
        with self.assertRaises(ValueError):
            paired_pathway(rows, required_ids=["a"], stages=["write"])

    def test_probe_generalizes_and_rejects_leakage(self):
        train = [{"id": "a", "group": "train1", "label": "x", "vector": [0, 0]},
                 {"id": "b", "group": "train2", "label": "y", "vector": [2, 0]}]
        ev = [{"id": "c", "group": "eval1", "label": "x", "vector": [0.1, 0]},
              {"id": "d", "group": "eval2", "label": "y", "vector": [1.9, 0]}]
        result = frozen_centroid_probe(train, ev)
        self.assertEqual(result["accuracy"], 1)
        self.assertEqual(result["train_majority_baseline"], 0.5)
        with self.assertRaises(ValueError):
            frozen_centroid_probe(train, [{**ev[0], "group": "train1"}])

    def test_probe_collapsed_representations(self):
        train = [{"id": "a", "group": "g1", "label": "x", "vector": [1]},
                 {"id": "b", "group": "g2", "label": "y", "vector": [1]}]
        ev = [{"id": "c", "group": "g3", "label": "x", "vector": [1]},
              {"id": "d", "group": "g4", "label": "y", "vector": [1]}]
        self.assertEqual(frozen_centroid_probe(train, ev)["accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
