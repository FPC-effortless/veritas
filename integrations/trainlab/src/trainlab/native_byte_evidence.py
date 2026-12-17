"""TrainLab native greedy byte-model evidence (trusted CPU code; not a sandbox)."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

from .language_evidence import canonical, prepare, require, rows, score
from .runner import LabError, contained_file, digest, read_json, write_json

MAX_SHINGLES = 1_000_000


def shingle_overlap(train, validation, width=32):
    """Detect exact normalized contiguous word spans, not semantic similarity."""
    require(type(width) is int and 8 <= width <= 128, "invalid shingle width")
    index = set()
    scanned = 0
    def shingles(text):
        words = canonical(text).casefold().split()
        for i in range(max(0, len(words) - width + 1)):
            yield hashlib.sha256(" ".join(words[i:i + width]).encode()).digest()
    for row in train.values():
        for h in shingles(row["text"]):
            scanned += 1
            require(scanned <= MAX_SHINGLES, "shingle audit budget exceeded")
            index.add(h)
    overlap = 0
    affected = 0
    for row in validation.values():
        hits = 0
        for h in shingles(row["text"]):
            scanned += 1
            require(scanned <= MAX_SHINGLES, "shingle audit budget exceeded")
            hits += h in index
        overlap += hits
        affected += bool(hits)
    return {"width_words": width, "scanned_windows": scanned,
            "matching_validation_windows": overlap,
            "affected_validation_documents": affected}


def tensor_identity(state):
    """Canonical identity for dense CPU tensor state, including names/shapes/dtypes."""
    h = hashlib.sha256()
    for name, tensor in sorted(state.items()):
        require(tensor.layout.__str__() == "torch.strided" and not tensor.is_quantized,
                "unsupported state tensor layout")
        t = tensor.detach().cpu().contiguous()
        header = json.dumps([name, str(t.dtype), list(t.shape)], separators=(",", ":")).encode()
        raw = t.reshape(-1).view(__import__("torch").uint8).numpy().tobytes()
        h.update(len(header).to_bytes(8, "big") + header)
        h.update(len(raw).to_bytes(8, "big") + raw)
    return h.hexdigest()


def greedy_bytes(model, prompt, max_new, stop_byte=None):
    import torch
    require(isinstance(prompt, str) and bool(prompt), "empty native prompt")
    ids = list(prompt.encode("utf-8"))
    require(len(ids) <= 8192, "native prompt exceeds byte limit")
    require(type(max_new) is int and 1 <= max_new <= 64, "invalid generation length")
    require(stop_byte is None or (type(stop_byte) is int and 0 <= stop_byte <= 255),
            "invalid stop byte")
    generated, steps = [], []
    with torch.inference_mode():
        for _ in range(max_new):
            logits = model(torch.tensor([ids + generated], dtype=torch.long))
            require(isinstance(logits, torch.Tensor) and
                    tuple(logits.shape) == (1, len(ids) + len(generated), 256),
                    "model must return [1, sequence, 256] byte logits")
            last = logits[0, -1].detach().cpu().float().contiguous()
            require(bool(torch.isfinite(last).all()), "nonfinite generation logits")
            token = int(last.argmax())
            steps.append({"token": token, "logits_sha256": hashlib.sha256(
                last.numpy().tobytes()).hexdigest()})
            if token == stop_byte:
                break
            generated.append(token)
    return bytes(generated).decode("utf-8", errors="replace"), {
        "prompt_sha256": hashlib.sha256(bytes(ids)).hexdigest(),
        "prompt_bytes": len(ids), "generated_bytes": generated, "steps": steps}


def pinned(root, pointer, inputs):
    require(isinstance(pointer, dict) and set(pointer) == {"file", "sha256"},
            "invalid native pointer")
    path = contained_file(root, pointer["file"])
    require(digest(path) == pointer["sha256"] == inputs.get(pointer["file"]),
            "native input identity mismatch")
    return path


def output_path(root, name, artifacts):
    require(isinstance(name, str) and name in artifacts and name != "metrics.json",
            "native output not declared")
    parts = name.split("/")
    require(not Path(name).is_absolute() and all(x not in ("", ".", "..") for x in parts)
            and "\\" not in name, "unsafe native output")
    target = root / name
    require(target.parent.resolve().is_relative_to(root) and target.parent.is_dir()
            and not target.exists() and not target.is_symlink(), "unsafe or existing native output")
    return target


def run(root, output, config, record, plan_name, spec_name):
    import torch
    from safetensors.torch import load_file

    inputs = record["inputs"]
    plan_path = contained_file(root, plan_name)
    spec_path = contained_file(root, spec_name)
    for name, path in ((plan_name, plan_path), (spec_name, spec_path)):
        require(digest(path) == inputs.get(name), "native plan/spec not pinned")
    plan, spec = read_json(plan_path), read_json(spec_path)
    require(isinstance(spec, dict) and set(spec) == {
        "schema", "factory", "prompts", "max_new_bytes", "stop_byte", "shingle_width",
        "trace"
    } and spec["schema"] == "trainlab.native-byte-evidence.v1", "unsupported native spec")
    require(plan["mode"] == "generation", "native byte adapter supports generation only")
    cases, before = prepare(root, plan, inputs)
    require(len(cases) <= 2048, "native CPU panel exceeds limit")
    train = rows(contained_file(root, plan["train"]["file"]), {"id", "text"})
    val = rows(contained_file(root, plan["validation"]["file"]), {"id", "text"})
    audit = shingle_overlap(train, val, spec["shingle_width"])
    require(audit["affected_validation_documents"] == 0, "partial document overlap detected")
    factory_path = pinned(root, spec["factory"], inputs)
    prompt_path = pinned(root, spec["prompts"], inputs)
    prompts = rows(prompt_path, {"id", "prompt"})
    require(prompts.keys() == cases.keys(), "native prompt coverage mismatch")
    require(config["metrics"] == {"generation_exact_match": "max"},
            "native adapter requires the exact generation metric")
    paths = [output_path(output, name, config["artifacts"]) for name in
             (plan["predictions"], plan["report"], spec["trace"])]
    require(len(set(paths)) == 3 and not (output / "metrics.json").exists(),
            "native output collision")
    pred_path, report_path, trace_path = paths
    checkpoint = contained_file(root, plan["checkpoint"]["file"])
    require(checkpoint.suffix == ".safetensors", "native adapter requires safetensors")
    # Model factory is trusted operator code. No remote loading or pickle here.
    torch.set_num_threads(1)
    torch.manual_seed(0)
    torch.use_deterministic_algorithms(True)
    module_spec = importlib.util.spec_from_file_location("_trainlab_pinned_byte_factory", factory_path)
    require(module_spec is not None and module_spec.loader is not None, "invalid model factory")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    model = module.build_model()
    require(isinstance(model, torch.nn.Module), "factory did not return a torch module")
    model.cpu().eval()
    weights = load_file(str(checkpoint), device="cpu")
    expected_state = tensor_identity(weights)
    model.load_state_dict(weights, strict=True)
    require(tensor_identity(model.state_dict()) == expected_state, "loaded state differs from checkpoint")
    del weights
    predictions = []
    traces = []
    for key, row in prompts.items():
        answer, trace = greedy_bytes(model, row["prompt"], spec["max_new_bytes"], spec["stop_byte"])
        predictions.append({"id": key, "mode": "generation", "generated_text": answer})
        traces.append({"id": key, **trace})
    require(tensor_identity(model.state_dict()) == expected_state, "model state changed during evaluation")
    # Recheck all declared input identities, not just the checkpoint.
    for name, expected in inputs.items():
        require(digest(contained_file(root, name)) == expected, "native input changed during evaluation")
    with pred_path.open("x", encoding="utf-8") as stream:
        for row in predictions:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    rescored = score(plan, cases, pred_path)
    write_json(trace_path, {"schema": "trainlab.native-byte-trace.v1", "torch": torch.__version__,
                           "python": sys.version.split()[0], "device": "cpu", "state_sha256": expected_state,
                           "factory_sha256": digest(factory_path), "prompts_sha256": digest(prompt_path),
                           "max_new_bytes": spec["max_new_bytes"], "stop_byte": spec["stop_byte"],
                           "decoding": "greedy_argmax_fp32", "cases": traces})
    passed = rescored["accuracy"] >= plan["min_accuracy"]
    write_json(report_path, {"schema": "trainlab.native-byte-report.v1", **before, **rescored,
                            "partial_overlap": audit, "state_sha256": expected_state,
                            "trace_sha256": digest(trace_path), "plan_sha256": digest(plan_path),
                            "spec_sha256": digest(spec_path),
                            "status": "NATIVE_THRESHOLD_MET" if passed else "NATIVE_THRESHOLD_MISSED",
                            "checkpoint_state_compared": True,
                            "decode_loop": "adapter_owned_greedy_byte_loop",
                            "scientific_qualification": "NOT_QUALIFIED"})
    write_json(output / "metrics.json", {"generation_exact_match": rescored["accuracy"]})
    return 0 if passed else 1


def replay(root, original_run, plan_name, spec_name):
    """Fresh CPU recomputation of recorded artifacts using original pinned inputs."""
    config = read_json(contained_file(original_run, "experiment.json"))
    record = read_json(contained_file(original_run, "run.json"))
    plan = read_json(contained_file(root, plan_name))
    spec = read_json(contained_file(root, spec_name))
    original_output = original_run / "output"
    names = [plan["predictions"], plan["report"], spec["trace"], "metrics.json"]
    require(len(set(names)) == 4, "replay artifact collision")
    original_hashes = {name: digest(contained_file(original_output, name)) for name in names}
    for name in names:
        if name in record.get("artifacts", {}):
            require(record["artifacts"][name] == original_hashes[name],
                    "original artifact differs from run record")
    for name, expected in record["inputs"].items():
        require(digest(contained_file(root, name)) == expected, "replay input identity mismatch")
    with tempfile.TemporaryDirectory(prefix="trainlab-native-replay-") as temporary:
        output = Path(temporary).resolve()
        for name in names:
            target = output / name
            require(target.resolve().is_relative_to(output), "replay output path escape")
            target.parent.mkdir(parents=True, exist_ok=True)
        exit_code = run(root, output, config, record, plan_name, spec_name)
        reproduced = {name: digest(contained_file(output, name)) for name in names}
    require(reproduced == original_hashes, "native replay artifact mismatch")
    require({name: digest(contained_file(original_output, name)) for name in names}
            == original_hashes, "original evidence changed during replay")
    return {"schema": "trainlab.native-byte-replay.v1",
            "status": "REPRODUCED_EXACT_ARTIFACT_BYTES", "artifacts": reproduced,
            "threshold_met": exit_code == 0, "scope": "same-runtime trusted CPU replay",
            "scientific_qualification": "NOT_QUALIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("spec")
    parser.add_argument("--replay-run", type=Path)
    args = parser.parse_args()
    try:
        if args.replay_run is not None:
            print(json.dumps(replay(Path.cwd(), args.replay_run.resolve(), args.plan, args.spec),
                             sort_keys=True))
            return 0
        output = Path(os.environ["TRAINLAB_OUTPUT_DIR"]).resolve()
        return run(Path.cwd(), output, read_json(output.parent / "experiment.json"),
                   read_json(output.parent / "run.json"), args.plan, args.spec)
    except (LabError, OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError) as exc:
        print("Native byte evidence blocked:", type(exc).__name__,
              str(exc) if isinstance(exc, LabError) else "invalid, unsupported or missing evidence")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
