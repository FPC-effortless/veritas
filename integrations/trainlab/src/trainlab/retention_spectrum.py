"""Conditional state-transition diagnostics for a coupled prediction-error memory."""

from __future__ import annotations

import hashlib
import json
import math

MAX_SLOTS = 256
MAX_STEPS = 8192
MAX_WORK = 100_000_000
MAX_OUTPUT = 500_000


def _row(values, width, *, write=False):
    if not isinstance(values, list) or len(values) != width:
        raise ValueError("inconsistent vector width")
    if any(type(x) not in (int, float) or abs(x) > 1e100
           or not math.isfinite(x) or (type(x) is int and abs(x) > 2**53)
           for x in values):
        raise ValueError("finite bounded values required")
    if write and (any(x < 0 or x > 1 for x in values)
                  or math.fsum(values) > 1.000001):
        raise ValueError("bounded nonnegative write coefficients required")


def retention_spectrum(alpha, *, horizons, protected_slots=None, contrasts=None):
    """Analyze fixed-coefficient delta recurrence in CPU float64.

    Each row of alpha is the actual unmasked write coefficient vector.
    p = alpha / max(sum(alpha), 1e-12), A = I - outer(mask*alpha, p).
    For two banks with identical future coefficients AND targets,
    their difference propagates as T_h @ difference, T_h = A_h ... A_1.
    This is not the full model Jacobian or a semantic retention measure.
    """
    import torch

    if (not isinstance(alpha, list) or not 1 <= len(alpha) <= MAX_STEPS
            or not isinstance(alpha[0], list) or not 1 <= len(alpha[0]) <= MAX_SLOTS):
        raise ValueError("invalid coefficient panel")
    n = len(alpha[0])
    for row in alpha:
        _row(row, n, write=True)
    if (not isinstance(horizons, list) or not horizons
            or any(type(h) is not int or not 0 <= h <= len(alpha) for h in horizons)
            or horizons != sorted(set(horizons))):
        raise ValueError("horizons must be distinct, ordered and within the panel")
    if protected_slots is None:
        protected_slots = []
    if (not isinstance(protected_slots, list)
            or any(type(i) is not int or not 0 <= i < n for i in protected_slots)
            or len(set(protected_slots)) != len(protected_slots)):
        raise ValueError("invalid protected slots")
    if contrasts is None:
        contrasts = []
    if not isinstance(contrasts, list) or len(contrasts) > 32:
        raise ValueError("invalid contrast panel")
    names, matrices = set(), {}
    contrast_width = 0
    for item in contrasts:
        if (not isinstance(item, dict) or set(item) != {"id", "difference"}
                or not isinstance(item["id"], str) or not 1 <= len(item["id"]) <= 256
                or item["id"] in names):
            raise ValueError("invalid or duplicate contrast")
        values = item["difference"]
        if (not isinstance(values, list) or len(values) != n
                or not isinstance(values[0], list) or not 1 <= len(values[0]) <= 4096):
            raise ValueError("contrast must have slot-by-feature shape")
        width = len(values[0])
        contrast_width += width
        if n * contrast_width > MAX_OUTPUT:
            raise ValueError("contrast value budget exceeded")
        for row in values:
            _row(row, width)
        names.add(item["id"])
        x = torch.tensor(values, dtype=torch.float64, device="cpu")
        scale = x.abs().max().item()
        matrices[item["id"]] = x / scale if scale else None
    work = horizons[-1] * n * n + len(horizons) * n * n * (n + contrast_width)
    if work > MAX_WORK or len(horizons) * n * n > MAX_OUTPUT:
        raise ValueError("transition or spectral budget exceeded")

    identity = torch.eye(n, dtype=torch.float64, device="cpu")
    transition = identity.clone()
    mask = torch.ones(n, dtype=torch.float64, device="cpu")
    mask[protected_slots] = 0
    reports = []
    with torch.no_grad():
        for h in range(horizons[-1] + 1):
            if h:
                a = torch.tensor(alpha[h - 1], dtype=torch.float64, device="cpu")
                p = a / max(a.sum().item(), 1e-12)
                transition = transition - torch.outer(mask * a, p @ transition)
            if h not in horizons:
                continue
            if not torch.isfinite(transition).all().item():
                raise ValueError("nonfinite conditional transition")
            # Singular values are gains of slot-space directions, not percentages
            # of semantic information. Repeated values have nonunique bases.
            _, singular, right = torch.linalg.svd(transition, full_matrices=False)
            if not torch.isfinite(singular).all().item():
                raise ValueError("nonfinite transition spectrum")
            gains = []
            for name, x in matrices.items():
                gain = None
                underflow = False
                if x is not None:
                    # Scale the propagated result before taking the norm to
                    # avoid mistaking subnormal components for exact zeros.
                    y = transition @ x
                    scale = y.abs().max().item()
                    gain = (scale * (torch.linalg.vector_norm(y / scale)
                                     / torch.linalg.vector_norm(x)).item()
                            if scale else 0.0)
                    if not math.isfinite(gain):
                        raise ValueError("nonfinite contrast gain")
                    underflow = scale > 0 and gain == 0.0
                gains.append({
                    "id": name, "conditional_l2_gain": None if underflow else gain,
                    "gain_underflow": underflow,
                })
            reports.append({
                "horizon": h,
                "singular_values": singular.tolist(),
                "right_singular_vectors_by_row": right.tolist(),
                "min_gain": singular[-1].item(),
                "max_gain": singular[0].item(),
                "protected_identity_rows": all(
                    torch.equal(transition[i], identity[i]) for i in protected_slots
                ) if protected_slots else None,
                "contrasts": gains,
            })
    payload = [alpha, horizons, protected_slots, contrasts]
    return {
        "schema": "trainlab.conditional-retention-spectrum.v1",
        "status": "TESTED",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": hashlib.sha256(json.dumps(
            payload, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()).hexdigest(),
        "torch_version": str(torch.__version__),
        "slots": n,
        "steps_observed": len(alpha),
        "steps_analyzed": horizons[-1],
        "planned_work": work,
        "reports": reports,
        "scope": (
            "Fixed coefficients and targets; FP64 numerical gains, not proof of "
            "exact erasure, semantic retention, or endogenous model dynamics."
        ),
    }
