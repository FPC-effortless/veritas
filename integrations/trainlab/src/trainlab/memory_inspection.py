"""Bounded offline routing and memory-state inspection.

The input is an authorized observation, not proof that a particular model ran.
Probability weights describe routing, not semantic content or causal retrieval.
"""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction

MAX_ROWS = 4096
MAX_SLOTS = 4096
MAX_VALUES = 2_000_000


def _name(value):
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError("invalid observation identity")
    return value


def _vector(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_SLOTS:
        raise ValueError("invalid vector length")
    if any(type(x) not in (int, float) or abs(x) > 1e100
           or not math.isfinite(x) for x in value):
        raise ValueError("finite bounded numeric vector required")
    return value


def _digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()).hexdigest()


def _entropy(p):
    return -math.fsum(x * math.log(x) for x in p if x > 0)


def inspect_routing(rows, *, required_ids, comparisons=None):
    """Summarize probability routing per declared bank, head and direction.

    Rows: id, bank, head, direction ('read' or 'write'), weights (probabilities).
    Comparisons: explicit ordered pairs of row IDs in the same bank. Overlap
    is the sum of elementwise minima of their normalized distributions.
    Routing distributions must already sum to one within a stated tolerance;
    arbitrary logits, gates and unnormalized scores are not silently accepted.
    """
    if (not isinstance(rows, list) or not isinstance(required_ids, list)
            or not 1 <= len(rows) <= MAX_ROWS or len(rows) != len(required_ids)):
        raise ValueError("invalid routing panel")
    ids = [_name(x) for x in required_ids]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate required ID")
    if comparisons is None:
        comparisons = []
    if not isinstance(comparisons, list) or len(comparisons) > MAX_ROWS:
        raise ValueError("invalid comparison panel")
    widths, by_id, groups = {}, {}, {}
    count = 0
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "id", "bank", "head", "direction", "weights"
        }:
            raise ValueError("invalid routing row fields")
        rid, bank, head = (_name(row[k]) for k in ("id", "bank", "head"))
        direction = row["direction"]
        if rid in by_id or direction not in ("read", "write"):
            raise ValueError("duplicate row or unsupported direction")
        p = _vector(row["weights"])
        if any(x < 0 or x > 1 for x in p):
            raise ValueError("routing probabilities required")
        total = math.fsum(p)
        if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ValueError("routing weights must sum to one")
        if widths.setdefault(bank, len(p)) != len(p):
            raise ValueError("inconsistent bank slot count")
        count += len(p)
        if count > MAX_VALUES:
            raise ValueError("routing value budget exceeded")
        p = [x / total for x in p]
        top = max(p)
        record = {
            "id": rid, "bank": bank, "head": head, "direction": direction,
            "entropy_nats": _entropy(p),
            "top_weight": top, "top_slots": [i for i, x in enumerate(p) if x == top],
        }
        by_id[rid] = (record, p)
        groups.setdefault((bank, head, direction), []).append(rid)
    if set(by_id) != set(ids):
        raise ValueError("routing IDs must exactly match declared panel")
    group_reports = []
    for (bank, head, direction), members in sorted(groups.items()):
        width = widths[bank]
        mass = [math.fsum(by_id[rid][1][i] for rid in members) / len(members)
                for i in range(width)]
        used = [any(by_id[rid][1][i] > 0 for rid in members) for i in range(width)]
        group_reports.append({
            "bank": bank, "head": head, "direction": direction,
            "observations": len(members),
            "mean_slot_mass": mass,
            "mean_entropy_nats": math.fsum(
                by_id[rid][0]["entropy_nats"] for rid in members
            ) / len(members),
            "effective_slots_of_mean": math.exp(_entropy(mass)),
            "zero_mass_slots": [i for i, present in enumerate(used) if not present],
            "mean_mass_underflow_slots": [i for i, x in enumerate(mass) if used[i] and x == 0],
        })
    pair_reports, seen = [], set()
    pair_values = 0
    for pair in comparisons:
        if (not isinstance(pair, list) or len(pair) != 2
                or any(not isinstance(rid, str) or rid not in by_id for rid in pair)
                or pair[0] == pair[1] or tuple(pair) in seen):
            raise ValueError("invalid or duplicate routing comparison")
        seen.add(tuple(pair))
        a, p = by_id[pair[0]]
        b, q = by_id[pair[1]]
        if a["bank"] != b["bank"]:
            raise ValueError("comparisons require a shared bank coordinate basis")
        pair_values += len(p)
        if pair_values > MAX_VALUES:
            raise ValueError("routing comparison budget exceeded")
        pair_reports.append({
            "ids": pair,
            "overlap_mass": min(1.0, math.fsum(min(x, y) for x, y in zip(p, q))),
            "shared_top_slots": sorted(set(a["top_slots"]) & set(b["top_slots"])),
        })
    return {
        "schema": "trainlab.routing-inspection.v1",
        "status": "TESTED",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([rows, ids, comparisons]),
        "observations": [by_id[rid][0] for rid in ids],
        "groups": group_reports,
        "comparisons": pair_reports,
        "scope": "Routing mass and overlap, not demonstrated collision or knowledge.",
    }


def _difference(left, right):
    if type(left) is not type(right):
        integer = left if type(left) is int else right
        if abs(integer) > 2**53:
            return float(Fraction(left) - Fraction(right))
    return left - right


def inspect_write(before, after, *, protected_slots):
    """Audit observed slot updates, including exact protected-row invariance.

    Inputs are paired rectangular [slot, feature] arrays in the same basis.
    A failed protection check is a concrete observed violation. No claim that
    an unchanged row retained useful information, or that a write caused a
    change, follows from this snapshot comparison alone.
    """
    if (not isinstance(before, list) or not isinstance(after, list)
            or not 1 <= len(before) <= MAX_SLOTS or len(after) != len(before)):
        raise ValueError("invalid paired memory snapshots")
    if (not isinstance(protected_slots, list)
            or any(type(i) is not int or not 0 <= i < len(before) for i in protected_slots)
            or len(set(protected_slots)) != len(protected_slots)):
        raise ValueError("invalid protected slot indices")
    width = len(_vector(before[0]))
    if 2 * len(before) * width > MAX_VALUES:
        raise ValueError("snapshot budget exceeded")
    protected = set(protected_slots)
    records, violations = [], []
    for i, (a, b) in enumerate(zip(before, after)):
        a, b = _vector(a), _vector(b)
        if len(a) != width or len(b) != width:
            raise ValueError("inconsistent snapshot shape")
        changed = any(x != y for x, y in zip(a, b))
        if changed and i in protected:
            violations.append(i)
        delta = [_difference(x, y) for x, y in zip(a, b)]
        records.append({
            "slot": i, "protected": i in protected, "changed": changed,
            "l2_change": math.hypot(*delta),
            "max_abs_change": max(map(abs, delta)),
        })
    return {
        "schema": "trainlab.memory-write-inspection.v1",
        "status": "FAILED" if violations else "TESTED",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([before, after, protected_slots]),
        "slots": len(before), "features": width,
        "changed_slots": sum(r["changed"] for r in records),
        "protection_status": (
            "FAILED" if violations else "TESTED" if protected else "NOT_APPLICABLE"
        ),
        "protected_violations": violations,
        "records": records,
        "scope": "Observed snapshot invariance; no semantic retention claim.",
    }
