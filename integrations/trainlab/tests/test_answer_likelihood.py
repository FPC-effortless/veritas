import importlib.util
import math
import unittest

from trainlab.answer_likelihood import compare_candidates, score_answer
from trainlab.runner import LabError


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class AnswerLikelihoodTests(unittest.TestCase):
    def setUp(self):
        import torch

        self.torch = torch
        self.calls = []
        self.resets = 0

    def reset(self):
        self.resets += 1

    def test_full_vocabulary_and_causal_shift(self):
        def forward(ids):
            self.calls.append(ids)
            return self.torch.tensor([
                [20.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, 0.0, 0.0],
                [0.0, 0.0, math.log(2), 0.0],
            ], dtype=self.torch.float64)

        result = score_answer(
            forward, self.reset, prompt_ids=[0, 1], answer_ids=[3, 2], vocab_size=4
        )
        self.assertEqual(self.calls, [(0, 1, 3)])
        self.assertEqual(self.resets, 1)
        self.assertAlmostEqual(result["positions"][0]["log_probability"], -math.log(4))
        self.assertAlmostEqual(result["positions"][1]["log_probability"], math.log(2 / 5))
        self.assertAlmostEqual(result["sum_log_probability"], math.log(0.1))
        self.assertEqual(result["positions"][0]["tied_at_target"], 4)
        self.assertEqual(result["teacher_forced_top1_accuracy"], 0.5)

    def test_outside_candidate_competition_is_visible(self):
        def forward(ids):
            return self.torch.tensor([[0.0, 1.0, 10.0]] * len(ids))

        report = compare_candidates(
            forward, self.reset, prompt_ids=[0],
            candidates=[{"id": "a", "answer_ids": [0]}, {"id": "b", "answer_ids": [1]}],
            vocab_size=3,
        )
        self.assertEqual(report["sequence_likelihood_winners"], ["b"])
        self.assertEqual(self.resets, 2)
        for row in report["records"]:
            self.assertLess(row["score"]["sum_log_probability"], -8)
            self.assertEqual(row["score"]["positions"][0]["top1_id"], 2)

    def test_budget_rejects_before_callbacks(self):
        with self.assertRaises(LabError):
            score_answer(
                lambda ids: self.fail("unexpected forward"), self.reset,
                prompt_ids=[0, 1], answer_ids=[2], vocab_size=3, max_logit_elements=5,
            )
        self.assertEqual(self.resets, 0)

    def test_partial_panel_has_no_winner(self):
        def forward(ids):
            if len(ids) > 1:
                raise RuntimeError("unavailable")
            return self.torch.zeros((1, 3))

        report = compare_candidates(
            forward, self.reset, prompt_ids=[0],
            candidates=[{"id": "a", "answer_ids": [1]}, {"id": "b", "answer_ids": [1, 2]}],
            vocab_size=3,
        )
        self.assertEqual(report["status"], "INCONCLUSIVE")
        self.assertIsNone(report["sequence_likelihood_winners"])
        self.assertIsNone(report["mean_token_likelihood_winners"])
        self.assertEqual(report["records"][1]["error"], "RuntimeError")

    def test_shape_and_nonfinite_rejected(self):
        for logits in (self.torch.zeros((1, 2)),
                       self.torch.tensor([[0.0, float("nan"), 0.0]])):
            with self.subTest(logits=logits), self.assertRaises(LabError):
                score_answer(
                    lambda ids: logits, self.reset,
                    prompt_ids=[0], answer_ids=[1], vocab_size=3,
                )

    def test_real_torch_module_and_no_grad(self):
        t = self.torch
        model = t.nn.Embedding(3, 3).eval()
        with t.no_grad():
            model.weight.copy_(t.eye(3) * 4)

        def forward(ids):
            self.assertFalse(t.is_grad_enabled())
            return model(t.tensor(ids))

        report = score_answer(
            forward, self.reset, prompt_ids=[1], answer_ids=[1, 1], vocab_size=3
        )
        self.assertEqual(report["teacher_forced_top1_accuracy"], 1)
        self.assertAlmostEqual(report["sum_log_probability"], -2 * math.log1p(2 * math.exp(-4)))


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class PrecisionRegression(unittest.TestCase):
    def test_no_false_tie(self):
        import torch

        def forward(ids):
            return torch.tensor([[0., -50.], [0., -40.]][:len(ids)], dtype=torch.float64)
        r = compare_candidates(forward, lambda:None, prompt_ids=[1], candidates=[
            {'id':'short','answer_ids':[0]}, {'id':'long','answer_ids':[0,0]}], vocab_size=2)
        self.assertEqual(r['sequence_likelihood_winners'], ['short'])
        self.assertEqual(r['mean_token_likelihood_winners'], ['short'])
        self.assertEqual(
            r['records'][0]['score']['sum_log_probability'], -math.log1p(math.exp(-50.))
        )

    def test_aggregate_overflow_is_lab_error(self):
        import torch

        def forward(ids):
            return torch.tensor([[0., -1e308]]*len(ids), dtype=torch.float64)
        with self.assertRaisesRegex(LabError, 'unrepresentable sequence log probability'):
            score_answer(forward, lambda:None, prompt_ids=[0], answer_ids=[1,1], vocab_size=2)


if __name__ == "__main__":
    unittest.main()
