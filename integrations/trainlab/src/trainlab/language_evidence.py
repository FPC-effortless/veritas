"""Opt-in TrainLab wrapper for bounded language-evidence checks.

This checks input bytes and rescoring, not native model execution attestation.
Run as a recipe command: python -m trainlab.language_evidence plan.json -- <argv>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import unicodedata

from .runner import LabError, contained_file, digest, read_json, write_json

MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000


def require(condition, message):
    if not condition:
        raise LabError(message)


def canonical(text):
    require(isinstance(text, str), "expected text")
    return " ".join(unicodedata.normalize("NFKC", text).split())


def rows(path, fields):
    require(path.stat().st_size <= MAX_BYTES, "language evidence JSONL exceeds limit")
    result = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            def pairs(items):
                out = {}
                for k, v in items:
                    require(k not in out, "duplicate JSON key")
                    out[k] = v
                return out
            def constant(_):
                raise LabError("nonfinite JSON value")
            row = json.loads(line, object_pairs_hook=pairs, parse_constant=constant)
            require(isinstance(row, dict) and set(row) == fields, "unexpected evidence row fields")
            key = row["id"]
            require(isinstance(key, str) and bool(key.strip()) and key not in result,
                    "empty or duplicate evidence ID")
            result[key] = row
            require(len(result) <= MAX_ROWS, "too many evidence rows")
    require(bool(result), "empty evidence file")
    return result


def prepare(root, plan, input_hashes):
    require(isinstance(plan, dict) and set(plan) == {
        "schema", "mode", "train", "validation", "cases", "checkpoint",
        "predictions", "report", "min_cases", "min_documents", "min_accuracy"
    }, "invalid language evidence plan fields")
    require(plan["schema"] == "trainlab.language-evidence.v1", "unsupported plan")
    mode = plan["mode"]
    require(mode in ("generation", "candidate_ranking"), "unsupported evaluation mode")
    for key in ("min_cases", "min_documents"):
        require(type(plan[key]) is int and 1 <= plan[key] <= MAX_ROWS, "invalid panel minimum")
    require(type(plan["min_accuracy"]) in (int, float) and
            math.isfinite(plan["min_accuracy"]) and 0 <= plan["min_accuracy"] <= 1,
            "invalid accuracy threshold")
    paths = {}
    hashes = {}
    for key in ("train", "validation", "cases", "checkpoint"):
        entry = plan[key]
        require(isinstance(entry, dict) and set(entry) == {"file", "sha256"},
                "expected pinned input pointer")
        path = contained_file(root, entry["file"])
        actual = digest(path)
        require(actual == entry["sha256"] == input_hashes.get(entry["file"]),
                "pinned/TrainLab input hash mismatch: " + key)
        paths[key] = path
        hashes[key] = actual
    require(len(set(paths.values())) == 4, "evidence inputs must be separate files")
    train = rows(paths["train"], {"id", "text"})
    val = rows(paths["validation"], {"id", "text"})
    def document_hashes(documents):
        texts = [canonical(r["text"]) for r in documents.values()]
        require(all(texts), "empty document")
        return {hashlib.sha256(t.encode()).hexdigest() for t in texts}
    train_hashes, val_hashes = document_hashes(train), document_hashes(val)
    require(not (train.keys() & val.keys()), "train/validation document ID overlap")
    require(not (train_hashes & val_hashes), "train/validation normalized full-document overlap")
    case_fields = {"id", "document_id", "answers"}
    if mode == "candidate_ranking":
        case_fields.add("candidates")
    cases = rows(paths["cases"], case_fields)
    for case in cases.values():
        require(isinstance(case["document_id"], str) and case["document_id"] in val,
                "case outside validation documents")
        require(isinstance(case["answers"], list) and bool(case["answers"]) and
                all(canonical(a) for a in case["answers"]), "invalid answer key")
        if mode == "candidate_ranking":
            candidates = case["candidates"]
            require(isinstance(candidates, list) and len(candidates) >= 2 and
                    len({canonical(c) for c in candidates}) == len(candidates) and
                    all(canonical(c) for c in candidates), "invalid candidate list")
            require(set(map(canonical, case["answers"])) <= set(map(canonical, candidates)),
                    "answer not in candidate list")
    n_docs = len({hashlib.sha256(canonical(val[c["document_id"]]["text"]).encode()).hexdigest()
                  for c in cases.values()})
    require(len(cases) >= plan["min_cases"] and n_docs >= plan["min_documents"],
            "frozen panel too small")
    return cases, {"input_sha256": hashes, "train_documents": len(train),
                   "validation_documents": len(val), "evaluated_unique_documents": n_docs,
                   "exact_document_overlap": 0}


def score(plan, cases, predictions_path):
    mode = plan["mode"]
    field = "generated_text" if mode == "generation" else "chosen_candidate"
    predictions = rows(predictions_path, {"id", "mode", field})
    require(predictions.keys() == cases.keys(), "prediction coverage mismatch")
    correct = 0
    for key, row in predictions.items():
        require(row["mode"] == mode, "evaluation mode mismatch")
        text = canonical(row[field])
        case = cases[key]
        if mode == "candidate_ranking":
            require(text in set(map(canonical, case["candidates"])), "choice outside candidates")
        correct += text in set(map(canonical, case["answers"]))
    return {"metric": "generation_exact_match" if mode == "generation" else "candidate_accuracy",
            "mode": mode, "correct": correct, "total": len(cases),
            "accuracy": correct / len(cases), "prediction_sha256": digest(predictions_path)}


def execute(plan_name, argv):
    require(bool(argv), "missing experiment command")
    root = Path.cwd()
    output = Path(os.environ["TRAINLAB_OUTPUT_DIR"]).resolve()
    config = read_json(output.parent / "experiment.json")
    record = read_json(output.parent / "run.json")
    plan_path = contained_file(root, plan_name)
    require(digest(plan_path) == record["inputs"].get(plan_name), "plan is not pinned by TrainLab")
    plan = read_json(plan_path)
    cases, before = prepare(root, plan, record["inputs"])
    for key in ("predictions", "report"):
        require(plan[key] in config["artifacts"] and plan[key] not in ("metrics.json",),
                "prediction/report must be distinct declared artifacts")
    require(plan["predictions"] != plan["report"], "prediction/report path collision")
    metric = "generation_exact_match" if plan["mode"] == "generation" else "candidate_accuracy"
    require(metric in config["metrics"] and config["metrics"][metric] == "max",
            "mode-specific metric required")
    env = dict(os.environ, TRAINLAB_EVIDENCE_CHECKPOINT=str(
        contained_file(root, plan["checkpoint"]["file"])))
    result = subprocess.run(argv, env=env, check=False)
    if result.returncode:
        return result.returncode if result.returncode > 0 else 1
    require(digest(plan_path) == record["inputs"][plan_name], "plan changed during execution")
    after_cases, after = prepare(root, plan, record["inputs"])
    require(before == after and cases == after_cases, "evidence inputs changed during execution")
    rescored = score(plan, cases, contained_file(output, plan["predictions"]))
    metrics = read_json(contained_file(output, "metrics.json"))
    require(type(metrics.get(metric)) in (int, float) and
            math.isclose(metrics[metric], rescored["accuracy"], rel_tol=0, abs_tol=1e-12),
            "reported metric differs from recomputed score")
    passed = rescored["accuracy"] >= plan["min_accuracy"]
    # TrainLab validates artifact names as relative; require the report's parent to exist.
    target = output / plan["report"]
    require(target.parent.resolve().is_relative_to(output) and not target.exists()
            and not target.is_symlink(), "unsafe or preexisting report target")
    write_json(target, {"schema": "trainlab.language-evidence-report.v1",
                        "status": "RESCORED_THRESHOLD_MET" if passed else "RESCORED_THRESHOLD_MISSED",
                        "plan_sha256": digest(plan_path), **before, **rescored,
                        "checkpoint_loaded_attested": False,
                        "generation_execution_attested": False,
                        "scientific_qualification": "NOT_QUALIFIED"})
    require(passed, "language evidence accuracy threshold missed")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    argv = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        return execute(args.plan, argv)
    except (LabError, OSError, ValueError, TypeError, KeyError) as exc:
        # Do not emit private documents or answer text.
        print("Language evidence blocked:", type(exc).__name__,
              str(exc) if isinstance(exc, LabError) else "invalid or missing evidence")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
