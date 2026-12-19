# Veritas evaluator capability expansion roadmap

**Programme:** EVAL-MAX-001  
**Tracking issue:** [#615](https://github.com/FPC-effortless/veritas/issues/615)  
**Status:** Active programme; initial CompanyWorld integrity slice implemented on a working branch. This document is an inventory and plan, not a qualification result.

## Objective

Increase the capability ceiling of every Veritas evaluator without inflating rewards, weakening qualification thresholds, or allowing one strong metric to conceal a material failure.

For each evaluator, "maximised" means it can:

1. distinguish correct, partially correct, incorrect, unsupported and ambiguous outputs;
2. accept defensible alternative strategies rather than enforcing a single reference trajectory;
3. verify claims against admissible evidence and exact state;
4. detect policy, authority, process, timing, side-effect and resource violations where its contract exposes them;
5. resist duplicate, contradictory, malformed, adversarial, reward-laundering and confidence-manipulation attacks;
6. measure calibration, abstention, uncertainty and out-of-distribution limitations;
7. give inspectable per-dimension/per-slice diagnostics rather than an opaque scalar;
8. bind results to exact environment, verifier, data, artifact and policy identities;
9. preserve reproducibility, provenance, privacy and sealed-evaluator boundaries; and
10. return PASS, FAIL, UNKNOWN or justified NOT_APPLICABLE without silently converting missing evidence into success.

Not every dimension applies to every verifier. Applicability must be stated in the evaluator contract and justified. The quality policy remains multidimensional; there is no universal weighted score that can average away a safety, privacy, evidence or authority failure.

## Repository inventory

The repository contains 351 Python source modules. A filename-level scan identifies 84 modules with evaluator-related names or responsibilities. The list below groups the main evaluator entry points and their neighboring test/evidence owners. It is a starting inventory: dynamic discovery and import/call-graph tracing remain part of Phase 2.

| Evaluator family | Primary implementation surfaces | Existing tests/evidence surfaces | Capability work |
| --- | --- | --- | --- |
| CompanyWorld fact/evidence | `companyworld/verifier.py`, `companyworld/models.py` | `tests/unit/test_companyworld.py`, `tests/unit/test_companyworld_evidence.py` | Claim integrity, evidence entailment, ambiguity, abstention, calibration, false-fact resistance |
| CompanyWorld interactive | `companyworld/interactive_verifier.py`, `benchmark/interactive_companyworld.py`, `companyworld/interactive_models.py` | `tests/unit/test_companyworld_interactive.py`, `tests/unit/test_companyworld_runtime.py` | Exact action identity, target/scope/parameter checks, unauthorized effects, state fidelity |
| CompanyWorld sequential | `companyworld/sequential_verifier.py`, `benchmark/sequential_companyworld.py`, `companyworld/sequential_models.py` | `tests/unit/test_companyworld_sequential.py`, `tests/unit/test_companyworld_sequential_namespacing.py` | Ordered transitions, delayed effects, prerequisites, approval scope, compensation and recovery |
| CompanyWorld dynamic | `companyworld/dynamic_verifier.py`, `benchmark/dynamic_companyworld.py` | `tests/unit/test_companyworld_dynamic.py` | Multi-case aggregation, deadlines, resource conflicts, handoffs, coupled consequences |
| ProjectWorld | `projectworld/verifier.py`, `projectworld/v2_verifier.py`, `projectworld/v2_qualification.py` | `tests/unit/test_projectworld.py`, `tests/unit/test_projectworld_v2.py`, `tests/unit/test_projectworld_v2_qualification.py` | Project-state invariants, dependency/sequence correctness, v2 qualification and failure attribution |
| Gold-10 task verifiers | `gold10/verifier.py`, `gold10/verifiers/*.py` | `tests/gold10/test_verifier.py`, `tests/gold10/test_replay.py`, per-task qualification tests | Per-task target identity, task-specific positive/negative controls, confidence-role inversion, evidence laundering |
| Gold-10 verifier qualification | `gold10_qualification/verifier/{compiler,models,report}.py` | `tests/gold10_qualification/verifier/*`, issue #365 | Keep task-by-task frozen identity and NOT_APPLICABLE semantics; do not borrow PASS across tasks |
| Generic verifier qualification | `qualification/verifier_suite.py`, `qualification/maturity.py` | `tests/unit/test_verifier_qualification_suite.py` | Full falsifier taxonomy, exact manifest/replay bindings, repeated replay consistency, alternative strategy acceptance |
| Exploit regression monitoring | `verifier_monitoring/{models,monitor}.py` | `tests/verifier_monitoring/test_monitoring.py` | Corpus applicability, exploit replay coverage, exact score parity, severity and regression history |
| Environment quality and maturity | `qualification/quality_scorecard.py`, `qualification/maturity.py`, `qualification/models.py` | `tests/unit/test_environment_quality_scorecard.py`, `tests/unit/test_verifier_qualification_suite.py` | Content-bound dimensions, evidence provenance, UNKNOWN handling and no scalar masking |
| Commercial SRE / voice | `commercial/sre_evaluation.py`, `commercial/voice_qualification.py`, `commercial/voice_qualification_core.py`, `qualification/sre.py` | `tests/unit/test_commercial_sre_evaluation.py`, `tests/unit/test_sre_qualification.py`, voice-specific tests | Endpoint correctness, operational safety, voice turn-taking, interruption, audio quality, privacy and buyer-safe reports |
| Operational and foundry reward | `operational/verifier.py`, `operational_world/diagnostics.py`, `foundry/reward.py`, `foundry/world_calibration.py` | operational-world, foundry and calibration tests | Reward contract validity, state/evidence consistency, task adequacy, source identity and failure diagnosis |
| Training value / training qualification | `training_value/diagnostic_sft.py`, `training_qualification/{engine,reverified}.py` | training-value and training-qualification tests/workflows | Matched controls, held-out transfer, contamination resistance, counterfactuals, run provenance and budget-normalised value |
| Calibration | `calibration/{fixtures,full_context}.py`, `qualification/projectworld_calibration.py`, `operational_world/calibration.py` | `tests/unit/test_model_calibration.py`, `tests/unit/test_calibration_composition.py`, `tests/unit/test_endpoint_calibration_privacy.py` | Calibration curves, subgroup/coverage slices, sharpness, selective risk, uncertainty and privacy |
| Trajectory re-verification | `trajectory/reverify/{batch,engine,models,native,operational}.py` | `tests/trajectory/reverify/*`, native/operational replay tests | Independent recomputation, exact artifact freshness, metadata integrity and drift |
| Observatory diagnostics | `observatory/trajectory_diagnostics/{engine,models}.py`, `observatory/capability_graph.py` | `tests/observatory/trajectory_diagnostics/*` | Attribution, causal comparisons, intervention sensitivity, confidence intervals and slice coverage |
| Capability science | `capability_science/{core,diagnostics,measurements}.py` | `tests/capability_science/*` | Measurement validity, sensitivity, statistical power, repeatability and counterfactual discrimination |
| TrainLab and Forge | `integrations/trainlab/{benchmark_adequacy,benchmark_execution}.py`, `integrations/forge/src/forge_data/quality_diagnostics.py` | TrainLab benchmark and Forge quality tests; PRs #609 and #611 | Benchmark adequacy, split integrity, native execution, carried-state isolation and full mode-specific re-scoring |

### Cross-cutting contracts already present

- The generic verifier qualification protocol defines 12 falsifier categories and requires content-bound fixtures and replay evidence. Missing categories or repetitions remain UNKNOWN.
- The Environment Quality Scorecard records independent dimensions and deliberately has no default scalar quality score. Evidence is matched to exact subject identities; public-only projections do not expose the existence or identity of private evidence.
- Exploit monitoring retains an append-only exploit corpus and blocks unresolved severe findings, missing target-version replays and score-parity failures.
- The Python quality ratchet fails closed on new Ruff/Mypy diagnostic fingerprints.
- The ecosystem guide already distinguishes executable software, observed evidence, scientific qualification and promotion authority.

These systems are strong foundations, not proof that every concrete evaluator is qualified. The generic suite's existence does not retrospectively qualify Gold-10, ProjectWorld, CompanyWorld or customer-specific verifiers.

## Current implementation slice: CompanyWorld scoring integrity

The active EVAL-MAX branch hardens the shared CompanyWorld verifier family:

- reject duplicate oracle fact targets instead of silently overwriting them in the verifier's fact map;
- use one strict value comparator that does not equate Boolean values with numeric values, does not coerce null into the string `"None"`, and rejects non-finite numeric equality;
- count repeated claims in precision and grounded-score denominators;
- exclude contradictory claims from correct predictions and surface duplicate/conflict counters in base, interactive and sequential results;
- award interactive action credit only when action type, target type, target ID and all oracle-declared parameters match;
- award sequential remediation credit only when the same full action identity matches.

Regression cases are being added for duplicate and contradictory claims, Boolean/numeric comparisons, null/string mismatch, wrong-target actions, and missing required parameters. The dynamic evaluator consumes the sequential result, so it inherits the underlying corrected fact and claim-integrity scoring; its portfolio-specific scoring still needs a separate contract audit.

This slice does not alter canonical Gold-10 scoring, generic qualification thresholds, private benchmark data, model weights, training, or deployment. Hosted CI and independent exact-head review remain separate gates.

## Work programme

### Phase 1 — scoring integrity

Finish CompanyWorld regression tests and inspect all call sites that consume verification result schemas. Audit the same classes of risk in ProjectWorld, Gold-10, operational and commercial verifiers: duplicate identifiers, silent dict overwrite, equality coercion, non-finite values, omitted evidence, wrong subject/target identity, action scope and counter resets.

### Phase 2 — complete evaluator inventory

For all 84 filename/role matches, record: importable entry point, caller(s), exact input/output schemas, evaluator and environment identity, data split, protected/private boundary, tests, evidence artifacts, policy version, known attacks and responsible workstream. Add call-graph discovery where a verifier is invoked under a less obvious name. Mark unreferenced or legacy evaluators rather than silently excluding them.

### Phase 3 — domain-specific attack batteries

Use domain-appropriate variants of the generic falsifier taxonomy. Add valid alternative strategies; partial progress; plausible false results; duplicated or contradictory claims; wrong but well-formed identities; stale or out-of-scope evidence; state mutation; time/order attacks; authority bypass; forbidden side effects; malformed artifacts; reward laundering; perturbations and adversarial cases. Never put private answer-bearing rows in public fixtures. Record a reasoned NOT_APPLICABLE result when a category is not represented by a contract.

### Phase 4 — diagnostic resolution

Where applicable, expose component and slice metrics: precision/recall, coverage, calibration, abstention, evidence support, process/authority violations, action/state outcome, timing, resource use, subgroup performance, uncertainty and confidence intervals. Add fault attribution and matched counterfactual checks to distinguish a real capability from a correlated proxy. Keep scientific inference separate from descriptive diagnostics.

### Phase 5 — replay, drift and cross-evaluator consistency

Bind replays to exact source/data/checkpoint/environment/evaluator/policy identities. Test repeatability and controlled perturbations. Detect score drift across versions without silently rewriting historical evidence. Compare shared subclaims across evaluators only where contracts align; preserve each subsystem as the authority for its own metric.

### Phase 6 — qualification and promotion

Run exact-head hosted CI, targeted and broader tests, privacy/security checks, and independent review. Missing or skipped evidence remains UNKNOWN. Verifier qualification, environment maturity, scientific qualification, Frontier usefulness, training value, release readiness and commercial qualification remain distinct gates. Never merge, deploy or promote solely because unit tests pass.

## Definition of done

The programme is complete only when:

- all evaluator entry points (including indirect and legacy paths) are inventoried;
- every active evaluator has a domain-specific capability/threat contract and test matrix;
- mandatory positive, alternative, negative and adversarial fixtures are replayable;
- reports expose their component evidence and all unknown/not-applicable dimensions;
- no aggregate can conceal a failed mandatory dimension;
- exact candidate, evaluator and data identities are preserved;
- all changes pass targeted and repository-level checks with independent exact-head review; and
- qualification claims are no broader than the completed evidence.

A completed code change, green CI, successful verifier qualification, scientific qualification and production release are different statements. Report them separately.
