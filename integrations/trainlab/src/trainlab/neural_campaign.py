"""Execute a bounded, paired answer intervention panel through trusted callbacks."""

from __future__ import annotations

import json
from collections import Counter

from .neural_pathway import _hash, _names

ARMS = ("original", "edited", "no_evidence", "capture_only", "sham", "edited_patch",
        "unrelated_patch")


def intervention_campaign(rows, run, reset, *, required_ids, max_calls=512):
    """Execute each declared arm after caller-owned state/RNG reset.

    Rows contain id, original_target and edited_target. run(row, arm) returns
    the exact decoded answer string or raises. The caller implements each arm,
    frozen checkpoint binding and the actual intervention; this function does
    not prove those semantics. No retry or implicit claim of causal necessity.
    """
    ids = _names(required_ids, "required_ids")
    if type(max_calls) is not int or not 1 <= max_calls <= 4096:
        raise ValueError("invalid call budget")
    if len(ids) * len(ARMS) > max_calls or len(rows) != len(ids):
        raise ValueError("panel exceeds declared budget")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    for row in rows:
        a, b = row["original_target"], row["edited_target"]
        if not isinstance(a, str) or not isinstance(b, str) or a == b:
            raise ValueError("counterfactual targets must be distinct strings")
    input_hash = _hash({"rows": rows, "required_ids": ids, "arms": ARMS,
                        "max_calls": max_calls})
    cases = []
    counts = Counter()
    for case_id in ids:
        row = by_id[case_id]
        outputs = {}
        errors = {}
        for arm in ARMS:
            try:
                # Give each callback a separate copy of finite JSON input.
                reset()
                output = run(json.loads(json.dumps(row, allow_nan=False)), arm)
                if not isinstance(output, str) or len(output) > 8192:
                    raise ValueError("invalid answer")
                outputs[arm] = output
            except Exception as exc:
                errors[arm] = type(exc).__name__
        result = {"id": case_id, "outputs": outputs, "errors": errors}
        if errors:
            counts["incomplete"] += 1
        else:
            counts["complete"] += 1
            a, b = row["original_target"], row["edited_target"]
            parity = outputs["original"] == outputs["capture_only"]
            sham = outputs["original"] == outputs["sham"]
            valid = parity and sham
            counts["capture_parity_failures"] += int(not parity)
            counts["sham_failures"] += int(not sham)
            counts["autonomous_pair_correct"] += int(
                outputs["original"] == a and outputs["edited"] == b
            )
            counts["all_evidence_conditions_same"] += int(
                outputs["original"] == outputs["edited"] == outputs["no_evidence"]
            )
            counts["eligible"] += int(valid)
            # Count a specific edited-target switch only if baseline was correct.
            eligible = valid and outputs["original"] == a
            counts["switch_eligible"] += int(eligible)
            switch = eligible and outputs["edited_patch"] == b
            unrelated = eligible and outputs["unrelated_patch"] == b
            counts["edited_target_switch"] += int(switch)
            counts["unrelated_target_switch"] += int(unrelated)
            counts["specific_switch"] += int(switch and not unrelated)
            result["capture_parity"] = parity
            result["sham_parity"] = sham
            result["specific_switch"] = bool(switch and not unrelated)
        cases.append(result)
    keys = (
        "complete", "incomplete", "capture_parity_failures", "sham_failures",
        "autonomous_pair_correct", "all_evidence_conditions_same", "eligible",
        "switch_eligible", "edited_target_switch", "unrelated_target_switch",
        "specific_switch",
    )
    status = "INCONCLUSIVE" if counts["incomplete"] else "TESTED"
    if counts["capture_parity_failures"] or counts["sham_failures"]:
        status = "FAILED"
    return {
        "schema": "trainlab.neural-intervention-campaign.v1",
        "input_sha256": input_hash,
        "scientific_qualification": "NOT_QUALIFIED",
        "status": status,
        "counts": {k: counts[k] for k in keys},
        "specific_switch_rate": counts["specific_switch"] / counts["switch_eligible"]
        if counts["switch_eligible"] and not counts["incomplete"] else None,
        "cases": cases,
        "interpretation": "Answer effects under declared arms; callback semantics unverified.",
    }
