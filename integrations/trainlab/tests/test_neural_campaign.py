import importlib.util
import unittest

from trainlab.neural_campaign import ARMS, intervention_campaign
from trainlab.neural_readers import fit_readers


class CampaignTests(unittest.TestCase):
    def test_specific_switch(self):
        rows = [{"id": "a", "original_target": "x", "edited_target": "y"}]
        resets = []
        def run(row, arm):
            return "y" if arm in ("edited", "edited_patch") else "x"
        report = intervention_campaign(
            rows, run, lambda: resets.append(1), required_ids=["a"]
        )
        self.assertEqual(len(resets), len(ARMS))
        self.assertEqual(report["specific_switch_rate"], 1)
        self.assertEqual(report["counts"]["autonomous_pair_correct"], 1)

    def test_bad_sham_and_missing_arm(self):
        rows = [{"id": "a", "original_target": "x", "edited_target": "y"}]
        def run(row, arm):
            return "y" if arm == "sham" else "x"
        report = intervention_campaign(rows, run, lambda: None, required_ids=["a"])
        self.assertEqual(report["status"], "FAILED")
        self.assertIsNone(report["specific_switch_rate"])

        def incomplete(row, arm):
            if arm == "edited":
                raise RuntimeError("missing")
            return "x"
        report = intervention_campaign(
            rows, incomplete, lambda: None, required_ids=["a"]
        )
        self.assertEqual(report["status"], "INCONCLUSIVE")
        self.assertEqual(report["cases"][0]["errors"], {"edited": "RuntimeError"})

    def test_reject_excess_budget(self):
        rows = [{"id": "a", "original_target": "x", "edited_target": "y"}]
        with self.assertRaises(ValueError):
            intervention_campaign(
                rows, lambda *_: "x", lambda: None, required_ids=["a"], max_calls=6
            )


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class ReaderTests(unittest.TestCase):
    def test_readers_and_controls(self):
        train = [
            {"id": f"t{i}", "group": f"tg{i}", "label": str(i % 2),
             "vector": [float(i % 2)], "control_vector": [0.0]}
            for i in range(8)
        ]
        evaluation = [
            {"id": f"e{i}", "group": f"eg{i}", "label": str(i % 2),
             "vector": [float(i % 2)], "control_vector": [0.0]}
            for i in range(4)
        ]
        r = fit_readers(train, evaluation, steps=40, hidden=4, learning_rate=0.2)
        self.assertEqual(r["readers"]["vector"]["linear"]["accuracy"], 1)
        self.assertEqual(r["readers"]["control_vector"]["linear"]["accuracy"], 0.5)
        self.assertIn("mlp_shuffled_labels", r["readers"]["vector"])
        self.assertEqual(r["scientific_qualification"], "NOT_QUALIFIED")
        with self.assertRaises(ValueError):
            fit_readers(train, [{**evaluation[0], "group": "tg0"}])
        with self.assertRaises(ValueError):
            fit_readers(train, [{k: v for k, v in evaluation[0].items()
                                 if k != "control_vector"}])


if __name__ == "__main__":
    unittest.main()
