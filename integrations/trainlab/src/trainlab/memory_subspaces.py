"""Bounded CPU analysis and donor patches in conditional retention subspaces."""

from __future__ import annotations

import hashlib
import json
import math

MAX_SLOTS = 256
MAX_FEATURES = 4096
MAX_WORK = 100_000_000
ORTHOGONAL_TOLERANCE = 1e-10
PATCH_TOLERANCE = 1e-8


def _number(x):
    return (type(x) in (int, float) and abs(x) <= 1e100
            and math.isfinite(x) and (type(x) is not int or abs(x) <= 2**53))


def _matrix(values, n=None, width=None):
    import torch

    if (not isinstance(values, list) or not 1 <= len(values) <= MAX_SLOTS
            or (n is not None and len(values) != n)
            or not isinstance(values[0], list)
            or not 1 <= len(values[0]) <= MAX_FEATURES
            or (width is not None and len(values[0]) != width)):
        raise ValueError("invalid slot-by-feature matrix shape")
    if any(not isinstance(row, list) or len(row) != len(values[0])
           or not all(_number(v) for v in row) for row in values):
        raise ValueError("rectangular finite FP64-compatible matrix required")
    return torch.tensor(values, dtype=torch.float64, device="cpu")


def _basis(singular_values, right_vectors, threshold, margin, features):
    import torch

    if (not isinstance(singular_values, list) or not 1 <= len(singular_values) <= MAX_SLOTS
            or any(not _number(v) or v < 0 for v in singular_values)
            or any(a < b for a, b in zip(singular_values, singular_values[1:]))):
        raise ValueError("nonnegative descending singular values required")
    if not _number(threshold) or threshold < 0 or not _number(margin) or margin <= 0:
        raise ValueError("nonnegative threshold and positive ambiguity margin required")
    n = len(singular_values)
    if n * n * (n + 4 * features) > MAX_WORK:
        raise ValueError("subspace work budget exceeded")
    v = _matrix(right_vectors, n=n, width=n)
    if not torch.allclose(v @ v.T, torch.eye(n, dtype=torch.float64),
                          atol=ORTHOGONAL_TOLERANCE, rtol=0):
        raise ValueError("right singular vectors must form an orthonormal row basis")
    if not _number(threshold + margin):
        raise ValueError("invalid threshold boundary")
    s = torch.tensor(singular_values, dtype=torch.float64)
    # Use a boundary band rather than split a numerically tied singular subspace.
    # Adjacent near-degenerate directions must stay together.
    bands = {"stable": [], "boundary": [], "vulnerable": []}
    start = 0
    while start < n:
        end = start + 1
        while end < n and singular_values[end - 1] - singular_values[end] <= margin:
            end += 1
        if singular_values[end - 1] > threshold + margin:
            band = "stable"
        elif singular_values[start] < threshold - margin:
            band = "vulnerable"
        else:
            band = "boundary"
        bands[band].extend(range(start, end))
        start = end
    return s, v, bands


def _norm(x):
    import torch

    scale = x.abs().max().item()
    return scale * torch.linalg.vector_norm(x / scale).item() if scale else 0.0


def _ratio(numerator, denominator):
    if not denominator:
        return None
    ratio = numerator / denominator
    return None if numerator > 0 and ratio == 0 else ratio


def _digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()).hexdigest()


def inspect_subspaces(contrast, *, singular_values, right_vectors, threshold, margin=1e-10):
    """Measure initial and surviving L2 magnitude in declared spectral bands.

    The basis rows are right singular vectors of one fixed transition operator.
    Threshold and ambiguity margin must be chosen before evaluating outcomes.
    No semantic information, causal use or exact erasure is inferred.
    """
    import torch

    x = _matrix(contrast, n=len(singular_values) if isinstance(singular_values, list) else 0)
    s, v, bands = _basis(singular_values, right_vectors, threshold, margin, x.shape[1])
    scale = x.abs().max().item()
    normalized = x / scale if scale else x
    if torch.any((x != 0) & (normalized == 0)).item():
        raise ValueError("contrast normalization loses nonzero components")
    coordinates = v @ normalized
    denominator = _norm(normalized)
    weighted = s[:, None] * coordinates
    lost = (s[:, None] != 0) & (coordinates != 0) & (weighted == 0)
    reports = []
    for name, indices in bands.items():
        initial = _norm(coordinates[indices]) if indices else 0.0
        propagated = _norm(weighted[indices]) if indices else 0.0
        lost_mass = bool(lost[indices].any().item()) if indices else False
        reports.append({
            "band": name, "direction_indices": indices,
            "initial_l2_fraction": _ratio(initial, denominator),
            "conditional_gain": None if lost_mass else _ratio(propagated, denominator),
            "within_band_gain": None if lost_mass else _ratio(propagated, initial),
            "weighted_component_underflow": lost_mass,
        })
    reconstruction_error = _norm(v.T @ coordinates - normalized)
    return {
        "schema": "trainlab.memory-subspace-inspection.v1",
        "status": "TESTED" if denominator and not lost.any().item() else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([contrast, singular_values, right_vectors, threshold, margin]),
        "torch_version": str(torch.__version__),
        "threshold": threshold, "margin": margin, "bands": reports,
        "total_conditional_gain": (
            None if lost.any().item() else _ratio(_norm(weighted), denominator)
        ),
        "relative_reconstruction_error": _ratio(reconstruction_error, denominator),
        "scope": "Numerical slot-space projection of a caller-declared contrast, not semantics.",
    }


def patch_subspace(recipient, donor, *, singular_values, right_vectors, threshold,
                   band, margin=1e-10):
    """Return a new FP64 bank with a selected donor-minus-recipient projection.

    No model is mutated. Cast/device conversion and native state insertion
    require a separate fidelity check. Empty or zero projections are not
    causal interventions; excessive rounding loss withholds the patched bank.
    """
    import torch

    x = _matrix(recipient)
    y = _matrix(donor, n=x.shape[0], width=x.shape[1])
    _, v, bands = _basis(singular_values, right_vectors, threshold, margin, x.shape[1])
    if v.shape[0] != x.shape[0] or band not in ("stable", "vulnerable"):
        raise ValueError("compatible bank and stable or vulnerable band required")
    indices = bands[band]
    delta = y - x
    scale = delta.abs().max().item()
    normalized = delta / scale if scale else delta
    if torch.any((delta != 0) & (normalized == 0)).item():
        raise ValueError("contrast normalization loses nonzero components")
    projection = v[indices].T @ (v[indices] @ normalized) if indices else torch.zeros_like(x)
    intended = projection * scale
    patch = x + intended
    actual = patch - x
    # Compare in normalized coordinates, without declaring tiny rounded
    # changes exact. Reject any lost nonzero projection on rescaling.
    rescale_loss = torch.any((projection != 0) & (intended == 0)).item()
    error = _ratio(_norm(actual - intended), _norm(intended))
    applicable = bool(indices) and _norm(intended) > 0
    valid = applicable and not rescale_loss and error is not None and error <= PATCH_TOLERANCE
    return {
        "schema": "trainlab.memory-subspace-patch.v1",
        "status": "TESTED" if valid else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([
            recipient, donor, singular_values, right_vectors, threshold, band, margin,
        ]),
        "torch_version": str(torch.__version__),
        "band": band, "direction_indices": indices,
        "patched_bank": patch.tolist() if valid else None,
        "intended_l2": _norm(intended), "realized_l2": _norm(actual),
        "relative_patch_error": error, "projection_rescale_loss": bool(rescale_loss),
        "scope": "FP64 patch only; native casting, insertion and behavioral effect unverified.",
    }
