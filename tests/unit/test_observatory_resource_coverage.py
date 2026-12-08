"""Constructed regression checks for provider resource coverage, not billing evidence."""

import pytest

from investigation_world.observatory import (
    CallableModelProvider,
    CompanyWorldJSONAgentHarness,
    HarnessSpec,
    LongitudinalCell,
    ModelResponse,
    ModelSpec,
    ProviderSession,
    ProviderSessionSummary,
    ProviderUsage,
    ScenarioRef,
    VerifierSpec,
    WorldRef,
    providers,
)
from investigation_world.observatory.execution import provider_budget_report
from investigation_world.observatory.models import ExecutionSpec
from investigation_world.observatory.providers import _provider_usage

RATES = {"input_cost_per_million": 2.0, "output_cost_per_million": 4.0}


@pytest.mark.parametrize(
    "raw",
    [None, {}, [], {"input_tokens": 12}, {"total_tokens": True},
     {"total_tokens": -1}, {"total_tokens": "12"}, {"total_tokens": None}],
)
def test_missing_or_malformed_usage_is_not_measured_zero(raw):
    usage = _provider_usage({"usage": raw}, RATES, chat=False)
    assert usage.total_tokens_available is False
    assert usage.cost_basis == "unknown"


@pytest.mark.parametrize("chat", [False, True])
def test_reported_zero_is_distinct_from_unavailable(chat):
    keys = ("prompt_tokens", "completion_tokens") if chat else (
        "input_tokens", "output_tokens"
    )
    usage = _provider_usage(
        {"usage": {keys[0]: 0, keys[1]: 0, "total_tokens": 0}},
        RATES,
        chat=chat,
    )
    assert usage.total_tokens_available is True
    assert usage.total_tokens == 0
    assert usage.cost_basis == "configured_token_rates"
    assert usage.cost == 0.0


@pytest.mark.parametrize(
    "rates",
    [{}, {"input_cost_per_million": 2}, {**RATES, "output_cost_per_million": -1},
     {**RATES, "output_cost_per_million": float("nan")},
     {**RATES, "output_cost_per_million": True}],
)
def test_unavailable_pricing_is_not_free_inference(rates):
    usage = _provider_usage(
        {"usage": {"input_tokens": 100, "output_tokens": 50}},
        rates,
        chat=False,
    )
    assert usage.total_tokens_available is True
    assert usage.total_tokens == 150
    assert usage.cost_basis == "unknown"


def test_configured_estimate_is_labeled_not_billed():
    usage = _provider_usage(
        {"usage": {"prompt_tokens": 100, "completion_tokens": 50}},
        RATES,
        chat=True,
    )
    assert usage.total_tokens == 150
    assert usage.cost_basis == "configured_token_rates"
    assert usage.cost == pytest.approx(0.0004)


def test_explicit_total_without_split_counts_cannot_price():
    usage = _provider_usage({"usage": {"total_tokens": 12}}, RATES, chat=False)
    assert usage.total_tokens_available is True
    assert usage.total_tokens == 12
    assert usage.cost_basis == "unknown"


def _cell(*, model=None, execution=None) -> LongitudinalCell:
    return LongitudinalCell(
        world=WorldRef(world_id="test", version="v1"),
        scenario=ScenarioRef(scenario_id="test", seed=1),
        model=model or ModelSpec(provider="test", model_id="model"),
        harness=HarnessSpec(harness_id="test", version="v1"),
        verifier=VerifierSpec(verifier_id="test", version="v1"),
        time_snapshot="test",
        execution=execution or ExecutionSpec(),
    )


def _session(usages):
    queue = iter(usages)

    def invoke(request):
        usage = next(queue)
        if isinstance(usage, Exception):
            raise usage
        return ModelResponse(request_id=request.request_id, usage=usage)

    return ProviderSession(_cell(), CallableModelProvider("test", invoke))


def _metered(tokens=10, cost=0.01, basis="adapter_reported"):
    return ProviderUsage(
        total_tokens=tokens, cost=cost, total_tokens_available=True, cost_basis=basis
    )


def test_session_complete_totals_require_all_attempts_metered():
    session = _session([_metered(), _metered(20, 0.02)])
    session.generate("one")
    session.generate("two")
    summary = session.summary()
    assert summary.attempts == 2
    assert summary.failed_calls == 0
    assert summary.token_metered_calls == summary.cost_metered_calls == 2
    assert summary.complete_total_tokens == 30
    assert summary.complete_cost == pytest.approx(0.03)


