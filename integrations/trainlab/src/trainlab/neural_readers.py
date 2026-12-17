"""Bounded CPU representation readers with an explicit held-out control panel."""

from __future__ import annotations

import math
from collections import Counter

from .neural_pathway import MAX_ROWS, MAX_VALUES, _hash, _names, _vector


def fit_readers(
    train, evaluation, *, steps=100, hidden=16, seed=17, learning_rate=0.05
):
    """Fit linear and one-hidden-layer readers on frozen feature vectors.

    Rows contain id, group, label, vector and optional control_vector.
    If supplied, control features must cover every row (e.g. question only).
    Train-only scaling and label order are fixed; no evaluation tuning.
    This is a closed-label probe, not open-vocabulary decoding.
    """
    import torch

    if not train or not evaluation or len(train) + len(evaluation) > MAX_ROWS:
        raise ValueError("invalid panel size")
    if type(steps) is not int or not 1 <= steps <= 500:
        raise ValueError("invalid optimization steps")
    if type(hidden) is not int or not 1 <= hidden <= 128:
        raise ValueError("invalid hidden width")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("invalid seed")
    if (type(learning_rate) not in (float, int)
            or not 0 < learning_rate <= 1 or not math.isfinite(learning_rate)):
        raise ValueError("invalid learning rate")
    rows = list(train) + list(evaluation)
    _names([r["id"] for r in rows], "row ids")
    for row in rows:
        if any(not isinstance(row[k], str) or not row[k] for k in ("group", "label")):
            raise ValueError("invalid group or label")
    if {r["group"] for r in train} & {r["group"] for r in evaluation}:
        raise ValueError("group overlap")
    counts = Counter(r["label"] for r in train)
    labels = sorted(counts)
    if not 2 <= len(labels) <= 128 or any(r["label"] not in counts for r in evaluation):
        raise ValueError("invalid label coverage")
    label_ids = {label: i for i, label in enumerate(labels)}
    n = len(train)
    y = torch.tensor([label_ids[r["label"]] for r in rows], dtype=torch.long)
    keys = ["vector"]
    if any("control_vector" in r for r in rows):
        if not all("control_vector" in r for r in rows):
            raise ValueError("incomplete control vectors")
        keys.append("control_vector")
    matrices = {}
    work = 0
    for key in keys:
        width = len(_vector(rows[0][key]))
        if width * len(rows) > MAX_VALUES:
            raise ValueError("capture budget exceeded")
        if any(len(_vector(r[key])) != width for r in rows):
            raise ValueError("inconsistent feature width")
        work += steps * n * (width * len(labels) + width * hidden + hidden * len(labels))
        if work > 200_000_000:
            raise ValueError("probe compute budget exceeded")
        matrix = torch.tensor([r[key] for r in rows], dtype=torch.float64, device="cpu")
        center = matrix[:n].mean(0)
        scale = matrix[:n].std(0, unbiased=False)
        scale = torch.where(scale > 1e-12, scale, torch.ones_like(scale))
        matrices[key] = (matrix - center) / scale

    def fit(x, nonlinear, train_labels, run_seed):
        generator = torch.Generator(device="cpu").manual_seed(run_seed)
        width = x.shape[1]
        output = hidden if nonlinear else len(labels)
        w = (torch.randn(width, output, generator=generator, dtype=torch.float64)
             / math.sqrt(width)).requires_grad_()
        b = torch.zeros(output, dtype=torch.float64, requires_grad=True)
        params = [w, b]
        if nonlinear:
            w2 = (torch.randn(hidden, len(labels), generator=generator, dtype=torch.float64)
                  / math.sqrt(hidden)).requires_grad_()
            b2 = torch.zeros(len(labels), dtype=torch.float64, requires_grad=True)
            params.extend([w2, b2])

        def logits(features):
            z = features @ w + b
            return torch.tanh(z) @ w2 + b2 if nonlinear else z

        with torch.enable_grad():
            for _ in range(steps):
                loss = torch.nn.functional.cross_entropy(logits(x[:n]), train_labels)
                if not torch.isfinite(loss).item():
                    raise ValueError("nonfinite probe loss")
                grads = torch.autograd.grad(loss, params)
                with torch.no_grad():
                    for p, g in zip(params, grads):
                        p.sub_(learning_rate * g)
        with torch.no_grad():
            scores = logits(x[n:])
            if not torch.isfinite(scores).all().item():
                raise ValueError("nonfinite probe scores")
            pred = scores.argmax(1).tolist()
        return {
            "accuracy": sum(p == int(t) for p, t in zip(pred, y[n:])) / len(evaluation),
            "predictions": [
                {"id": r["id"], "predicted": labels[p]} for r, p in zip(evaluation, pred)
            ],
        }

    results = {}
    generator = torch.Generator(device="cpu").manual_seed(seed)
    permuted = y[:n][torch.randperm(n, generator=generator)]
    # Include shuffled-label control in the total work budget.
    if work * 2 > 200_000_000:
        raise ValueError("probe control compute budget exceeded")
    for key, matrix in matrices.items():
        results[key] = {}
        for name, nonlinear in (("linear", False), ("mlp", True)):
            results[key][name] = fit(matrix, nonlinear, y[:n], seed)
            results[key][name + "_shuffled_labels"] = fit(matrix, nonlinear, permuted, seed)
    majority = min(counts, key=lambda label: (-counts[label], label))
    return {
        "schema": "trainlab.frozen-readers.v1",
        "scientific_qualification": "NOT_QUALIFIED",
        "status": "TESTED",
        "input_sha256": _hash({
            "train": train, "evaluation": evaluation, "steps": steps,
            "hidden": hidden, "seed": seed, "learning_rate": learning_rate,
        }),
        "readers": results,
        "control_status": "TESTED" if len(keys) == 2 else "UNSUPPORTED",
        "majority_accuracy": sum(r["label"] == majority for r in evaluation) / len(evaluation),
        "train_rows": n,
        "evaluation_rows": len(evaluation),
        "torch_version": str(torch.__version__),
        "interpretation": "Held-out reader performance is not causal decoder utilization.",
    }
