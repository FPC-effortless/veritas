"""Offline paired neural pathway diagnostics; no architecture-specific assumptions.

Observations are caller-supplied frozen-checkpoint captures, not an attestation
of execution. Never infer information loss from vector distance alone.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from collections.abc import Mapping

SCHEMA = "trainlab.neural-pathway.v1"
MAX_ROWS = 4096
MAX_WIDTH = 65536
MAX_VALUES = 4_000_000


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False,
                                     separators=(",", ":")).encode()).hexdigest()


def _names(values, name):
    if (not isinstance(values, (list, tuple)) or not values
            or any(not isinstance(x, str) or not x for x in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"{name} must contain distinct nonempty strings")
    return list(values)


def _vector(value):
    if (not isinstance(value, (list, tuple)) or not 0 < len(value) <= MAX_WIDTH
            or any(isinstance(x, bool) or not isinstance(x, (int, float))
                   or not math.isfinite(x) or abs(x) > 1e100 for x in value)):
        raise ValueError("expected bounded finite numeric vector")
    return value


def _stable_distances(u, v):
    """Return absolute L2 and scale-independent L2 without squaring raw values."""
    distance = math.dist(u, v)
    if distance == 0.0:
        return 0.0, 0.0
    delta = [i - j for i, j in zip(u, v)]
    delta_scale = max(abs(d) for d in delta)
    scale = max(max(abs(i) for i in u), max(abs(j) for j in v))
    delta_norm = math.hypot(*(d / delta_scale for d in delta))
    scale_norm = max(math.hypot(*(i / scale for i in u)),
                     math.hypot(*(j / scale for j in v)))
    dm, de = math.frexp(delta_scale)
    sm, se = math.frexp(scale)
    relative = math.ldexp((delta_norm / scale_norm) * (dm / sm), de - se)
    # If a positive ratio is below the representable FP64 range, do not
    # manufacture a zero/no-change measurement. Absolute L2 remains available.
    return distance, relative if relative else None


def paired_pathway(rows, *, required_ids, stages):
    """Compare original/edited captures of identical cases at ordered stages.

    Each row: id, original_target, edited_target, optional original_answer,
    edited_answer, no_evidence_answer; captures maps declared stages to
    {original: vector, edited: vector}. Missing captures or answers stay missing.
    Captures must have the same coordinate system within each declared stage.
    Targets and observed answers are exact strings (no implicit normalization).
    """
    ids = _names(required_ids, "required_ids")
    stages = _names(stages, "stages")
    if len(ids) > MAX_ROWS or len(stages) > 128 or len(rows) != len(ids):
        raise ValueError("invalid panel size")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    stage_stats = {s: [] for s in stages}
    missing = {s: 0 for s in stages}
    underflow = {s: 0 for s in stages}
    widths = {}
    total_values = 0
    answers = Counter()
    per_case = []
    for case_id in ids:
        row = by_id[case_id]
        a, b = row["original_target"], row["edited_target"]
        if not isinstance(a, str) or not isinstance(b, str) or a == b:
            raise ValueError("counterfactual targets must be distinct strings")
        x, y, z = (row.get(k) for k in
                   ("original_answer", "edited_answer", "no_evidence_answer"))
        if any(v is not None and not isinstance(v, str) for v in (x, y, z)):
            raise ValueError("answers must be strings or missing")
        if x is not None and y is not None:
            answers["paired_observed"] += 1
            answers["original_correct"] += int(x == a)
            answers["edited_correct"] += int(y == b)
            answers["both_correct"] += int(x == a and y == b)
            answers["unchanged"] += int(x == y)
        if z is not None and x is not None and y is not None:
            answers["control_observed"] += 1
            answers["all_three_same"] += int(x == y == z)
        captures = row.get("captures", {})
        if not isinstance(captures, Mapping) or set(captures) - set(stages):
            raise ValueError("unknown capture stage")
        distances = {}
        for stage in stages:
            pair = captures.get(stage)
            if pair is None or pair.get("original") is None or pair.get("edited") is None:
                missing[stage] += 1
                continue
            u, v = _vector(pair["original"]), _vector(pair["edited"])
            if len(u) != len(v) or widths.setdefault(stage, len(u)) != len(u):
                raise ValueError("inconsistent stage width")
            total_values += len(u) + len(v)
            if total_values > MAX_VALUES:
                raise ValueError("capture budget exceeded")
            distance, relative = _stable_distances(u, v)
            distances[stage] = {"l2": distance, "relative_l2": relative,
                                "relative_l2_underflow": relative is None}
            underflow[stage] += int(relative is None)
            if relative is not None:
                stage_stats[stage].append(relative)
        per_case.append({"id": case_id, "distances": distances,
                         "paired_correct": None if x is None or y is None
                         else x == a and y == b})
    n = len(ids)
    keys = ("paired_observed", "original_correct", "edited_correct", "both_correct",
            "unchanged", "control_observed", "all_three_same")
    stage_reports = []
    for stage in stages:
        mean = None
        mean_underflow = False
        if not missing[stage] and not underflow[stage]:
            total = math.fsum(stage_stats[stage])
            mean = total / n
            mean_underflow = total > 0 and mean == 0.0
            if mean_underflow:
                mean = None
        stage_reports.append({
            "stage": stage, "observed": n - missing[stage], "missing": missing[stage],
            "relative_l2_underflow_cases": underflow[stage],
            "mean_relative_l2": mean, "mean_relative_l2_underflow": mean_underflow,
        })
    return {
        "schema": SCHEMA, "input_sha256": _hash({"rows": rows, "ids": ids, "stages": stages}),
        "scientific_qualification": "NOT_QUALIFIED",
        "capture_status": "TESTED" if not any(missing.values()) else "INCONCLUSIVE",
        "answer_status": "TESTED" if answers["paired_observed"] == n else "INCONCLUSIVE",
        "control_status": "TESTED" if answers["control_observed"] == n else "INCONCLUSIVE",
        "required_cases": n, "answers": {k: answers[k] for k in keys},
        "paired_accuracy": answers["both_correct"] / n
        if answers["paired_observed"] == n else None,
        "stages": stage_reports,
        "cases": per_case,
        "interpretation": "Vector differences are not recovered information or causal use."
    }


def frozen_centroid_probe(train, evaluation):
    """A cheap held-out representation readout, not a learned model's decoder.

    Each observation has id, group, label, vector. Group and row IDs must be
    disjoint between train and evaluation; labels must be known in training.
    Nearest-centroid classifier, Euclidean distance; ties lexicographic.
    No fitting or threshold selection on evaluation. Caller owns split validity.
    """
    if not train or not evaluation or len(train) + len(evaluation) > MAX_ROWS:
        raise ValueError("invalid probe panel size")
    all_rows = list(train) + list(evaluation)
    _names([r["id"] for r in all_rows], "row ids")
    for r in all_rows:
        if any(not isinstance(r[k], str) or not r[k] for k in ("group", "label")):
            raise ValueError("group and label must be nonempty strings")
    if {r["group"] for r in train} & {r["group"] for r in evaluation}:
        raise ValueError("probe split shares groups")
    width = len(_vector(train[0]["vector"]))
    if width * len(all_rows) > MAX_VALUES:
        raise ValueError("probe capture budget exceeded")
    counts = Counter(r["label"] for r in train)
    if len(counts) < 2 or any(r["label"] not in counts for r in evaluation):
        raise ValueError("probe requires at least two trained classes and known eval labels")
    sums = {label: [0.0] * width for label in counts}
    for r in all_rows:
        if len(_vector(r["vector"])) != width:
            raise ValueError("inconsistent probe width")
    for r in train:
        for j, v in enumerate(r["vector"]):
            sums[r["label"]][j] += v
    centroids = {label: [v/counts[label] for v in values] for label, values in sums.items()}
    majority = min(counts, key=lambda label: (-counts[label], label))
    if width * len(counts) * len(evaluation) > MAX_VALUES:
        raise ValueError("probe scoring budget exceeded")
    predictions = []
    for r in evaluation:
        predicted = min(centroids, key=lambda label: (
            math.dist(r["vector"], centroids[label]), label))
        predictions.append({
            "id": r["id"], "predicted": predicted, "correct": predicted == r["label"]
        })
    n = len(evaluation)
    return {"schema": SCHEMA, "probe": "nearest_centroid",
            "input_sha256": _hash({"train": train, "evaluation": evaluation}),
            "status": "TESTED", "scientific_qualification": "NOT_QUALIFIED",
            "train_rows": len(train), "evaluation_rows": n,
            "accuracy": sum(r["correct"] for r in predictions)/n,
            "train_majority_baseline": sum(r["label"] == majority for r in evaluation)/n,
            "predictions": predictions,
            "interpretation": (
                "Recoverability for this reader and split only; not causal utilization."
            )}