def test_missing_usage_invalidates_complete_totals():
    session = _session([_metered(), ProviderUsage()])
    session.generate("one")
    session.generate("two")
    summary = session.summary()
    assert summary.total_tokens == 10  # compatibility subtotal
    assert summary.token_metered_calls == summary.cost_metered_calls == 1
    assert summary.complete_total_tokens is None
    assert summary.complete_cost is None


def test_failed_attempt_is_counted_and_request_identity_not_reused():
    session = _session([_metered(), RuntimeError("constructed failure"), _metered()])
    session.generate("one")
    with pytest.raises(RuntimeError, match="constructed failure"):
        session.generate("two")
    session.generate("three")
    summary = session.summary()
    assert summary.attempts == 3
    assert summary.calls == 2
    assert summary.failed_calls == 1
    assert [row.call_index for row in summary.call_records] == [0, 2]
    assert summary.complete_total_tokens is None
    assert summary.complete_cost is None


def test_mixed_cost_bases_do_not_produce_complete_cost():
    session = _session([_metered(), _metered(basis="configured_token_rates")])
    session.generate("one")
    session.generate("two")
    summary = session.summary()
    assert summary.complete_total_tokens == 20
    assert summary.cost_metered_calls == 2
    assert summary.complete_cost is None


def test_legacy_receipts_do_not_retroactively_claim_coverage():
    session = _session([_metered()])
    session.generate("one")
    legacy = session.summary().model_dump()
    for key in (
        "attempts", "failed_calls", "token_metered_calls", "cost_metered_calls",
        "complete_total_tokens", "complete_cost",
    ):
        legacy.pop(key)
    for record in legacy["call_records"]:
        record["usage"].pop("total_tokens_available")
        record["usage"].pop("cost_basis")
    restored = ProviderSessionSummary.model_validate(legacy)
    assert restored.complete_total_tokens is None
    assert restored.complete_cost is None
    assert restored.attempts is None
    assert restored.call_records[0].usage.cost_basis == "unknown"


def test_explicit_zero_cost_rates_are_valid():
    usage = _provider_usage(
        {"usage": {"input_tokens": 100, "output_tokens": 50}},
        {"input_cost_per_million": 0, "output_cost_per_million": 0},
        chat=False,
    )
    assert usage.cost == 0
    assert usage.cost_basis == "configured_token_rates"


@pytest.mark.parametrize(
    "tokens,cost,token_status,cost_status",
    [
        (10, 0.01, "within_reported_limit", "within_reported_limit"),
        (11, 0.02, "exceeded", "exceeded"),
        (None, None, "unknown", "unknown"),
        (0, 0.0, "within_reported_limit", "within_reported_limit"),
    ],
)
def test_budget_report_distinguishes_unknown_and_exceeded(
    tokens, cost, token_status, cost_status
):
    from investigation_world.observatory.execution import provider_budget_report
    from investigation_world.observatory.models import ExecutionSpec

    session = _session([
        ProviderUsage(
            total_tokens=tokens or 0,
            total_tokens_available=tokens is not None,
            cost=cost or 0.0,
            cost_basis="adapter_reported" if cost is not None else "unknown",
        )
    ])
    session.generate("test")
    report = provider_budget_report(
        ExecutionSpec(token_budget=10, cost_budget=0.01), session.summary()
    )
    assert report["token_budget"]["status"] == token_status
    assert report["cost_budget"]["status"] == cost_status
    assert report["hard_enforcement"] is False


def test_unrequested_budget_is_not_compliance_claim():
    from investigation_world.observatory.execution import provider_budget_report
    from investigation_world.observatory.models import ExecutionSpec

    report = provider_budget_report(ExecutionSpec(), _session([]).summary())
    assert report["token_budget"]["status"] == "not_requested"
    assert report["cost_budget"]["status"] == "not_requested"


def test_live_default_rates_are_missing_not_free(tmp_path):
    from investigation_world.observatory.live import CompanyWorldLiveRunConfig

    config = CompanyWorldLiveRunConfig(
        model_id="test",
        public_bundle=tmp_path / "public.json",
        oracle_bundle=tmp_path / "oracle.json",
    )
    assert config.input_cost_per_million is None
    assert config.output_cost_per_million is None
    explicit = config.model_copy(
        update={"input_cost_per_million": 0.0, "output_cost_per_million": 0.0}
    )
    usage = _provider_usage(
        {"usage": {"input_tokens": 1, "output_tokens": 1}},
        explicit.model_dump(),
        chat=False,
    )
    assert usage.cost_basis == "configured_token_rates"


