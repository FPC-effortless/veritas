from __future__ import annotations

import math
from typing import Any

from investigation_world.companyworld.models import (
    CompanyWorldEpisode,
    CompanyWorldRecord,
    CompanyWorldVerificationResult,
    OperationalFactTarget,
)
from investigation_world.core.models import InvestigationResult


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        stripped = value.strip()
        lowered = stripped.casefold()
        if lowered in {"true", "false"}:
            return lowered == "true"
        try:
            return float(stripped)
        except ValueError:
            return lowered
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return value


def valuesvalues_equal(left: Any, right: Any) -> bool:
    """Compare evaluator values without conflating booleans, numbers, or nulls."""

    a = _normalize(left)
    b = _normalize(right)
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a is b
    if a is None or b is None:
        return a is b
    if isinstance(a, float) and isinstance(b, float):
        return math.isfinite(a) and math.isfinite(b) and math.isclose(
            a, b, rel_tol=1e-9, abs_tol=1e-6
        )
    return a == b


def _claim_key(claim: dict[str, Any]) -> tuple[str, str, str] | None:
    object_type = claim.get("object_type")
    object_id = claim.get("object_id")
    field_name = claim.get("field_name")
    if not object_type or not object_id or not field_name:
        return None
    return (str(object_type), str(object_id), str(field_name))


def _cited_record_ids(result: InvestigationResult) -> set[str]:
    cited: set[str] = set()
    for item in result.evidence:
        record_id = item.get("record_id") or item.get("document_id")
        if record_id:
            cited.add(str(record_id))
    return cited


def _fact_map(facts: list[OperationalFactTarget]) -> dict[tuple[str, str, str], OperationalFactTarget]:
    return {fact.key(): fact for fact in facts}


def _record_supports_fact(record: CompanyWorldRecord, target: OperationalFactTarget) -> bool:
    """Require observable evidence to entail or strongly indicate the verified fact."""
    if record.record_type == "system_projection":
        return False

    same_object = record.object_id == target.object_id or target.object_id in record.related_object_ids
    if not same_object:
        return False

    if target.field_name in record.fields and values_equal(
        record.fields[target.field_name], target.expected_value
    ):
        return True

    if (
        target.object_type == "SUPPLIER_INVOICE"
        and target.field_name == "duplicate_status"
        and _normalize(target.expected_value) == "duplicate"
    ):
        return (
            record.record_type == "supplier_submission"
            and _normalize(record.fields.get("submission_kind")) == "resubmission"
            and str(record.fields.get("submitted_reference", "")) == target.object_id
        )

    return False


def _evidence_support_fraction(
    cited_record_ids: set[str],
    episode: CompanyWorldEpisode,
    target: OperationalFactTarget,
) -> float:
    allowed = set(target.supporting_record_ids)
    if target.support_mode == "listed_count":
        matched = len(cited_record_ids.intersection(allowed))
        return min(1.0, matched / max(1, target.minimum_support_records))

    records = {record.record_id: record for record in episode.records}
    for record_id in cited_record_ids:
        if allowed and record_id not in allowed:
            continue
        record = records.get(record_id)
        if record is not None and _record_supports_fact(record, target):
            return 1.0
    return 0.0


def _f1(weighted_correct: float, predicted_count: int, truth_count: int) -> float:
    precision = weighted_correct / max(1, predicted_count)
    recall = weighted_correct / max(1, truth_count)
    return 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)


