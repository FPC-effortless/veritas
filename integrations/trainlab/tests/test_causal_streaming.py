import json
import tempfile
import unittest
from pathlib import Path

from trainlab.causal_streaming import StreamPlan, state_manifest, stream_diagnostics
from trainlab.research_diagnostics import Adapter, Workbench

PLAN = StreamPlan((1,2,3,4,5,6), ((6,), (1,2,3)), 3, 0, 1024)


def trusted_fixture(*, wrong_reference=False, wrong_restore=False, mutate_peer=False,
                    change_weights=False, missing_reference=False, nonfinite=False):
    weights = {"v": 1}
    shared = {}
    def advance(tokens, carry):
        carry = carry if mutate_peer else dict(carry)
        out = []
        for t in tokens:
            carry["sum"] += t
            out.append([float(carry["sum"]), float(t)])
        if change_weights:
            weights["v"] += 1
        if nonfinite:
            out[0][0] = float("nan")
        return out, carry
    def reference(tokens):
        out, _ = advance(tokens, {"sum": 0})
        if wrong_reference:
            out[0][0] += 1
        return out
    def snapshot(carry):
        shared["source"] = carry
        return json.dumps(carry).encode()
    def load(payload):
        if mutate_peer:
            return shared["source"]
        state = json.loads(payload)
        if wrong_restore:
            state["sum"] += 1
        return state
    ops = {"stream_initial": lambda: {"sum": 0}, "stream_advance": advance,
           "stream_reference": reference, "stream_save": snapshot, "stream_load": load,
           "stream_weights": lambda: weights}
    if missing_reference:
        del ops["stream_reference"]
    return Adapter("constructed-stream", ops, {"persists": "sum", "query_mutates": True,
                  "reset": "new state"})
class StreamingContract(unittest.TestCase):
    def run_contract(self, **kwargs):
        with tempfile.TemporaryDirectory() as root:
            report = Workbench(trusted_fixture(**kwargs),
                {k:"1"*64 for k in ("model","dataset","code","configuration")},
                Path(root)/"run", max_calls=120, required_phases=("decode",)
            ).run(stream_diagnostics(PLAN))
        return {r["name"]:r["status"] for r in report["coverage"]}
    def test_complete(self):
        self.assertEqual(set(self.run_contract().values()), {"TESTED"})
    def test_false_reference(self):
        self.assertEqual(self.run_contract(wrong_reference=True)["stream_partition_parity"], "FAILED")
    def test_bad_restore(self):
        self.assertEqual(self.run_contract(wrong_restore=True)["stream_restore_isolation"], "FAILED")
    def test_shared_state(self):
        self.assertEqual(self.run_contract(mutate_peer=True)["stream_restore_isolation"], "FAILED")
    def test_weight_mutation(self):
        self.assertEqual(self.run_contract(change_weights=True)["stream_weight_immutability"], "FAILED")
    def test_missing(self):
        self.assertEqual(self.run_contract(missing_reference=True)["stream_partition_parity"], "UNSUPPORTED")
    def test_nonfinite(self):
        self.assertEqual(self.run_contract(nonfinite=True)["stream_partition_parity"], "INCONCLUSIVE")
    def test_manifest_types(self):
        self.assertNotEqual(state_manifest({"i":1})["sha256"],state_manifest({"i":1.0})["sha256"])
        self.assertEqual(state_manifest({"a":1,"b":2}),state_manifest({"b":2,"a":1}))
        with self.assertRaises(ValueError):
            state_manifest(float("inf"))
    def test_cyclic(self):
        x=[]; x.append(x)
        with self.assertRaises(ValueError):
            state_manifest(x)
    def test_bad_partition(self):
        with self.assertRaises(ValueError):
            StreamPlan((1,2,3),((1,1),),1,0,100)
if __name__ == "__main__":
    unittest.main()
