"""Native byte evidence: real CPU operations on constructed engineering fixtures."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from trainlab.native_byte_evidence import greedy_bytes, replay, run, shingle_overlap, tensor_identity
from trainlab.runner import LabError, digest

HAS_TORCH = importlib.util.find_spec("torch") is not None
HAS_SAFE = importlib.util.find_spec("safetensors") is not None


class PartialOverlapTests(unittest.TestCase):
    def test_shared_excerpt(self):
        phrase = "one two three four five six seven eight nine ten"
        result = shingle_overlap({"a": {"text": "start " + phrase}},
                                 {"b": {"text": phrase.upper() + " end"}}, 8)
        self.assertGreater(result["matching_validation_windows"], 0)
        self.assertEqual(result["affected_validation_documents"], 1)

    def test_distinct(self):
        self.assertEqual(shingle_overlap({"a": {"text": "one two three four five six seven eight"}},
                                        {"b": {"text": "nine ten eleven twelve thirteen fourteen fifteen sixteen"}}, 8)
                         ["matching_validation_windows"], 0)


@unittest.skipUnless(HAS_TORCH and HAS_SAFE, "optional torch/safetensors required")
class NativeTests(unittest.TestCase):
    def setUp(self):
        import torch
        from safetensors.torch import save_file
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.original = self.root / "run"
        self.original.mkdir()
        self.output = self.original / "output"
        self.output.mkdir()
        self.hashes = {}
        def pin(name, data):
            path = self.root / name
            path.write_text(data, encoding="utf-8")
            self.hashes[name] = digest(path)
            return {"file": name, "sha256": self.hashes[name]}
        self.pin = pin
        def jsonl(items):
            return "".join(json.dumps(x) + "\n" for x in items)
        train = pin("train.jsonl", jsonl([{"id":"t","text":"training words"}]))
        val = pin("val.jsonl", jsonl([{"id":"v","text":"validation words"}]))
        cases = pin("cases.jsonl", jsonl([{"id":"q","document_id":"v","answers":["A"]}]))
        prompts = pin("prompts.jsonl", jsonl([{"id":"q","prompt":"Question: "}]))
        factory = pin("model.py", """import torch
class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.zeros(256))
    def forward(self, x):
        return self.bias.view(1,1,256).expand(1,x.shape[1],256)
def build_model():
    return Model()
""")
        w = torch.zeros(256)
        w[65] = 1
        save_file({"bias": w}, str(self.root / "model.safetensors"))
        self.hashes["model.safetensors"] = digest(self.root / "model.safetensors")
        self.plan = {"schema":"trainlab.language-evidence.v1","mode":"generation",
                     "train":train,"validation":val,"cases":cases,
                     "checkpoint":{"file":"model.safetensors","sha256":self.hashes["model.safetensors"]},
                     "predictions":"pred.jsonl","report":"report.json",
                     "min_cases":1,"min_documents":1,"min_accuracy":1.0}
        self.spec = {"schema":"trainlab.native-byte-evidence.v1","factory":factory,
                     "prompts":prompts,"max_new_bytes":1,"stop_byte":None,
                     "shingle_width":8,"trace":"trace.json"}
        self.config = {"metrics":{"generation_exact_match":"max"},
                       "artifacts":["pred.jsonl","report.json","trace.json"]}
        self.freeze()

    def freeze(self):
        self.pin("plan.json", json.dumps(self.plan))
        self.pin("spec.json", json.dumps(self.spec))
        self.record = {"inputs":dict(self.hashes)}
        (self.original / "experiment.json").write_text(json.dumps(self.config))
        (self.original / "run.json").write_text(json.dumps(self.record))

    def execute(self):
        return run(self.root,self.output,self.config,self.record,"plan.json","spec.json")

    def test_generate_and_replay(self):
        self.assertEqual(self.execute(),0)
        trace=json.loads((self.output / "trace.json").read_text())
        self.assertEqual(trace["cases"][0]["generated_bytes"],[65])
        self.assertEqual(replay(self.root,self.original,"plan.json","spec.json")["status"],
                         "REPRODUCED_EXACT_ARTIFACT_BYTES")

    def test_replay_rejects_changed_trace(self):
        self.execute()
        (self.output / "trace.json").write_text("{}")
        with self.assertRaisesRegex(LabError,"replay artifact mismatch"):
            replay(self.root,self.original,"plan.json","spec.json")

    def test_wrong_answer_retained(self):
        self.plan["cases"]=self.pin("cases.jsonl",
            json.dumps({"id":"q","document_id":"v","answers":["B"]})+"\n")
        self.freeze()
        self.assertEqual(self.execute(),1)
        self.assertEqual(json.loads((self.output / "report.json").read_text())["status"],
                         "NATIVE_THRESHOLD_MISSED")

    def test_checkpoint_mutation(self):
        (self.root/"model.safetensors").write_bytes(b"altered")
        with self.assertRaisesRegex(LabError,"hash mismatch"):
            self.execute()

    def test_loaded_state_dtype_mismatch(self):
        import torch
        from safetensors.torch import save_file
        save_file({"bias":torch.zeros(256,dtype=torch.float64)},str(self.root/"model.safetensors"))
        h=digest(self.root/"model.safetensors")
        self.hashes["model.safetensors"]=h
        self.plan["checkpoint"]["sha256"]=h
        self.freeze()
        with self.assertRaisesRegex(LabError,"loaded state differs"):
            self.execute()

    def test_native_rejects_candidate_mode(self):
        self.plan["mode"]="candidate_ranking"
        self.freeze()
        with self.assertRaisesRegex(LabError,"supports generation only"):
            self.execute()

    def test_tensor_identity_changes(self):
        import torch
        self.assertNotEqual(tensor_identity({"a":torch.zeros(2)}),
                            tensor_identity({"a":torch.ones(2)}))
