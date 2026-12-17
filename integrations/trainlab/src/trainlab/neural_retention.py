"""Longitudinal recoverability on frozen, paired memory observations."""

from __future__ import annotations

from .neural_pathway import MAX_ROWS, MAX_VALUES, _hash, _names, _vector
from .neural_pathway import frozen_centroid_probe


def memory_trajectory(
    panels, *, ages, train_ids, evaluation_ids, shared_basis=False
):
    """Score refitted and optionally fixed-anchor centroid readers over age.

    Panels are a list of {age, train, evaluation}; each row contains id, group,
    label and vector. Missing age panels are explicit. Existing panels must
    match the same exact row IDs, labels and groups. No temporal interpolation.
    Transfer is only meaningful for a declared common feature coordinate basis.
    """
    train_ids = _names(train_ids, "train_ids")
    evaluation_ids = _names(evaluation_ids, "evaluation_ids")
    if set(train_ids) & set(evaluation_ids):
        raise ValueError("train and evaluation IDs overlap")
    if len(train_ids) + len(evaluation_ids) > MAX_ROWS:
        raise ValueError("panel size exceeded")
    if (not isinstance(ages, (list, tuple)) or not 1 <= len(ages) <= 64
            or any(type(a) is not int or a < 0 or a > 10**9 for a in ages)
            or list(ages) != sorted(set(ages))):
        raise ValueError("ages must be distinct ordered nonnegative integers")
    if type(shared_basis) is not bool:
        raise ValueError("shared_basis must be boolean")
    if len(panels) > len(ages):
        raise ValueError("too many panels")
    by_age = {p["age"]: p for p in panels}
    if (len(by_age) != len(panels)
            or any(type(a) is not int or a not in ages for a in by_age)):
        raise ValueError("duplicate or unknown age")
    canonical = None
    widths = {}
    values = 0
    work = 0
    ordered = {}
    for age in ages:
        if age not in by_age:
            continue
        panel = by_age[age]
        splits = {}
        metadata = {}
        for split, required in (("train", train_ids), ("evaluation", evaluation_ids)):
            rows = panel[split]
            if len(rows) != len(required):
                raise ValueError("incomplete age panel")
            by_id = {r["id"]: r for r in rows}
            if len(by_id) != len(rows) or set(by_id) != set(required):
                raise ValueError("panel IDs must match exactly")
            splits[split] = [by_id[i] for i in required]
            metadata[split] = [(r["id"], r["group"], r["label"]) for r in splits[split]]
            for r in splits[split]:
                width = len(_vector(r["vector"]))
                if widths.setdefault(age, width) != width:
                    raise ValueError("inconsistent age width")
                values += width
                if values > MAX_VALUES:
                    raise ValueError("total capture budget exceeded")
        if canonical is None:
            canonical = metadata
        elif canonical != metadata:
            raise ValueError("row groups or labels changed across ages")
        classes = len({r["label"] for r in splits["train"]})
        work += widths[age] * classes * len(evaluation_ids) * (2 if shared_basis else 1)
        if work > MAX_VALUES:
            raise ValueError("total probe scoring budget exceeded")
        ordered[age] = splits
    if shared_basis and len(set(widths.values())) > 1:
        raise ValueError("fixed-anchor transfer requires equal feature dimensions")
    anchor = ordered.get(ages[0])
    points = []
    for age in ages:
        if age not in ordered:
            points.append({"age": age, "status": "NOT_RUN", "refitted": None,
                           "fixed_anchor": None})
            continue
        splits = ordered[age]
        refitted = frozen_centroid_probe(splits["train"], splits["evaluation"])
        fixed = None
        if shared_basis and anchor is not None:
            fixed = frozen_centroid_probe(anchor["train"], splits["evaluation"])
        points.append({"age": age, "status": "TESTED", "refitted": refitted,
                       "fixed_anchor": fixed})
    return {
        "schema": "trainlab.memory-trajectory.v1",
        "scientific_qualification": "NOT_QUALIFIED",
        "status": "TESTED" if len(ordered) == len(ages) else "INCONCLUSIVE",
        "input_sha256": _hash({"panels": panels, "ages": ages, "train_ids": train_ids,
                              "evaluation_ids": evaluation_ids, "shared_basis": shared_basis}),
        "shared_basis_declared": shared_basis,
        "anchor_age": ages[0],
        "fixed_anchor_status": (
            "UNSUPPORTED" if not shared_basis else
            "INCONCLUSIVE" if len(ordered) != len(ages) else "TESTED"
        ),
        "points": points,
        "interpretation": "Readout accuracy by age; not a percentage of information retained.",
    }
