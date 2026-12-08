"""Constructed regression checks for provider resource coverage, not billing evidence."""

import pytest

from investigation_world.observatory import (
    CallableModelProvider,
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
)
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


def _cell() -> LongitudinalCell:
    return LongitudinalCell(
        world=WorldRef(world_id="test", version="v1"),
        scenario=ScenarioRef(scenario_id="test", seed=1),
        model=ModelSpec(provider="test", model_id="model"),
        harness=HarnessSpec(harness_id="test", version="v1"),
        verifier=VerifierSpec(verifier_id="test", version="v1"),
        time_snapshot="test",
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
