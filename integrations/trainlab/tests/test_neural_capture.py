import importlib.util
import unittest

from trainlab.neural_capture import inspect_forward


@unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch")
class CaptureTests(unittest.TestCase):
    def setUp(self):
        import torch

        self.torch = torch
        self.model = torch.nn.Sequential(
            torch.nn.Linear(2, 2, bias=False), torch.nn.ReLU(),
            torch.nn.Linear(2, 2, bias=False)
        ).eval()
        with torch.no_grad():
            self.model[0].weight.copy_(torch.eye(2))
            self.model[2].weight.copy_(torch.eye(2))
        self.x = torch.tensor([[1.0, 0.0]])

    def test_capture_parity_and_intervention(self):
        t = self.torch
        with t.no_grad():
            expected = self.model(self.x)
        result = inspect_forward(self.model, lambda: self.model(self.x), module_names=["0", "2"])
        self.assertTrue(t.equal(result["result"], expected))
        self.assertEqual(result["captures"][0]["vector"], [1.0, 0.0])
        edited = inspect_forward(
            self.model, lambda: self.model(self.x), module_names=["0", "2"],
            patches={("0", 0): t.tensor([[0.0, 1.0]])}
        )
        self.assertEqual(edited["capture_status"], "TESTED")
        self.assertEqual(edited["captures"][1]["vector"], [0.0, 1.0])
        self.assertTrue(t.equal(self.model(self.x), expected))

    def test_bad_patch_and_budget_remove_hooks(self):
        with self.assertRaises(ValueError):
            inspect_forward(
                self.model, lambda: self.model(self.x), module_names=["0"],
                patches={("0", 0): self.torch.zeros(3)}
            )
        with self.assertRaises(ValueError):
            inspect_forward(
                self.model, lambda: self.model(self.x), module_names=["0"], max_values=1
            )
        self.assertEqual(len(self.model[0]._forward_hooks), 0)
        self.assertEqual(self.model(self.x).tolist(), [[1.0, 0.0]])

    def test_missing_invocation_is_inconclusive(self):
        result = inspect_forward(
            self.model, lambda: self.model(self.x), module_names=["0"],
            patches={("0", 1): self.torch.zeros(1, 2)}
        )
        self.assertEqual(result["capture_status"], "INCONCLUSIVE")
        self.assertEqual(result["missing_patches"], [{"module": "0", "invocation": 1}])

    def test_training_mode_rejected(self):
        self.model.train()
        with self.assertRaises(ValueError):
            inspect_forward(self.model, lambda: self.model(self.x), module_names=["0"])


if __name__ == "__main__":
    unittest.main()