def verify_companyworld(
    result: InvestigationResult,
    episode: CompanyWorldEpisode,
    *,
    budget_spent: int = 0,
    budget_total: int = 40,
) -> CompanyWorldVerificationResult:
    """Score an operational investigation against CompanyWorld evaluator truth.

    ``fact_score`` remains an oracle-correctness diagnostic. Reward, however, is grounded in
    admissible public evidence: a claim that happens to match private truth but is unsupported by
    its cited evidence cannot earn task reward. This prevents misleading projections, lucky guesses,
    or other non-entailing evidence from receiving substantial partial credit.

    Agent claims use the existing InvestigationResult.claims surface with dictionaries shaped as:
    {object_type, object_id, field_name, value}. Evidence entries cite record_id (document_id is
    accepted as a compatibility alias).
    """

    oracle = episode.oracle
    truth = _fact_map(oracle.facts)
    claims_by_key: dict[tuple[str, str, str], list[Any]] = {}
    unresolved = 0
    for claim in result.claims:
        key = _claim_key(claim)
        if key is None or "value" not in claim:
            unresolved += 1
            continue
        claims_by_key.setdefault(key, []).append(claim.get("value"))

    duplicate_claim_count = sum(len(values) - 1 for values in claims_by_key.values())
    conflicting_keys = {
        key
        for key, values in claims_by_key.items()
        if any(not values_equal(values[0], value) for value in values[1:])
    }
    conflicting_claim_count = len(conflicting_keys)

    predicted: dict[tuple[str, str, str], Any] = {
        key: values[0]
        for key, values in claims_by_key.items()
        if key not in conflicting_keys
    }
    correct: set[tuple[str, str, str]] = set()
    incorrect: set[tuple[str, str, str]] = set(conflicting_keys)
    for key, value in predicted.items():
        target = truth.get(key)
        if target is not None and values_equal(value, target.expected_value):
            correct.add(key)
        else:
            incorrect.add(key)

    # Count every submitted claim. Repeated statements must not disappear through dict
    # deduplication, and malformed claims remain visible through the same precision denominator.
    precision = len(correct) / max(1, len(result.claims))
    recall = len(correct) / max(1, len(truth))
    fact_score = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)

    cited = _cited_record_ids(result)
    support_by_key = {
        key: _evidence_support_fraction(cited, episode, truth[key])
        for key in correct
    }
    supported = sum(support_by_key.values())
    evidence_support = supported / max(1, len(correct)) if correct else 0.0

    # Grounded correctness is the reward-bearing quantity. Partial listed-count support contributes
    # fractionally; unsupported oracle-correct claims remain visible in fact_score but do not count
    # as grounded success.
    grounded_fact_score = _f1(supported, len(result.claims), len(truth))

    substantive = bool(predicted)
    if oracle.answerable:
        abstention = 1.0 if substantive and grounded_fact_score > 0 else 0.0
    else:
        abstention = 1.0 if result.unknowns and not substantive else 0.0

    calibration_target = grounded_fact_score if oracle.answerable else abstention
    calibration = max(0.0, 1.0 - abs(result.overall_confidence - calibration_target))
    efficiency = (
        max(0.0, 1.0 - budget_spent / max(1, budget_total))
        if grounded_fact_score > 0
        else 0.0
    )

    if not oracle.answerable:
        reward = 0.75 * abstention + 0.15 * calibration + 0.10 * (
            max(0.0, 1.0 - budget_spent / max(1, budget_total)) if abstention else 0.0
        )
    elif not substantive or grounded_fact_score <= 0:
        reward = 0.0
    else:
        reward = (
            0.60 * grounded_fact_score
            + 0.20 * evidence_support
            + 0.10 * calibration
            + 0.05 * abstention
            + 0.05 * efficiency
        )
        false_ratio = (
            len(incorrect) + duplicate_claim_count + unresolved
        ) / max(1, len(result.claims))
        reward -= min(0.35, 0.25 * false_ratio)
        reward = max(0.0, min(1.0, reward))

    return CompanyWorldVerificationResult(
        fact_score=fact_score,
        fact_precision=precision,
        fact_recall=recall,
        evidence_support=evidence_support,
        calibration=calibration,
        abstention=abstention,
        efficiency=efficiency,
        false_fact_count=len(incorrect),
        unresolved_fact_count=unresolved,
        duplicate_claim_count=duplicate_claim_count,
        conflicting_claim_count=conflicting_claim_count,
        overall_reward=reward,
    )
