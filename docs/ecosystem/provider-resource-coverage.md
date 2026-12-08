# Observatory provider resource coverage

This additive change to the existing Observatory provider session differentiates
unavailable measurements from actual zeros. It does not change the frozen
CompanyWorld harness execution or verifier semantics.

## Reading a session receipt

`metadata.provider_session` in the existing `CapabilityRun` includes:

| Field | Meaning |
| --- | --- |
| attempts | Calls initiated in this session, including unsuccessful calls |
| failed_calls | Attempts without an accepted response record |
| token_metered_calls | Accepted responses with an available total-token measurement |
| cost_metered_calls | Accepted responses with an explicit cost basis |
| complete_total_tokens | Total for all attempts, or null if coverage is incomplete |
| complete_cost | Sum for all attempts with a single non-unknown basis, or null if unavailable or mixed |

Zero attempts has an empty sum of zero. Historical receipts without these
fields retain null coverage, not retrospective claims of completeness.
Existing numeric totals and response records remain for compatibility; they
must not be treated as complete measurements without checking the new fields.
Failed attempts have no invented token usage, latency or charge. Attempt indices
are not reused after a failed call within the same session.

For the OpenAI Responses and OpenAI-compatible chat adapters, token counts are
accepted only as nonnegative integers. A missing total can be derived when both
input and output counts are available. Missing or malformed telemetry is not
reported as measured zero. A cost estimate is available only with both valid
token components and explicit finite nonnegative configured input/output rates.
Zero rates are valid when deliberately configured. An unpriced response does
not establish free inference. A configured token-rate estimate is not billing
evidence and does not model cache discounts or other provider charges.

Custom adapters can set `ProviderUsage.total_tokens_available=True` and
`cost_basis="adapter_reported"` when they actually have the respective
measurements. The declared basis is not an independent attestation of cost or
currency. Subprocess adapters without usage telemetry remain unmetered.

## Live pricing and observed budget report

The live Python configuration and CLI now leave input/output rates absent by
default. Explicit zero rates remain valid. This changes the model-config
identity for new live runs with omitted rates compared with old zero defaults;
historical runs are not rewritten or silently merged into the new cohort.

Each newly completed execution also records
`metadata.provider_budget_report`. Requested token and cost limits are reported
as `within_reported_limit`, `exceeded`, or `unknown` when measurements are
incomplete. Unrequested limits are `not_requested`. Equality is within the
reported limit. The cost report retains the observed cost bases and does not
certify currency, billing, or hard enforcement. The report covers only the
current provider session, not retries across scheduler jobs, tool costs or
the entire research campaign. A within-limit report is not a qualification
or success verdict.

## Evidence and compatibility boundary

This is per-session descriptive accounting. It does not aggregate retries of
whole scheduler jobs, establish authenticated provider/checkpoint identity,
meter accelerator work, or independently attest reported token counts. Failed
sessions that never produce a CapabilityRun are not persisted by this change.
No monetary currency conversion or billing comparison is implied.

The existing v1 harness uses legacy numeric totals as soft stop conditions;
this proposal deliberately does not change that version's execution semantics.
A future separately versioned budget-aware harness must consume the coverage
fields, stop or mark budget compliance unknown for unmetered responses, and
record the full attempted workload across scheduler retries. It must not treat
a successful outcome with unknown cost as evidence of a cost advantage.
No benchmark identity or release version is changed.

Run the constructed resource-accounting regression checks:

```bash
python -m pytest tests/unit/test_observatory_resource_coverage.py
```

These tests check software behavior, not real endpoint cost, capability transfer,
or commercial qualification.
