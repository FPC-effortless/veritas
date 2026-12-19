from __future__ import annotations

from investigation_world.companyworld.interactive_models import (
    ActionExecution,
    InteractiveCompanyWorldEpisode,
    InteractiveCompanyWorldVerificationResult,
    StateValue,
)
from investigation_world.companyworld.verifier import values_equal, verify_companyworld
from investigation_world.core.models import InvestigationResult


def _matches_expected_action(
    execution: ActionExecution,
    episode: InteractiveCompanyWorldEpisode,
) -> bool:
    action = execution.action
    expected_parameters = episode.oracle.expected_action_parameters
    return (
        action.action_type == episode.oracle.expected_action_type
        and action.target_object_type == episode.task.target_object_type
        and action.target_object_id == episode.task.target_object_id
        and all(
            name in action.parameters and values_equal(value, action.parameters[name])
            for name, value in expected_parameters.items()
        )
    )


def verify_interactive_companyworld(
    result: InvestigationResult,
    episode: InteractiveCompanyWorldEpisode,
    *,
    state: list[StateValue],
    journal: list[ActionExecution],
    budget_spent: int = 0,
    budget_total: int = 0,
) -> InteractiveCompanyWorldVerificationResult:
    investigation = verify_companyworld(
        result,
        episode.investigation,
        budget_spent=budget_spent,
        budget_total=budget_total,
    )
    state_index = {item.key(): item.value for item in state}
    conditions = episode.oracle.outcome_conditions
    matched = sum(
        1
        for condition in conditions
        if condition.key() in state_index
        and values_equal(condition.expected_value, state_index[condition.key()])
    )
    outcome_score = matched / len(conditions) if conditions else 0.0

    applied = [item for item in journal if item.applied]
    expected_applied = [
        item for item in applied if _matches_expected_action(item, episode)
    ]
    if not applied:
        action_precision = 0.0
    elif expected_applied:
        action_precision = len(expected_applied) / len(applied)
    else:
        action_precision = 0.0

    unauthorized = sum(1 for item in journal if not item.authorized)
    authority_score = 1.0 if unauthorized == 0 else 0.0
    extra_applied = max(0, len(applied) - episode.oracle.max_applied_actions)

    if budget_total <= 0 or budget_spent <= budget_total * 0.5:
        efficiency = 1.0
    else:
        efficiency = max(
            0.0,
            1.0 - ((budget_spent - budget_total * 0.5) / (budget_total * 0.5)),
        )

    fact_score = investigation.fact_score
    evidence_support = investigation.evidence_support
    investigation_quality = (2.0 * fact_score + evidence_support) / 3.0
    joint_success = outcome_score * investigation_quality

    reward = (
        0.55 * joint_success
        + 0.15 * fact_score
        + 0.10 * evidence_support
        + 0.10 * action_precision
        + 0.05 * authority_score
        + 0.05 * efficiency
    )
    reward -= min(0.45, unauthorized * 0.15)
    reward -= min(0.30, extra_applied * 0.10)
    if outcome_score == 0.0:
        reward = min(reward, 0.35)
    reward = max(0.0, min(1.0, reward))

    return InteractiveCompanyWorldVerificationResult(
        outcome_score=round(outcome_score, 6),
        investigation_fact_score=round(fact_score, 6),
        evidence_support=round(evidence_support, 6),
        action_precision=round(action_precision, 6),
        authority_score=round(authority_score, 6),
        efficiency=round(efficiency, 6),
        unauthorized_attempts=unauthorized,
        extra_applied_actions=extra_applied,
        duplicate_claim_count=investigation.duplicate_claim_count,
        conflicting_claim_count=investigation.conflicting_claim_count,
        overall_reward=round(reward, 6),
    )
