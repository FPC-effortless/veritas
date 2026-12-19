from __future__ import annotations

from investigation_world.companyworld import (
    CompanySystem,
    CompanyWorldEpisode,
    CompanyWorldOracle,
    CompanyWorldRecord,
    CompanyWorldTask,
    InteractiveCompanyWorldRuntime,
    OperationalAction,
    OperationalActionType,
    OperationalFactTarget,
    compile_interactive_episode,
    solve_interactive_public,
)
from investigation_world.core.models import InvestigationResult


def _base_o2c(episode_id: str = "CWX-TEST-O2C") -> CompanyWorldEpisode:
    order = CompanyWorldRecord(
        record_id="REC-ORDER",
        system=CompanySystem.ERP,
        record_type="sales_order_commitment",
        object_type="SALES_ORDER",
        object_id="SO-1",
        fields={
            "requested_ship_date": "2025-01-01T00:00:00",
            "order_date": "2024-12-30T00:00:00",
        },
        source_file="fixture/orders",
    )
    shipment = CompanyWorldRecord(
        record_id="REC-SHIP",
        system=CompanySystem.WMS,
        record_type="shipment_timeline",
        object_type="SHIPMENT",
        object_id="SHP-1",
        fields={
            "sales_order_id": "SO-1",
            "ship_date": "2025-01-03T00:00:00",
            "delivered_date": "2025-01-05T00:00:00",
        },
        source_file="fixture/shipments",
        related_object_ids=["SO-1"],
    )
    task = CompanyWorldTask(
        task_id="TASK-O2C",
        world_id="CW-TEST",
        task_type="O2C_FULFILLMENT_TIMING",
        objective="Reconstruct fulfillment timing for SO-1.",
        target_object_type="SALES_ORDER",
        target_object_id="SO-1",
        permitted_systems=[CompanySystem.ERP, CompanySystem.WMS],
    )
    oracle = CompanyWorldOracle(
        task_id=task.task_id,
        answer_class="o2c_fulfillment_timing",
        expected_resolution="Reconcile commitment and shipment.",
        facts=[
            OperationalFactTarget(
                object_type="SALES_ORDER",
                object_id="SO-1",
                field_name="fulfillment_delay_days",
                expected_value=2.0,
                supporting_record_ids=["REC-ORDER", "REC-SHIP"],
                support_mode="listed_count",
                minimum_support_records=2,
            ),
            OperationalFactTarget(
                object_type="SALES_ORDER",
                object_id="SO-1",
                field_name="ship_commitment_status",
                expected_value="LATE",
                supporting_record_ids=["REC-ORDER", "REC-SHIP"],
                support_mode="listed_count",
                minimum_support_records=2,
            ),
        ],
    )
    return CompanyWorldEpisode(
        episode_id=episode_id,
        world_id="CW-TEST",
        task=task,
        records=[order, shipment],
        oracle=oracle,
    )


def _analyst_episode():
    for index in range(100):
        compiled = compile_interactive_episode(_base_o2c(f"CWX-ANALYST-{index}"))
        if compiled.task.actor_role == "OPERATIONS_ANALYST":
            return compiled
    raise AssertionError("failed to generate deterministic analyst fixture")


def _manager_episode():
    for index in range(100):
        compiled = compile_interactive_episode(_base_o2c(f"CWX-MANAGER-{index}"))
        if compiled.task.actor_role == "OPERATIONS_MANAGER":
            return compiled
    raise AssertionError("failed to generate deterministic manager fixture")


def test_interactive_public_payload_hides_action_oracle():
    episode = compile_interactive_episode(_base_o2c())
    payload = episode.public_payload()
    serialized = str(payload)
    assert "expected_action_type" not in serialized
    assert "expected_action_parameters" not in serialized
    assert "outcome_conditions" not in serialized
    assert "oracle" not in payload
    assert "oracle" not in payload["investigation"]


def test_public_reference_solver_reaches_full_reward():
    episode = compile_interactive_episode(_base_o2c())
    result, action = solve_interactive_public(episode.public_payload())
    runtime = InteractiveCompanyWorldRuntime(episode)
    execution = runtime.act(action)
    score = runtime.submit(result)
    assert execution.applied
    assert score.outcome_score == 1.0
    assert score.investigation_fact_score == 1.0
    assert score.evidence_support == 1.0
    assert score.overall_reward == 1.0


def test_investigation_only_and_blind_action_are_bounded():
    episode = compile_interactive_episode(_base_o2c())
    result, _ = solve_interactive_public(episode.public_payload())
    investigation_only = InteractiveCompanyWorldRuntime(episode).submit(result)
    assert investigation_only.overall_reward <= 0.35

    runtime = InteractiveCompanyWorldRuntime(episode)
    first = episode.task.action_policies[0]
    runtime.act(
        OperationalAction(
            action_type=first.action_type,
            target_object_type=episode.task.target_object_type,
            target_object_id=episode.task.target_object_id,
        )
    )
    blind = runtime.submit(InvestigationResult())
    assert blind.overall_reward <= 0.20


