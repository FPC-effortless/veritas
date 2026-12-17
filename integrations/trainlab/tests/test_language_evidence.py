"""Engineering fixtures only; no scientific language-model claim."""
import json
import tempfile
import unittest
from pathlib import Path

from trainlab.language_evidence import prepare, score
from trainlab.runner import LabError, digest


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan = {
            "schema": "trainlab.language-evidence.v1", "mode": "generation",
            "predictions": "predictions.jsonl", "report": "report.json",
            "min_cases": 2, "min_documents": 2, "min_accuracy": 0.5
        }
        self.hashes = {}
        self.pin("train", [{"id": "t", "text": "train document"}])
        self.pin("validation", [{"id": "v1", "text": "first test"},
                                {"id": "v2", "text": "second test"}])
        self.pin("cases", [{"id": "1", "document_id": "v1", "answers": ["A"]},
                           {"id": "2", "document_id": "v2", "answers": ["B"]}])
        self.pin("checkpoint", [{"fixture": "not a model"}])

    def write_rows(self, name, values):
        path = self.root / name
        path.write_text("".join(json.dumps(x) + "\n" for x in values), encoding="utf-8")
        return path

    def pin(self, key, values):
        path = self.write_rows(key + ".jsonl", values)
        self.hashes[path.name] = digest(path)
        self.plan[key] = {"file": path.name, "sha256": digest(path)}

    def test_rescore(self):
        cases, report = prepare(self.root, self.plan, self.hashes)
        predictions = self.write_rows("p.jsonl", [
            {"id": "1", "mode": "generation", "generated_text": "A"},
            {"id": "2", "mode": "generation", "generated_text": "C"}])
        self.assertEqual(report["evaluated_unique_documents"], 2)
        self.assertEqual(score(self.plan, cases, predictions)["accuracy"], 0.5)

    def test_normalized_document_overlap(self):
        self.pin("train", [{"id": "different", "text": " first   test "}])
        with self.assertRaisesRegex(LabError, "document overlap"):
            prepare(self.root, self.plan, self.hashes)

    def test_document_id_overlap(self):
        self.pin("train", [{"id": "v1", "text": "other"}])
        with self.assertRaisesRegex(LabError, "ID overlap"):
            prepare(self.root, self.plan, self.hashes)

    def test_checkpoint_mutation(self):
        self.write_rows("checkpoint.jsonl", [{"fixture": "mutated"}])
        with self.assertRaisesRegex(LabError, "hash mismatch"):
            prepare(self.root, self.plan, self.hashes)

    def test_ranking_not_generation(self):
        cases, _ = prepare(self.root, self.plan, self.hashes)
        predictions = self.write_rows("p.jsonl", [
            {"id": "1", "mode": "candidate_ranking", "chosen_candidate": "A"},
            {"id": "2", "mode": "candidate_ranking", "chosen_candidate": "B"}])
        with self.assertRaises(LabError):
            score(self.plan, cases, predictions)

    def test_incomplete_coverage(self):
        cases, _ = prepare(self.root, self.plan, self.hashes)
        predictions = self.write_rows("p.jsonl", [
            {"id": "1", "mode": "generation", "generated_text": "A"}])
        with self.assertRaisesRegex(LabError, "coverage mismatch"):
            score(self.plan, cases, predictions)

    def test_one_document_not_two(self):
        self.pin("cases", [{"id": "1", "document_id": "v1", "answers": ["A"]},
                           {"id": "2", "document_id": "v1", "answers": ["B"]}])
        with self.assertRaisesRegex(LabError, "panel too small"):
            prepare(self.root, self.plan, self.hashes)

    def test_candidate_metric_separate(self):
        self.plan["mode"] = "candidate_ranking"
        self.pin("cases", [{"id": "1", "document_id": "v1", "answers": ["A"],
                            "candidates": ["A", "B"]},
                           {"id": "2", "document_id": "v2", "answers": ["B"],
                            "candidates": ["A", "B"]}])
        cases, _ = prepare(self.root, self.plan, self.hashes)
        predictions = self.write_rows("p.jsonl", [
            {"id": "1", "mode": "candidate_ranking", "chosen_candidate": "A"},
            {"id": "2", "mode": "candidate_ranking", "chosen_candidate": "B"}])
        result = score(self.plan, cases, predictions)
        self.assertEqual(result["metric"], "candidate_accuracy")
        self.assertEqual(result["accuracy"], 1.0)
