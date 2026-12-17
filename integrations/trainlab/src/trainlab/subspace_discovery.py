"""Train-only discriminative subspaces and rank/norm-matched intervention controls."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter

MAX_VALUES = 2_000_000
MAX_WORK = 100_000_000
MAX_WIDTH = 1024
MAX_ROWS = 2048
TOL = 1e-8


def _digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()).hexdigest()


def _number(value):
    return (type(value) in (int, float) and abs(value) <= 1e100
            and math.isfinite(value) and (type(value) is not int or abs(value) <= 2**53))


def _matrix(rows, *, width=None):
    import torch

    if (type(rows) is not list or not 1 <= len(rows) <= MAX_ROWS
            or type(rows[0]) is not list or not 1 <= len(rows[0]) <= MAX_WIDTH
            or (width is not None and len(rows[0]) != width)
            or len(rows) * len(rows[0]) > MAX_VALUES):
        raise ValueError("invalid or oversized feature matrix")
    if any(type(r) is not list or len(r) != len(rows[0])
           or not all(_number(v) for v in r) for r in rows):
        raise ValueError("finite rectangular FP64-compatible matrix required")
    return torch.tensor(rows, dtype=torch.float64, device="cpu")


def _seed(seed):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("seed must be an unsigned 32-bit integer")


def _norm(x):
    import torch

    scale = x.abs().max().item()
    return scale * torch.linalg.vector_norm(x / scale).item() if scale else 0.0


def _random_basis(width, rank, seed):
    import torch

    generator = torch.Generator(device="cpu").manual_seed(seed)
    matrix = torch.randn(width, rank, dtype=torch.float64, generator=generator, device="cpu")
    return torch.linalg.qr(matrix, mode="reduced").Q.T


def discover_subspace(train, evaluation, *, rank, seed=17):
    """Fit a class-centroid difference subspace, with untouched held-out groups.

    Rows contain id, group, label and vector. Feature order must be identical.
    Rank is fixed before evaluation. A seeded random basis and a shuffled-label
    fit are controls, not significance tests. No model is mutated.
    """
    import torch

    _seed(seed)
    if (type(train) is not list or type(evaluation) is not list or not train
            or not evaluation or len(train) + len(evaluation) > MAX_ROWS):
        raise ValueError("invalid discovery panel")
    rows = train + evaluation
    for r in rows:
        if (type(r) is not dict or set(r) != {"id", "group", "label", "vector"}
                or any(type(r[k]) is not str or not 1 <= len(r[k]) <= 256
                       for k in ("id", "group", "label"))):
            raise ValueError("invalid labeled feature row")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate row ID")
    if {r["group"] for r in train} & {r["group"] for r in evaluation}:
        raise ValueError("train/evaluation group overlap")
    counts = Counter(r["label"] for r in train)
    labels = sorted(counts)
    if (not 2 <= len(labels) <= 128 or any(r["label"] not in counts for r in evaluation)
            or type(rank) is not int or not 1 <= rank < len(labels)):
        raise ValueError("invalid rank or class coverage")
    x = _matrix([r["vector"] for r in rows])
    n, width = len(train), x.shape[1]
    work = 3 * len(rows) * width * (len(labels) + rank)
    work += 2 * len(labels)**2 * width + width * rank**2
    if rank > width or work > MAX_WORK:
        raise ValueError("discovery work budget exceeded")
    # Global training-only normalization preserves the geometry of features.
    shifted = x - x[0]
    scale = shifted[:n].abs().max().item()
    z = shifted / scale if scale else shifted
    if (not torch.isfinite(z).all().item() or z.abs().max().item() > 1e100
            or ((shifted != 0) & (z == 0)).any().item()):
        raise ValueError("normalization loses finite feature information")
    center = z[:n].mean(dim=0)
    z = z - center
    y = torch.tensor([labels.index(r["label"]) for r in rows], dtype=torch.long, device="cpu")

    def fit(target):
        means = torch.stack([z[:n][target == i].mean(0) for i in range(len(labels))])
        means = means - means[0]
        mean_scale = means.abs().max().item()
        if not mean_scale:
            return None
        means = means / mean_scale
        means = means - means.mean(0)
        _, s, v = torch.linalg.svd(means, full_matrices=False)
        cutoff = max(means.shape) * torch.finfo(torch.float64).eps * s[0].item()
        # Never split a numerically tied singular cluster at the chosen rank.
        if s[rank - 1].item() <= cutoff:
            return None
        if rank < len(s) and (s[rank - 1] - s[rank]).item() <= cutoff:
            return None
        return v[:rank]

    def evaluate(basis, targets):
        if basis is None:
            return None
        features = z @ basis.T
        means = torch.stack([
            features[:n][targets == i].mean(0) for i in range(len(labels))
        ])
        centroids = means.tolist()
        predicted = [
            min(range(len(labels)), key=lambda i: (math.dist(row, centroids[i]), i))
            for row in features[n:].tolist()
        ]
        return {
            "accuracy": sum(p == t.item() for p, t in zip(predicted, y[n:])) / len(evaluation),
            "predictions": [{"id": r["id"], "label": labels[p]}
                            for r, p in zip(evaluation, predicted)],
        }

    with torch.no_grad():
        basis = fit(y[:n])
        generator = torch.Generator(device="cpu").manual_seed(seed)
        shuffled = y[:n][torch.randperm(n, generator=generator, device="cpu")]
        shuffled_basis = fit(shuffled) if (shuffled != y[:n]).any().item() else None
        scores = {
            "discovered": evaluate(basis, y[:n]),
            "random_rank_matched": evaluate(_random_basis(width, rank, seed), y[:n]),
            "shuffled_labels": evaluate(shuffled_basis, shuffled),
        }
    majority = min(counts, key=lambda label: (-counts[label], label))
    return {
        "schema": "trainlab.discriminative-subspace.v1",
        "status": "TESTED" if all(v is not None for v in scores.values()) else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([train, evaluation, rank, seed]),
        "torch_version": str(torch.__version__),
        "rank": rank, "width": width, "seed": seed,
        "train_rows": n, "evaluation_rows": len(evaluation),
        "basis_rows": basis.tolist() if basis is not None else None,
        "train_scale": scale, "train_reference": x[0].tolist(),
        "train_center_normalized": center.tolist(),
        "shuffle_changed_labels": int((shuffled != y[:n]).sum().item()),
        "majority_accuracy": sum(r["label"] == majority for r in evaluation) / len(evaluation),
        "scores": scores,
        "scope": "Closed-label held-out recoverability, not native use or semantic causality.",
    }


def matched_directional_controls(recipient, donor, *, basis_rows, seeds):
    """Create target and random rank/norm-matched donor projections.

    The basis acts on bank rows (slot coordinates), not feature columns.
    Controls project the same donor difference into random rank-k subspaces
    and rescale to the target norm. Native insertion and cast parity remain
    caller responsibilities. A failed arm withholds the complete panel.
    """
    import torch

    x = _matrix(recipient)
    y = _matrix(donor, width=x.shape[1])
    if y.shape != x.shape:
        raise ValueError("incompatible banks")
    v = _matrix(basis_rows, width=x.shape[0])
    rank, slots = v.shape
    if rank > slots or not torch.allclose(
        v @ v.T, torch.eye(rank, dtype=torch.float64, device="cpu"), atol=1e-10, rtol=0
    ):
        raise ValueError("orthonormal row basis required")
    if type(seeds) is not list or not 1 <= len(seeds) <= 16:
        raise ValueError("bounded random control panel required")
    for seed in seeds:
        _seed(seed)
    if len(set(seeds)) != len(seeds):
        raise ValueError("duplicate random seed")
    if (len(seeds) + 1) * slots * rank * (2 * x.shape[1] + rank) > MAX_WORK:
        raise ValueError("patch work budget exceeded")
    if (len(seeds) + 1) * x.numel() > MAX_VALUES:
        raise ValueError("patch output budget exceeded")
    delta = y - x
    scale = delta.abs().max().item()
    normalized = delta / scale if scale else delta
    if ((delta != 0) & (normalized == 0)).any().item():
        raise ValueError("donor normalization loses nonzero components")
    target = v.T @ (v @ normalized)
    target_norm = _norm(target)

    def arm(basis, name):
        projected = basis.T @ (basis @ normalized)
        norm = _norm(projected)
        if not norm or not target_norm:
            return {"id": name, "status": "INCONCLUSIVE", "bank": None}
        # Normalize before rescaling; never divide by a tiny raw norm.
        intended = (projected / norm) * target_norm * scale
        patch = x + intended
        actual = patch - x
        wanted = _norm(intended)
        target_absolute = target_norm * scale
        realized = _norm(actual)
        error = _norm(actual - intended) / wanted if wanted else None
        norm_error = abs(realized / target_absolute - 1) if target_absolute else None
        if error is not None and not math.isfinite(error):
            error = None
        if norm_error is not None and not math.isfinite(norm_error):
            norm_error = None
        lost = bool(((projected != 0) & (intended == 0)).any().item())
        valid = (not lost and error is not None and error <= TOL
                 and norm_error is not None and norm_error <= TOL)
        return {
            "id": name, "status": "TESTED" if valid else "INCONCLUSIVE",
            "bank": patch.tolist() if valid else None,
            "realized_l2": realized, "relative_patch_error": error,
            "relative_norm_error": norm_error, "rescale_loss": lost,
        }

    with torch.no_grad():
        records = [arm(v, "target")]
        records.extend(arm(_random_basis(slots, rank, s), f"random:{s}") for s in seeds)
    complete = all(r["status"] == "TESTED" for r in records)
    if not complete:
        for record in records:
            record["bank"] = None
    return {
        "schema": "trainlab.matched-directional-controls.v1",
        "status": "TESTED" if complete else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([recipient, donor, basis_rows, seeds]),
        "rank": rank, "target_l2": target_norm * scale,
        "records": records, "torch_version": str(torch.__version__),
        "scope": "FP64 control construction, not native intervention or causal evidence.",
    }
