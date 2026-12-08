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

### Contradictory totals and provider conventions

An explicit total below the sum of the available valid input/output counts is
not an available total-token measurement. For example, input 100, output 50,
total 0 preserves those numeric fields but sets `total_tokens_available=False`.
The response still succeeds; the session records the call, excludes it from
`token_metered_calls`, and sets `complete_total_tokens=null`. A requested token
budget is then `unknown`, not `within_reported_limit`. The same rule applies
when only one valid component is present and already exceeds the total.

This is a lower-bound consistency check, not a universal equality requirement:

- [OpenAI Chat Completions][openai-usage] defines total as prompt plus completion;
  cache and reasoning detail fields are already included in their components.
- [Grok's compatible chat example][grok-usage] reports prompt 1,259, completion 55,
  reasoning 165 and total 1,479. Its total legitimately exceeds the two top-level
  components. Such totals remain accepted, and nested detail counts are not
  blindly added again.

A nonnegative total without component counts remains available. A missing total
can still be derived from both valid components under the existing adapter
contract; an explicit contradictory or malformed total is never silently replaced
with that sum. The generic adapter does not infer unreported provider-specific
categories or independently verify provider telemetry.

Configured-rate cost estimates remain independent: valid components and rates
still produce the same labeled estimate even when total-token coverage is unknown.
This preserves the estimate's narrow basis; it does not validate the contradictory
total, price separately accounted reasoning, or establish a provider charge.
Legacy numeric totals and cost, frozen v1 soft-stop behavior, receipt schemas,
and previously stored receipts are unchanged. No historical report is rewritten.

[openai-usage]: https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create
[grok-usage]: https://docs.grok.com/developers/advanced-api-usage/deferred-chat-completions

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
