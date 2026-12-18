"""Native causal streaming optimization with optimizer-boundary replay.

Carry has a differentiable lifetime within an update; separate source windows
start from empty state. The checkpoint is never taken mid-autograd graph.
"""
from __future__ import annotations

import hashlib
import os
import random
import tempfile
from pathlib import Path

import torch
from torch.nn import functional as F


def file_hash(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def stream_nll(model, raw: bytes, chunk: int, device):
    if len(raw) < 2 or chunk < 1:
        raise ValueError("need at least one target and a positive chunk")
    tokens = torch.tensor(list(raw), dtype=torch.long, device=device)
    carry, losses = model.initial(), []
    for i in range(0, len(raw)-1, chunk):
        j = min(i + chunk, len(raw)-1)
        logits, carry = model(tokens[i:j], carry)
        if logits.shape != (j-i, 256):
            raise ValueError("native byte-logits shape mismatch")
        losses.append(F.cross_entropy(logits.float(), tokens[i+1:j+1], reduction="sum"))
    return torch.stack(losses).sum(), carry


def atomic_save(payload, path):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".trainlab-")
    try:
        with os.fdopen(fd, "wb") as f:
            torch.save(payload, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return file_hash(path)


def training_snapshot(model, optimizer, identity, steps, targets, losses, tape_hashes):
    return {"schema":"trainlab.native-stream-training.v1","identity":identity,
            "model":model.state_dict(),"optimizer":optimizer.state_dict(),
            "step":steps,"targets":targets,"losses":list(losses),"tape_hashes":list(tape_hashes),
            "cpu_rng":torch.random.get_rng_state(),"python_rng":random.getstate(),
            "cuda_rng":torch.cuda.get_rng_state_all() if next(model.parameters()).is_cuda else []}


def restore_training(model, optimizer, path, expected_sha256, identity):
    if file_hash(path) != expected_sha256:
        raise ValueError("checkpoint SHA-256 mismatch")
    snapshot = torch.load(path, weights_only=True, map_location="cpu", mmap=True)
    if snapshot["schema"] != "trainlab.native-stream-training.v1" or snapshot["identity"] != identity:
        raise ValueError("checkpoint recipe identity mismatch")
    if snapshot["step"] != len(snapshot["losses"]) or snapshot["step"] != len(snapshot["tape_hashes"]):
        raise ValueError("checkpoint step/log length mismatch")
    model.load_state_dict(snapshot["model"], strict=True)
    optimizer.load_state_dict(snapshot["optimizer"])
    # Preserve all tensor state; the CPU scalar step tensor is allowed on CUDA.
    torch.random.set_rng_state(snapshot["cpu_rng"])
    random.setstate(snapshot["python_rng"])
    if snapshot["cuda_rng"]:
        torch.cuda.set_rng_state_all(snapshot["cuda_rng"])
    return snapshot


def fit(model, optimizer, windows, *, max_steps, chunk, device,
        previous=None, max_targets=None):
    if max_steps < 1 or max_targets is not None and max_targets < 1:
        raise ValueError("require a positive budget")
    prev = previous or {"step":0,"targets":0,"losses":[],"tape_hashes":[]}
    start = prev["step"]
    targets, replayed = prev["targets"], 0
    losses, hashes = list(prev["losses"]), list(prev["tape_hashes"])
    model.train()
    for i, raw in enumerate(windows):
        if i < start:
            if hashlib.sha256(raw).hexdigest() != hashes[i]:
                raise ValueError("training tape prefix mismatch")
            replayed += len(raw)-1
            continue
        if replayed != prev["targets"]:
            raise ValueError("checkpoint target count mismatch")
        if len(losses) >= max_steps or max_targets is not None and targets >= max_targets:
            break
        if max_targets is not None:
            raw = raw[:max_targets-targets+1]
        n = len(raw)-1
        optimizer.zero_grad(set_to_none=True)
        nll, carry = stream_nll(model, raw, chunk, device)
        loss = nll/n
        if not bool(torch.isfinite(loss)):
            raise FloatingPointError("nonfinite loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
        optimizer.step()
        losses.append(float(loss.detach()))
        hashes.append(hashlib.sha256(raw).hexdigest())
        targets += n
        del carry, nll, loss
    if len(losses) <= start or replayed != prev["targets"]:
        raise ValueError("tape exhausted or budget admits no new steps")
    return len(losses), targets, losses, hashes