@pytest.mark.parametrize(
    "chat,input_key,output_key",
    [
        (False, "input_tokens", "output_tokens"),
        (True, "prompt_tokens", "completion_tokens"),
        (True, "input_tokens", "output_tokens"),
    ],
    ids=["responses", "chat", "chat-fallback"],
)
@pytest.mark.parametrize(
    "input_count,output_count,total",
    [(100, 50, 0), (100, 50, 149), (100, None, 99), (None, 50, 49)],
    ids=["zero-total", "below-split-sum", "input-only", "output-only"],
)
def test_contradictory_total_retains_numbers_but_has_unknown_coverage(
    chat, input_key, output_key, input_count, output_count, total
):
    raw = {"total_tokens": total}
    if input_count is not None:
        raw[input_key] = input_count
    if output_count is not None:
        raw[output_key] = output_count
    usage = _provider_usage({"usage": raw}, RATES, chat=chat)
    assert usage.total_tokens == total
    assert usage.input_tokens == (input_count or 0)
    assert usage.output_tokens == (output_count or 0)
    assert usage.total_tokens_available is False
    if input_count is not None and output_count is not None:
        assert usage.cost == pytest.approx(0.0004)
        assert usage.cost_basis == "configured_token_rates"
    else:
        assert usage.cost_basis == "unknown"


@pytest.mark.parametrize(
    "chat,raw,expected_total,expected_basis",
    [
        pytest.param(
            True,
            {
                "prompt_tokens": 1259,
                "completion_tokens": 55,
                "completion_tokens_details": {"reasoning_tokens": 165},
                "total_tokens": 1479,
            },
            1479,
            "configured_token_rates",
            id="grok-separate-reasoning-total",
        ),
        pytest.param(
            False,
            {
                "input_tokens": 100,
                "output_tokens": 50,
                "input_tokens_details": {"cached_tokens": 80},
                "output_tokens_details": {"reasoning_tokens": 20},
                "total_tokens": 150,
            },
            150,
            "configured_token_rates",
            id="responses-details-already-in-components",
        ),
        pytest.param(
            True,
            {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "prompt_tokens_details": {"cached_tokens": 80},
                "completion_tokens_details": {"reasoning_tokens": 20},
                "total_tokens": 150,
            },
            150,
            "configured_token_rates",
            id="chat-details-already-in-components",
        ),
        pytest.param(
            False, {"input_tokens": 100, "total_tokens": 100}, 100, "unknown",
            id="plausible-input-only",
        ),
        pytest.param(
            True, {"completion_tokens": 50, "total_tokens": 50}, 50, "unknown",
            id="plausible-output-only",
        ),
        pytest.param(True, {"total_tokens": 12}, 12, "unknown", id="chat-total-only"),
        pytest.param(
            False,
            {"input_tokens": True, "output_tokens": 50, "total_tokens": 50},
            50,
            "unknown",
            id="malformed-component-is-not-a-measured-count",
        ),
    ],
)
def test_legitimate_totals_and_detail_conventions_remain_available(
    chat, raw, expected_total, expected_basis
):
    # Grok fixture: official deferred-chat-completions example has separate reasoning.
    # OpenAI cache/reasoning details are subsets and must not be counted twice.
    usage = _provider_usage({"usage": raw}, RATES, chat=chat)
    assert usage.total_tokens_available is True
    assert usage.total_tokens == expected_total
    assert usage.cost_basis == expected_basis


@pytest.mark.parametrize("total", [None, -1, "150", True])
def test_malformed_explicit_total_is_not_replaced_with_component_sum(total):
    usage = _provider_usage(
        {"usage": {"input_tokens": 100, "output_tokens": 50, "total_tokens": total}},
        RATES,
        chat=False,
    )
    assert usage.total_tokens == 0
    assert usage.total_tokens_available is False
    assert usage.cost == pytest.approx(0.0004)
    assert usage.cost_basis == "configured_token_rates"


