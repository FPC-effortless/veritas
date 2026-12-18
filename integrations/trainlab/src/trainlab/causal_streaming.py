"""Native carried-state diagnostics under the existing TrainLab Workbench.

Trusted adapters expose real state, not claimed byte counts. No training,
scientific qualification, device-speed claim, or external checkpoint loading.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass

from .research_diagnostics import Diagnostic

_MAX_VALUES = 4_000_000
_MAX_STATE_BYTES = 512 * 1024 * 1024
_MAX_NODES = 100_000


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def state_manifest(state):
    """Hash actual typed tree and count deduplicated dense Torch storages.

    Scalars are hashed, but Python/allocator overhead is not tensor storage.
    No raw state, identities or tensor bytes are returned. Unsupported objects,
    alias cycles, sparse/meta tensors and unbounded trees fail closed.
    """
    digest = hashlib.sha256()
    storages = {}
    ancestors = set()
    nodes = 0
    value_bytes = 0

    def emit(value):
        digest.update(json.dumps(value, ensure_ascii=True, allow_nan=False,
                                 separators=(",", ":")).encode() + b"\n")

    def walk(value):
        nonlocal nodes, value_bytes
        nodes += 1
        _require(nodes <= _MAX_NODES, "state traversal node budget")
        if type(value) in (dict, tuple, list):
            _require(id(value) not in ancestors, "cyclic state")
            ancestors.add(id(value))
            if type(value) is dict:
                _require(all(type(k) is str for k in value), "state keys must be strings")
                emit(["dict", len(value)])
                for key in sorted(value):
                    _require(len(key) <= 1024, "oversized state key")
                    emit(["key", key])
                    walk(value[key])
            else:
                emit([type(value).__name__, len(value)])
                for item in value:
                    walk(item)
            ancestors.remove(id(value))
        elif value is None or type(value) in (bool, int, float, str):
            _require(not isinstance(value, str) or len(value) <= 1024, "oversized scalar")
            _require(type(value) is not float or math.isfinite(value), "nonfinite state scalar")
            emit([type(value).__name__, value])
        elif type(value).__module__.startswith("torch"):
            import torch
            _require(isinstance(value, torch.Tensor) and value.layout == torch.strided
                     and not value.is_quantized and value.device.type != "meta",
                     "unsupported tensor state")
            storage = value.untyped_storage()
            nbytes = storage.nbytes()
            if nbytes:
                storages[(str(value.device), storage.data_ptr(), nbytes)] = nbytes
            logical = value.numel() * value.element_size()
            value_bytes += logical
            _require(value_bytes <= _MAX_STATE_BYTES and
                     sum(storages.values()) <= _MAX_STATE_BYTES, "state exceeds audit limit")
            data = value.detach().to("cpu").contiguous().reshape(-1).view(torch.uint8)
            emit(["tensor", str(value.dtype), list(value.shape), list(value.stride()),
                  value.storage_offset(), str(value.device),
                  hashlib.sha256(data.numpy().tobytes()).hexdigest()])
        else:
            raise ValueError("unsupported state leaf")

    walk(state)
    return {"sha256": digest.hexdigest(), "tensor_storage_bytes": sum(storages.values()),
            "logical_tensor_bytes": value_bytes, "tree_nodes": nodes}


def _logits(value, rows):
    if type(value).__module__.startswith("torch"):
        import torch
        _require(isinstance(value, torch.Tensor) and value.ndim == 2
                 and value.is_floating_point() and value.shape[0] == rows
                 and value.numel() <= _MAX_VALUES, "invalid native logits")
        value = value.detach().to("cpu", dtype=torch.float64).tolist()
    _require(type(value) is list and len(value) == rows and rows > 0,
             "logits must contain one row per input token")
    width = len(value[0])
    _require(0 < width and width * rows <= _MAX_VALUES, "logit work budget")
    flat = []
    for row in value:
        _require(type(row) is list and len(row) == width and
                 all(type(x) in (int, float) and math.isfinite(x) for x in row),
                 "malformed or nonfinite logits")
        flat.extend(float(x) for x in row)
    return width, flat


@dataclass(frozen=True)
class StreamPlan:
    tokens: tuple
    partitions: tuple
    cutoff: int
    replacement_token: int
    cap_tensor_bytes: int
    atol: float = 0.0
    rtol: float = 0.0

    def __post_init__(self):
        n = len(self.tokens)
        _require(2 <= n <= 4096 and
                 all(type(t) is int and t >= 0 for t in self.tokens), "invalid token panel")
        _require(0 < self.cutoff < n and type(self.replacement_token) is int
                 and self.replacement_token >= 0
                 and self.replacement_token != self.tokens[self.cutoff],
                 "invalid causal intervention")
        _require(1 <= len(self.partitions) <= 8 and
                 all(1 <= len(p) <= 128 and sum(p) == n and
                     all(type(v) is int and v > 0 for v in p) for p in self.partitions),
                 "partitions must exactly cover the panel")
        _require(type(self.cap_tensor_bytes) is int and 0 < self.cap_tensor_bytes <= _MAX_STATE_BYTES
                 and all(type(x) in (float, int) and math.isfinite(x) and x >= 0
                         for x in (self.atol, self.rtol)), "invalid bounds or tolerance")


def stream_diagnostics(plan):
    """Return five declared checks. Use with Workbench; model callbacks are trusted.

    stream_initial() -> actual inspectable carry tree
    stream_advance(list[int], carry) -> (time-by-vocab logits, actual carry tree)
    stream_reference(list[int]) -> full-prefix logits (independent implementation)
    stream_save(carry) -> bytes; stream_load(bytes) -> actual carry tree
    stream_weights() -> actual inspectable weight/state tree
    """
    def compare(a, b, rows):
        wa, va = _logits(a, rows)
        wb, vb = _logits(b, rows)
        _require(wa == wb, "vocabulary shape mismatch")
        delta = max(abs(x-y) for x,y in zip(va, vb))
        _require(math.isfinite(delta), "nonfinite logit difference")
        return all(abs(x-y) <= plan.atol + plan.rtol*max(abs(x), abs(y))
                   for x,y in zip(va, vb)), delta

    def result(ok, summary, **metrics):
        return {"status": "TESTED" if ok else "FAILED", "summary": summary,
                "metrics": metrics}

    def initial(ctx):
        return ctx.invoke("stream_initial", phase="setup")

    def advance(ctx, tokens, carry):
        value = ctx.invoke("stream_advance", list(tokens), carry, phase="decode")
        _require(type(value) is tuple and len(value) == 2, "stream result contract")
        logits, state = value
        width, flat = _logits(logits, len(tokens))
        return [flat[i:i+width] for i in range(0, len(flat), width)], state

    def execute(ctx, tokens, partition):
        carry = initial(ctx)
        output, end, maximum = [], 0, state_manifest(carry)["tensor_storage_bytes"]
        for size in partition:
            logits, carry = advance(ctx, tokens[end:end+size], carry)
            end += size
            output.extend(logits)
            _require(len(output)*len(output[0]) <= _MAX_VALUES, "aggregate logit work budget")
            maximum = max(maximum, state_manifest(carry)["tensor_storage_bytes"])
        return output, carry, maximum

    def partition(ctx):
        raw = ctx.invoke("stream_reference", list(plan.tokens), phase="encode")
        width, values = _logits(raw, len(plan.tokens))
        reference = [values[i:i+width] for i in range(0, len(values), width)]
        max_delta, mismatches = 0.0, 0
        for sizes in plan.partitions:
            y, _, _ = execute(ctx, plan.tokens, sizes)
            ok, error = compare(reference, y, len(plan.tokens))
            max_delta = max(max_delta, error)
            mismatches += int(not ok)
        return result(mismatches == 0, "Compared declared full reference with all chunk partitions.",
                      partitions=len(plan.partitions), failed_partitions=mismatches,
                      max_abs_logit_difference=max_delta)

    def causality(ctx):
        edited = list(plan.tokens)
        edited[plan.cutoff] = plan.replacement_token
        a, _, _ = execute(ctx, plan.tokens, plan.partitions[0])
        b, _, _ = execute(ctx, edited, plan.partitions[0])
        ok, delta = compare(a[:plan.cutoff], b[:plan.cutoff], plan.cutoff)
        return result(ok, "Future-token edit must not alter preceding logits.",
                      preceding_tokens=plan.cutoff, max_abs_logit_difference=delta)

    def restore(ctx):
        _, source = advance(ctx, plan.tokens[:plan.cutoff], initial(ctx))
        expected = state_manifest(source)
        payload = ctx.invoke("stream_save", source, phase="persist")
        _require(type(payload) is bytes and 0 < len(payload) <= _MAX_STATE_BYTES,
                 "snapshot must be bounded immutable bytes")
        peer = ctx.invoke("stream_load", payload, phase="load")
        peer_pre = state_manifest(peer)
        source_logits, source_after = advance(ctx, plan.tokens[plan.cutoff:], source)
        peer_unmodified = state_manifest(peer) == peer_pre
        peer_logits, peer_after = advance(ctx, plan.tokens[plan.cutoff:], peer)
        ok, delta = compare(source_logits, peer_logits, len(plan.tokens)-plan.cutoff)
        restored = (peer_pre == expected and peer_unmodified and
                    state_manifest(source_after) == state_manifest(peer_after))
        return result(ok and restored, "Snapshot/restore, peer isolation and continuation.",
                      snapshot_bytes=len(payload), state_match=int(restored),
                      max_abs_logit_difference=delta)

    def budget(ctx):
        largest = 0
        for sizes in plan.partitions:
            _, _, size = execute(ctx, plan.tokens, sizes)
            largest = max(largest, size)
        return result(largest <= plan.cap_tensor_bytes,
                      "Actual unique tensor storage sampled at declared chunk boundaries.",
                      max_tensor_storage_bytes=largest, cap_tensor_storage_bytes=plan.cap_tensor_bytes)

    def immutable(ctx):
        before = state_manifest(ctx.invoke("stream_weights", phase="load"))
        execute(ctx, plan.tokens, plan.partitions[0])
        after = state_manifest(ctx.invoke("stream_weights", phase="verify"))
        return result(before == after, "Evaluation must not mutate declared model tensors.",
                      exact_weight_state_match=int(before == after))

    base = ("stream_initial", "stream_advance")
    return [
        Diagnostic("stream_partition_parity", "1", base+("stream_reference",), partition,
                   "Independent full-prefix reference versus declared chunked streaming."),
        Diagnostic("stream_prefix_causality", "1", base, causality,
                   "Prefix logit equality under a single future-token edit."),
        Diagnostic("stream_restore_isolation", "1", base+("stream_save","stream_load"), restore,
                   "Actual serialized carry, exact state identity, isolated peer and continuation."),
        Diagnostic("stream_tensor_budget", "1", base, budget,
                   "Deduplicated carried tensor storage at supplied boundaries; not total memory."),
        Diagnostic("stream_weight_immutability", "1", base+("stream_weights",), immutable,
                   "Exact declared evaluation weight/state identity before and after a stream."),
    ]
