# Verified training intelligence — research intake and product development proposal

Date: 2026-12-08. Status: proposed; no new training or benchmark results. Scope: Veritas 0.11.0, architecture-neutral training and evaluation. This is an extension of the [North Star](../veritas-north-star.md), not a replacement for its contracts.

## Research inputs and evidence boundary

- Charlie O'Neill, “Head of Model Training: A Primer On Key Concepts In AI Research” (user-supplied interview transcript): pretraining, supervised mid-training on agent traces, verifiable post-training, generator–verifier asymmetry, policy lag, sequence/logit distillation, context compaction, training and inference economics, hardware co-design. The interview's estimates of industry compute allocation and conjectures about particular labs are not established product requirements.
- “Is This the End of Uniform Transformer Computation” (user-supplied explanatory transcript), discussing [Mixture-of-Recursions](https://arxiv.org/abs/2507.10524): shared weights, adaptive depth, causal routing versus training-only sequence-wide allocation, memory/throughput tradeoffs. Do not extrapolate its model-specific results to Veritas or other models. Veritas should measure adaptive computation rather than implement a particular neural architecture.
- Derived proposals below are original product design recommendations, not claims that these features have shipped. Do not redistribute the full transcripts, private benchmark cases, customer data, or restricted teacher outputs.

## Product principle

Veritas is a verified capability foundry: independently measure whether a policy improves on held-out operational worlds, and produce trace-derived, rights-cleared training assets for external learners. Preserve the seven existing verifier dimensions (outcome, state, constraints, side effects, process, efficiency, evidence). The environment and verifier remain independent of learner and teacher architecture. Forge owns pinned dataset inputs; TrainLab owns execution records; Veritas owns operational truth, verification and qualification. Do not add a model-training engine merely to duplicate an external trainer.

## P0 — Verified mid-training and distillation asset pipeline

Extend existing ExpertTrajectory, ExpertiseAssessment, DemonstrationSet, PreferencePair, TrainingRecipe, TrainingExample and TrainingBundle interfaces rather than inventing parallel stores. First inventory their actual implementation and schema versions.

For each candidate rollout: capture immutable environment/version, capability contract, split, task ID, policy/checkpoint identity, harness/tool versions, source trace hash, verifier version, verification outcome, artifact hashes, rights/licence scope and parent lineage. Separate agent-visible observations/actions from evaluator-only fields. Include only training-authorized split content; never derive training examples from private IID/OOD/adversarial evaluation assets. Keep failed traces for diagnostics or explicitly labeled preference examples, not expert SFT targets.

Offer independently qualified export recipes:
1. Supervised trajectory mid-training: observable problem, action/observation sequence and verified result; remove hidden evaluator data. Retain authentic recovery trajectories when they independently pass invariants.
2. Sequence distillation: rights-cleared teacher outputs and externally verified results. Teacher status is not proof of quality.
3. Optional distribution distillation: teacher logits or top-k probabilities only when legitimately available; record tokenizer/version, temperature, support/truncation and missing mass. Never reconstruct or pretend to have unavailable logits. Use compatible vocabularies or an explicit tested alignment; no silent cross-tokenizer KL.
4. Preferences and RL/VOPSD: contrast verified success with matched failures, preserving source and task identity; export reward components and hard-gate status. Do not reward formatting or teacher imitation as substitutes for correct state.

Deduplicate by trace and task lineage; track task coverage, source diversity, difficulty, recovery, provenance, consent and licence. Curate a measured mix rather than recursively treating all generated data as ground truth. Split by world/lineage to avoid near-duplicate leakage. Pin a reproducible manifest, hash the payload and make rejected examples auditable without revealing hidden truth.

Acceptance: deterministic export from pinned traces; no oracle fields or held-out lineage; no unlicensed samples; deliberately corrupted artifacts and spoofed success rejected; exact sample-to-trace provenance; independent verifier replay; external trainer smoke import. Capability improvement requires real held-out transfer, not a successful export.

## P0 — Rollout receipts and policy lag

Post-training is an inference-heavy workload. Add versioned rollout receipts to the existing trace boundary where missing: behavior policy checkpoint and version, rollout start/end, environment and harness identity, generation config, token counts (when available), tool calls, execution time, verifier time, observed compute/cost and telemetry source; mark unavailable measurements explicitly. For multi-policy episodes record identity per segment. Keep evaluator internals private.

At trainer ingestion, record target/current policy identity and update index. Report policy lag (update-index difference only when comparable), elapsed age, completion/timeout rates, rejected and wasted rollouts, and usable samples per unit cost. A configurable trainer-side staleness gate may accept, quarantine or regenerate; do not enforce a universal lag threshold or claim timestamps alone establish on-policy correctness. Preserve behavior log-probabilities when permitted and needed by the algorithm; stale samples must not be silently passed off as current-policy samples. Let the learner own off-policy correction.

Acceptance: replay/version consistency; mixed checkpoint trajectories flagged; missing behavior identity cannot be represented as fresh; lag threshold and quarantine tests; trace receipt round-trip; externally measured training-throughput and sample-use reports.

## P1 — Cost-quality frontier and adaptive computation evaluation

Build on Selective Agency, existing efficiency dimension and the buyer-facing test-time-compute question. Evaluate the same agent/harness at predeclared low/medium/high budgets, and an adaptive policy where supported. Budgets can include model tokens, tool calls, elapsed time, and optionally model-reported internal steps or measured accelerator compute. Do not infer internal recursion depth from generated token count. Test genuinely simple/no-op cases alongside difficult multi-stage tasks, paired state changes and recovery cases. Treat a legitimate refusal or no-op as success when the task contract requires it.

Use fixed task distributions, randomized order, multiple independent seeds and paired comparisons. Separate prefill, generation, tool latency and verifier time where observable; report cache/batch settings and actual billed or measured costs separately from estimated costs. Primary endpoint: invariant-qualified success rate, by domain and difficulty. Secondary: cost per verified success = total run cost (including failures/retries) / count of qualified successes; report undefined if zero successes. Report p50/p95 latency, failure categories, total cost and quality–cost Pareto front. No cost-only reward can excuse a safety or state failure.

Any adaptive policy or budget controller must use only prefix-available observations at decision time. Prohibit using future actions, evaluator labels, held-out results or full-trajectory ranks as live routing inputs. Report fixed versus adaptive compute distributions and actual observed budget violations. Measure end-to-end benefit, not theoretical skipped layers.

Acceptance: same task manifest and frozen verifier across arms; no hidden truth leakage; budget and failure accounting exact; paired uncertainty intervals; success noninferiority margin predeclared before comparing cost; no product claim until real endpoint runs support it.

## P1 — Verifier economics and reward integrity

Use the generator–verifier asymmetry: where possible choose operational tasks with difficult solutions but independently checkable native artifacts and state transitions. Instrument verifier latency and cost, replay determinism and false-accept/false-reject rates using reviewed good, bad and adversarial trajectories. Stress reward hacking: final-state-only repairs that violate trajectory invariants, partial execution, fabricated evidence, redundant actions and action-name matching without real artifact modification.

Keep outcome/state/evidence and hard constraint failures visible separately. Efficiency is secondary to qualified success. Preserve the existing native artifact checks and independent hidden state. Measure verifier cost relative to rollout cost and verify that faster verification does not reduce discrimination.

Acceptance: frozen verifier challenge corpus; native-state spoof rejection; failed hard invariants cannot be outweighed by efficiency reward; evaluator-only artifacts inaccessible to the policy; reproducible reward breakdown.

## P1 — Context compaction and durable agent work

Use persistent worlds and existing trace/event reconstruction to compare full-history, ordinary truncation, summary compaction, and supported external-memory harnesses under matched budgets. Test operational tasks that span sessions: approval authority, changed facts, stale evidence, dependency history and handoffs. Reconstruct ground truth independently of the agent's summary. A compacted observation is not hidden truth.

Measure verified outcome, preservation of necessary constraints and evidence provenance, correction uptake, forgotten obligations, side effects, token/latency/cost, and restoration across sessions. Include adversarial contradictory records and unrelated distractors. Test compaction only when the harness supports it; report unsupported variants rather than fabricating results.

Acceptance: identical world event history across arms; no oracle-fed summaries; snapshot/restoration replay; failure analysis for lost and stale facts; held-out long-horizon transfer.

## P2 — Verified consolidation and continual capability acquisition

A successful expensive rollout can yield reusable demonstrations, verified intermediate artifacts, procedures and recovery examples. Preserve parent hashes, rights, scope, prerequisites and independent check results. In formal mathematics or code domains, external proof checkers/unit tests are optional verifier adapters; these are not claims that all operational judgments are formally decidable.

Compare base policy, ordinary verified SFT and curated consolidation under matched training and rollout budgets. Evaluate new held-out capability, prior capability retention, cross-domain transfer, cost per qualified success and regressions on frozen challenge sets. No learning from the evaluation split. Roll back or quarantine candidate policy on predeclared regression gates. Keep training model weights and deployment promotion under the external trainer/release process.

## Delivery order and evidence gates

- Phase 1: inventory schemas and instrumentation; implement smallest compatible P0 extension with migration tests and rights/leakage gates. Freeze a training export and receipt protocol before running an external trainer.
- Phase 2: use existing qualified SRE and CompanyWorld surfaces (training-authorized variants only for training; frozen private packs only for authorized evaluation). Run real model endpoints at matched budgets; verify native artifact outcomes and report confidence intervals.
- Phase 3: extend to compaction and consolidation trials only after baseline receipt, verification and export fidelity are established.
- Commercial packaging: verified trajectory bundles, reward-ready environments, cost-quality scorecards, long-horizon reliability reports and longitudinal regression evaluation. Portability stays vendor-neutral; HUD/Prime integrations remain optional adapters.
- Release gate: no version bump or shipped capability claim from this proposal; no modification of frozen benchmark identities; no hidden oracle exposure; all relevant CI and independent replay must pass before promotion.

## First implementation work order

Start with a trace-to-training-export and rollout-accounting gap audit. Identify existing fields and tests; implement only missing fields. Deliver schema migration, deterministic fixtures, leakage and malformed-receipt tests, real endpoint receipts and a versioned export manifest. Separate engineering smoke tests from actual capability or commercial qualification. The first scientific comparison should use the same qualified training/evaluation partition and budget protocol, report invariant-qualified success and cost per success, and explicitly label absent telemetry. 
