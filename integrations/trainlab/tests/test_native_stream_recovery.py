import hashlib
import random
from pathlib import Path
import tempfile
import unittest
import torch
from trainlab.native_stream_training import atomic_save, training_snapshot
from trainlab.native_stream_recovery import audit_training_boundary


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "checkpoint.pt"
        self.identity = {"scope": "engineering"}
        self.raw = b"original window"
        self.next = b"next window"
        self.m = torch.nn.Linear(2, 2)
        self.o = torch.optim.AdamW(self.m.parameters(), foreach=False)
        self.m(torch.ones(1,2)).sum().backward()
        self.o.step()
        self.payload = training_snapshot(self.m, self.o, self.identity, 1, len(self.raw)-1,
                                         [0.5], [hashlib.sha256(self.raw).hexdigest()])
    def tearDown(self):
        self.tmp.cleanup()
    def audit(self, windows=None, **kwargs):
        m = torch.nn.Linear(2,2)
        o = torch.optim.AdamW(m.parameters(), foreach=False)
        sha = atomic_save(self.payload, self.path)
        kw = {"path": self.path, "expected_sha256": sha, "identity": self.identity}
        kw.update(kwargs)
        return audit_training_boundary(m, o, [self.raw,self.next] if windows is None else windows, **kw)
    def test_exact(self):
        a = self.audit()
        self.assertEqual(a["optimizer_updates"], 1)
        self.assertEqual(a["optimization_updates_performed"], 0)
        self.assertEqual(a["next_window_sha256"], hashlib.sha256(self.next).hexdigest())
        self.assertTrue(a["restored_optimizer_exact"])
    def test_wrong_tape(self):
        with self.assertRaises(ValueError): self.audit([b"wrong", self.next])
    def test_missing_tape(self):
        with self.assertRaises(ValueError): self.audit([])
    def test_counter(self):
        self.payload["targets"] -= 1
        with self.assertRaises(ValueError): self.audit()
    def test_wrong_identity(self):
        with self.assertRaises(ValueError): self.audit(identity={"scope":"other"})
    def test_wrong_digest(self):
        with self.assertRaises(ValueError): self.audit(expected_sha256="a"*64)
    def test_nonfinite_loss(self):
        self.payload["losses"][0] = float("nan")
        with self.assertRaises(ValueError): self.audit()
    def test_nonfinite_weight(self):
        next(iter(self.payload["model"].values())).fill_(float("inf"))
        with self.assertRaises(ValueError): self.audit()
    def test_invalid_next(self):
        with self.assertRaises(ValueError): self.audit([self.raw,b"x"])


if __name__ == "__main__":
    unittest.main()