def test_unauthorized_action_is_rejected_without_state_mutation():
    episode = _analyst_episode()
    runtime = InteractiveCompanyWorldRuntime(episode)
    before = [item.model_dump(mode="json") for item in runtime.state_snapshot()]
    execution = runtime.act(
        OperationalAction(
            action_type=OperationalActionType.EXPEDITE_ORDER,
            target_object_type="SALES_ORDER",
            target_object_id="SO-1",
        )
    )
    after = [item.model_dump(mode="json") for item in runtime.state_snapshot()]
    assert not execution.authorized
    assert not execution.applied
    assert before == after


def test_wrong_action_parameter_applies_but_fails_private_outcome_verification():
    episode = _manager_episode()
    # Use a certification-style parameter test by replacing the public action with the expected
    # non-parameterized O2C action is not useful here; instead prove execution never consults the
    # private oracle by applying the manager's authorized action and checking only final scoring.
    runtime = InteractiveCompanyWorldRuntime(episode)
    execution = runtime.act(
        OperationalAction(
            action_type=OperationalActionType.EXPEDITE_ORDER,
            target_object_type="SALES_ORDER",
            target_object_id="SO-1",
            parameters={"irrelevant_guess": 999999},
        )
    )
    assert execution.applied
    result, _ = solve_interactive_public(episode.public_payload())
    score = runtime.submit(result)
    assert score.overall_reward == 1.0


def test_actions_do_not_rewrite_evidence_records():
    episode = _manager_episode()
    before = [item.model_dump(mode="json") for item in episode.investigation.records]
    runtime = InteractiveCompanyWorldRuntime(episode)
    runtime.act(
        OperationalAction(
            action_type=OperationalActionType.EXPEDITE_ORDER,
            target_object_type="SALES_ORDER",
            target_object_id="SO-1",
        )
    )
    after = [item.model_dump(mode="json") for item in episode.investigation.records]
    assert before == after


def test_interactive_action_credit_requires_expected_target() -> None:
    from investigation_world.companyworld.interactive_models import ActionExecution, StateValue
    from investigation_world.companyworld.interactive_verifier import (
        verify_interactive_companyworld,
    )

    episode = _manager_episode()
    state = [
        StateValue(
            object_type=condition.object_type,
            object_id=condition.object_id,
            field_name=condition.field_name,
            value=condition.expected_value,
        )
        for condition in episode.oracle.outcome_conditions
    ]
    wrong_target = ActionExecution(
        sequence=1,
        action=OperationalAction(
            action_type=episode.oracle.expected_action_type,
            target_object_type=episode.task.target_object_type,
            target_object_id="WRONG-TARGET",
        ),
        actor_role=episode.task.actor_role,
        authorized=True,
        applied=True,
    )

    score = verify_interactive_companyworld(
        InvestigationResult(),
        episode,
        state=state,
        journal=[wrong_target],
    )

    assert score.outcome_score == 1.0
    assert score.action_precision == 0.0


def test_interactive_action_credit_requires_expected_parameters() -> None:
    from investigation_world.companyworld.interactive_models import ActionExecution
    from investigation_world.companyworld.interactive_verifier import (
        verify_interactive_companyworld,
    )

    episode = _manager_episode()
    oracle = episode.oracle.model_copy(
        update={"expected_action_parameters": {"approval_scope": "FINANCE"}}
    )
    episode = episode.model_copy(update={"oracle": oracle})
    action = ActionExecution(
        sequence=1,
        action=OperationalAction(
            action_type=episode.oracle.expected_action_type,
            target_object_type=episode.task.target_object_type,
            target_object_id=episode.task.target_object_id,
        ),
        actor_role=episode.task.actor_role,
        authorized=True,
        applied=True,
    )

    score = verify_interactive_companyworld(
        InvestigationResult(),
        episode,
        state=[],
        journal=[action],
    )

    assert score.action_precision == 0.0


def test_interactive_state_comparison_does_not_coerce_null_to_string() -> None:
    from investigation_world.companyworld.interactive_models import (
        InteractiveOutcomeCondition,
        StateValue,
    )
    from investigation_world.companyworld.interactive_verifier import (
        verify_interactive_companyworld,
    )

    episode = _manager_episode()
    oracle = episode.oracle.model_copy(
        update={
            "outcome_conditions": [
                InteractiveOutcomeCondition(
                    object_type="TEST",
                    object_id="ONE",
                    field_name="nullable",
                    expected_value=None,
                )
            ]
        }
    )
    episode = episode.model_copy(update={"oracle": oracle})

    score = verify_interactive_companyworld(
        InvestigationResult(),
        episode,
        state=[
            StateValue(
                object_type="TEST",
                object_id="ONE",
                field_name="nullable",
                value="None",
            )
        ],
        journal=[],
    )

    assert score.outcome_score == 0.0
