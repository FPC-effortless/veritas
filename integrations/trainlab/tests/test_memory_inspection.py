import math
import unittest

from trainlab.memory_inspection import inspect_routing, inspect_write


def row(rid, weights, *, bank="b", head="h", direction="write"):
    return {
        "id": rid, "bank": bank, "head": head, "direction": direction,
        "weights": weights,
    }


class RoutingTests(unittest.TestCase):
    def test_entropy_and_head_overlap(self):
        rows = [
            row("a", [1, 0, 0]), row("b", [0, 1, 0]),
            row("c", [0.5, 0.5, 0], head="other"),
        ]
        report = inspect_routing(
            rows, required_ids=["a", "b", "c"], comparisons=[["a", "b"], ["a", "c"]]
        )
        self.assertEqual(report["observations"][0]["entropy_nats"], 0)
        self.assertAlmostEqual(report["observations"][2]["entropy_nats"], math.log(2))
        self.assertEqual(report["observations"][2]["top_slots"], [0, 1])
        self.assertEqual(report["groups"][0]["mean_slot_mass"], [0.5, 0.5, 0])
        self.assertEqual(report["groups"][0]["zero_mass_slots"], [2])
        self.assertAlmostEqual(report["groups"][0]["effective_slots_of_mean"], 2)
        self.assertEqual(report["comparisons"][0]["overlap_mass"], 0)
        self.assertEqual(report["comparisons"][1]["overlap_mass"], 0.5)

    def test_tiny_positive_mass_not_unused(self):
        tiny = math.ulp(0.0)
        report = inspect_routing(
            [row("a", [1, tiny]), row("b", [1, 0])], required_ids=["a", "b"]
        )
        group = report["groups"][0]
        self.assertEqual(group["zero_mass_slots"], [])
        self.assertEqual(group["mean_mass_underflow_slots"], [1])

    def test_invalid_panel_and_coordinates(self):
        with self.assertRaises(ValueError):
            inspect_routing([row("a", [1, 0])], required_ids=["b"])
        with self.assertRaises(ValueError):
            inspect_routing([row("a", [2, 1])], required_ids=["a"])
        with self.assertRaises(ValueError):
            inspect_routing(
                [row("a", [1]), row("b", [1], bank="other")],
                required_ids=["a", "b"], comparisons=[["a", "b"]],
            )

    def test_reject_nonfinite_and_inconsistent_width(self):
        with self.assertRaises(ValueError):
            inspect_routing([row("a", [float("nan")])], required_ids=["a"])
        with self.assertRaises(ValueError):
            inspect_routing(
                [row("a", [1]), row("b", [0, 1])], required_ids=["a", "b"]
            )


class WriteTests(unittest.TestCase):
    def test_protection_and_unprotected_change(self):
        report = inspect_write([[1, 2], [3, 4]], [[1, 2], [4, 4]], protected_slots=[0])
        self.assertEqual(report["status"], "TESTED")
        self.assertEqual(report["changed_slots"], 1)
        self.assertEqual(report["records"][1]["l2_change"], 1)
        self.assertEqual(report["protected_violations"], [])

    def test_tiny_protected_mutation_is_failure(self):
        tiny = math.ulp(0.0)
        report = inspect_write([[0]], [[tiny]], protected_slots=[0])
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["protected_violations"], [0])
        self.assertEqual(report["records"][0]["l2_change"], tiny)

    def test_no_protection_is_not_applicable(self):
        report = inspect_write([[1]], [[1]], protected_slots=[])
        self.assertEqual(report["protection_status"], "NOT_APPLICABLE")

    def test_malformed_inputs(self):
        with self.assertRaises(ValueError):
            inspect_write([[1]], [[1, 2]], protected_slots=[0])
        with self.assertRaises(ValueError):
            inspect_write([[1]], [[1]], protected_slots=[True])


class PrecisionRegression(unittest.TestCase):
    def test_exact_integer_and_mixed_slot_deltas(self):
        for a,b in [(2**53,2**53+1),(float(2**53),2**53+1),(2**53+1,float(2**53))]:
            r=inspect_write([[a]],[[b]],protected_slots=[0])
            self.assertEqual(r['protected_violations'],[0])
            self.assertEqual(r['records'][0]['l2_change'],1)
            self.assertEqual(r['records'][0]['max_abs_change'],1)

        tiny = math.ulp(0.0)
        r = inspect_write([[0.0], [2**53 + 1]], [[tiny], [2**53 + 1]], protected_slots=[0, 1])
        self.assertEqual(r["protected_violations"], [0])
        self.assertEqual(r["records"][0]["l2_change"], tiny)
        self.assertEqual(r["records"][1]["l2_change"], 0.0)


if __name__ == "__main__":
    unittest.main()
