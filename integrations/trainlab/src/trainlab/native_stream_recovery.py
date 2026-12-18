"""Read-only admission audit for a native-stream optimizer-boundary checkpoint.

Uses the pinned TrainLab restore implementation, never executes an optimizer
update, and never infers the status of a previous process from a checkpoint.
The caller supplies a fresh model/optimizer and the original ordered windows.
"""
from __future__ import annotations

import hashlib
import math
import random
import re

import torch

from .native_stream_training import file_hash, restore_training


def _exact_finite(actual, expected):
    if type(actual) != type(expected):
        return False
    if isinstance(actual, torch.Tensor):
        return (actual.dtype == expected.dtype and actual.shape == expected.shape
                and torch.equal(actual.detach().cpu(), expected.detach().cpu())
                and (not (actual.is_floating_point() or actual.is_complex())
                     or bool(torch.isfinite(actual).all())))
    if isinstance(actual, dict):
        return (actual.keys() == expected.keys()
                and all(_exact_finite(actual[k], expected[k]) for k in actual))
    if isinstance(actual, (tuple, list)):
        return (len(actual) == len(expected)
                and all(_exact_finite(a, b) for a, b in zip(actual, expected)))
    return actual == expected


def audit_training_boundary(model, optimizer, windows, *, path, expected_sha256, identity):
    """Strict restore, exact restored model/optimizer/RNG, full-window tape prefix.

    This mutates the caller's fresh model/optimizer/RNG via restoration only.
    It rejects partially consumed windows: the existing fit API requires
    complete window hashes for a resumable prefix. It does not assert that an
    old process is inactive, qualify quality, or compare different runtimes.
    """
    if not isinstance(expected_sha256, str) or not re.fullmatch("[0-9a-f]{64}", expected_sha256):
        raise ValueError("invalid checkpoint digest")
    snap = restore_training(model, optimizer, path, expected_sha256, identity)
    steps, targets = snap["step"], snap["targets"]
    if type(steps) is not int or steps < 0 or type(targets) is not int or targets < 0:
        raise ValueError("invalid checkpoint counters")
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in snap["losses"]):
        raise ValueError("nonfinite checkpoint loss")
    if not _exact_finite(model.state_dict(), snap["model"]):
        raise ValueError("restored model mismatch or nonfinite tensor")
    if not _exact_finite(optimizer.state_dict(), snap["optimizer"]):
        raise ValueError("restored optimizer mismatch or nonfinite tensor")
    if not torch.equal(torch.random.get_rng_state(), snap["cpu_rng"]) or random.getstate() != snap["python_rng"]:
        raise ValueError("restored RNG mismatch")
    if snap["cuda_rng"] and not _exact_finite(torch.cuda.get_rng_state_all(), snap["cuda_rng"]):
        raise ValueError("restored CUDA RNG mismatch")
    iterator = iter(windows)
    replayed = 0
    for i in range(steps):
        raw = next(iterator, None)
        if not isinstance(raw, bytes) or len(raw) < 2:
            raise ValueError("missing or invalid original replay window")
        if hashlib.sha256(raw).hexdigest() != snap["tape_hashes"][i]:
            raise ValueError("ordered tape prefix mismatch or partial window")
        replayed += len(raw) - 1
    if replayed != targets:
        raise ValueError("checkpoint target count mismatch")
    next_window = next(iterator, None)
    if next_window is not None and (not isinstance(next_window, bytes) or len(next_window) < 2):
        raise ValueError("invalid next replay window")
    if file_hash(path) != expected_sha256:
        raise ValueError("checkpoint changed during audit")
    return {
        "schema": "trainlab.native-stream-recovery-audit.v1",
        "checkpoint_sha256": expected_sha256, "optimizer_updates": steps,
        "training_targets": targets, "verified_full_windows": steps,
        "restored_weights_exact": True, "restored_optimizer_exact": True,
        "restored_rng_exact": True, "checkpoint_unchanged": True,
        "next_window_targets": 0 if next_window is None else len(next_window)-1,
        "next_window_sha256": None if next_window is None else hashlib.sha256(next_window).hexdigest(),
        "optimization_updates_performed": 0,
        "prior_process_status": "NOT_ATTESTED",
        "qualification": "ENGINEERING_ONLY",
    }