@pytest.mark.parametrize("chat", [False, True], ids=["responses", "chat"])
def test_adapter_session_reports_contradictory_usage_as_unknown(monkeypatch, chat):
    input_key, output_key = (
        ("prompt_tokens", "completion_tokens") if chat else ("input_tokens", "output_tokens")
    )

    def fake_post(url, payload, *, headers, timeout_s):
        return {
            "output_text": "constructed output",
            "choices": [{"message": {"content": "constructed output"}}],
            "usage": {input_key: 100, output_key: 50, "total_tokens": 0},
        }, 0.01

    monkeypatch.setattr(providers, "_json_post", fake_post)
    monkeypatch.setenv("VERITAS_CONSTRUCTED_API_KEY", "constructed")
    adapter = (
        providers.OpenAICompatibleChatProvider("test", base_url="https://example.invalid")
        if chat else providers.OpenAIResponsesProvider(api_key_env="VERITAS_CONSTRUCTED_API_KEY")
    )
    execution = ExecutionSpec(token_budget=100, cost_budget=0.001)
    cell = _cell(
        model=ModelSpec(provider=adapter.provider_id, model_id="model", config=RATES),
        execution=execution,
    )
    session = ProviderSession(cell, adapter)
    response = session.generate("constructed request")
    summary = session.summary()
    report = provider_budget_report(execution, summary)

    assert response.output == "constructed output"
    assert (summary.input_tokens, summary.output_tokens, summary.total_tokens) == (100, 50, 0)
    assert summary.attempts == summary.calls == 1
    assert summary.failed_calls == 0
    assert summary.call_records[0].usage == response.usage
    assert summary.token_metered_calls == 0
    assert summary.complete_total_tokens is None
    assert report["token_budget"] == {
        "limit": 100, "complete_amount": None, "status": "unknown"
    }
    assert summary.cost_metered_calls == 1
    assert summary.cost == summary.complete_cost == pytest.approx(0.0004)
    assert report["cost_budget"]["status"] == "within_reported_limit"
    assert report["cost_bases"] == ["configured_token_rates"]
    assert report["hard_enforcement"] is False


def test_one_contradictory_call_invalidates_session_token_coverage():
    usages = [
        _provider_usage(
            {"usage": {"input_tokens": 100, "output_tokens": 50, "total_tokens": total}},
            RATES,
            chat=False,
        )
        for total in (150, 0)
    ]
    session = _session(usages)
    session.generate("valid total")
    session.generate("contradictory total")
    summary = session.summary()
    report = provider_budget_report(ExecutionSpec(token_budget=200), summary)
    assert (summary.input_tokens, summary.output_tokens, summary.total_tokens) == (200, 100, 150)
    assert summary.attempts == summary.calls == 2
    assert summary.failed_calls == 0
    assert summary.token_metered_calls == 1
    assert summary.complete_total_tokens is None
    assert report["token_budget"]["status"] == "unknown"
    assert summary.cost_metered_calls == 2
    assert summary.complete_cost == pytest.approx(0.0008)


@pytest.mark.parametrize("total,exhausted", [(0, False), (149, True)])
def test_frozen_harness_keeps_legacy_numeric_budget_behavior(total, exhausted):
    usage = _provider_usage(
        {"usage": {"input_tokens": 100, "output_tokens": 50, "total_tokens": total}},
        RATES,
        chat=False,
    )
    session = _session([usage])
    session.generate("constructed request")
    cell = _cell(execution=ExecutionSpec(token_budget=100))
    harness = CompanyWorldJSONAgentHarness()
    assert harness.version == "1"
    assert harness._budget_exhausted(cell, session, started=0.0) is exhausted
    assert provider_budget_report(cell.execution, session.summary())["token_budget"][
        "status"
    ] == "unknown"


@pytest.mark.parametrize("has_coverage", [False, True], ids=["legacy", "pre-correction"])
def test_historical_contradictory_receipt_is_not_rewritten(has_coverage):
    historical = {
        "provider_id": "test", "model_id": "model", "model_snapshot": "historical",
        "calls": 1, "input_tokens": 100, "output_tokens": 50, "total_tokens": 0,
        "cost": 0.0004, "latency_s": 0.01,
        "call_records": [{
            "request_id": "CONSTRUCTED-historical", "call_index": 0, "latency_s": 0.01,
            "usage": {"input_tokens": 100, "output_tokens": 50, "total_tokens": 0,
                      "cost": 0.0004},
        }],
    }
    if has_coverage:
        historical.update({
            "attempts": 1, "failed_calls": 0, "token_metered_calls": 1,
            "cost_metered_calls": 1, "complete_total_tokens": 0, "complete_cost": 0.0004,
        })
        historical["call_records"][0]["usage"].update({
            "total_tokens_available": True, "cost_basis": "configured_token_rates",
        })
    restored = ProviderSessionSummary.model_validate(historical)
    assert restored.model_dump(exclude_unset=True) == historical
    assert restored.complete_total_tokens == (0 if has_coverage else None)
