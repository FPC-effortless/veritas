# Mechanistic operability assessment

Status: implemented as a bounded evidence-composition API. This is not a model
runner, an architecture adapter, a scientific qualification, or an independent
receipt verifier.

Mechanistic operability asks whether a model's intended mechanisms function,
preserve the right information, contribute causally to task outcomes, and
interact correctly. It is distinct from:

- **Mechanistic interpretability:** describing internal representations or
  computational pathways.
- **Mechanistic operability:** testing whether declared mechanisms perform
  their intended roles across the complete task path.
- **Mechanistic controllability:** deliberately manipulating a mechanism and
  obtaining repeatable, selective, reversible effects.

The contract composes existing TrainLab diagnostics. It does not introduce a
second activation-capture system or replace the existing state, intervention,
prediction-artifact, or Workbench APIs.

## Seven stages, six handoffs, eight dimensions

The chain has seven stages:

1. **Perception** — detect the relevant input or observation.
2. **Encoding** — transform it into the representation the mechanism expects.
3. **Storage** — commit the representation to the intended memory.
4. **Retention** — preserve it through time, interference, edits and distractors.
5. **Retrieval** — recover the correct item for the current query.
6. **Integration** — make retrieved information influence the computation that
   selects an answer or action.
7. **Execution** — produce the correct observable output or action.

Each adjacent handoff is a separate required finding:

    perception -> encoding -> storage -> retention -> retrieval -> integration -> execution

A system can pass the storage test but fail at retrieval, or retrieve the right
value while failing to integrate it into answer generation. The handoff records
make those breaks visible instead of treating the chain as one opaque score.
Stages and handoffs cannot be marked NOT_APPLICABLE.

The eight dimensions are assessed independently:

| Dimension | Evidence question | Useful experiment families |
| --- | --- | --- |
| Functional | Does the named operation execute as specified? | Write/read, update, deletion, reset and query conformance |
| Causal | Does controlled manipulation of the mechanism change the focal task outcome? | Ablation, state/activation patching, write omission, forced retrieval |
| Semantic | Is task-relevant meaning preserved rather than only vector similarity? | Exact answer scoring, held-out semantic probes, counterfactual fact edits |
| Temporal | Does the information remain usable at declared ages and after intervening context? | Fixed-age probes, distractor/noise sweeps, delayed retrieval |
| Selective | Does the mechanism select relevant information and reject distractors or wrong entities? | Relevant/irrelevant swaps, entity-confusion and absent-key controls |
| Compositional | Does it cooperate with other mechanisms on multi-step tasks? | Multi-hop binding, component knockout and pairwise composition |
| Computational | Is the mechanism practical within declared resource budgets? | Complete-call latency, FLOPs where measured, memory and synchronized device costs |
| Restorative | Can state be interrupted, snapshotted, restored and resumed without drift or cross-session damage? | Save/restore parity, peer isolation, restart and continuation tests |

These are evidence categories, not one scalar grade. In particular, a strong
functional result cannot compensate for missing causal evidence or a broken
retrieval-to-integration handoff.

## API

The module is standard-library only:

    from trainlab.mechanistic_operability import assess, verify_report

    report = assess(protocol)
    assert verify_report(report)

The protocol is a finite JSON-compatible mapping with exactly these top-level
keys:

- schema: trainlab.mechanistic-operability-input.v1
- protocol_version: a short protocol version string
- identity: exact model, source, configuration, checkpoint, adapter, dataset,
  ordered evaluation-panel and precision identity
- mechanism: a safe mechanism alias and its intended role
- stages: zero or more stage findings
- handoffs: zero or more adjacent handoff findings
- dimensions: zero or more dimension findings
- causal: causal-intervention evidence or null
- controllability: control evidence or null

### Identity binding

The identity object has:

- model_id: safe model alias, not a private checkpoint or customer identifier;
- source_sha256;
- configuration_sha256;
- checkpoint_sha256;
- adapter_sha256;
- dataset_sha256;
- panel_sha256: digest of the ordered, frozen evaluation panel;
- precision: the declared numerical precision.

The model ID, mechanism ID and protocol/precision tokens are restricted to
short safe aliases/tokens; they must not contain customer IDs, checkpoint paths
or other private identifiers. All six digest fields must be lowercase
64-character SHA-256 values. The module derives model_identity_sha256 from
model/source/configuration/checkpoint/adapter identity. Each positive or
contradictory finding must refer to that exact digest. Dataset and ordered-panel
identity are separately included in the full evaluation identity and in the
input hash.

### Stage, handoff and dimension findings

A stage finding has this shape:

    {
      "stage": "retrieval",
      "status": "SUPPORTED",
      "evidence_class": "NATIVE_CONTROLLED_EXECUTION",
      "evidence_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "model_identity_sha256": "<derived exact model identity digest>",
      "evaluation_identity_sha256": "<digest of full model/dataset/panel identity>",
      "rationale": null
    }

A handoff uses source and target instead of stage; a dimension finding uses
dimension. Only the seven declared stages, six adjacent edges and eight
dimensions are accepted. Duplicate and unknown identifiers fail closed.

Finding status is one of SUPPORTED, CONTRADICTED, UNKNOWN, UNSUPPORTED or
NOT_APPLICABLE. Evidence classes are:

- CONSTRUCTED_CONTROL — software fixtures and injected faults;
- OBSERVATIONAL_IMPORT — an existing trace, capture or report imported for
  inspection;
- NATIVE_CONTROLLED_EXECUTION — the pinned model and adapter were executed
  under a declared intervention protocol;
- INDEPENDENTLY_REPLAYED_NATIVE_EXECUTION — the native evidence was replayed
  independently against the same pinned identities.

Positive and contradictory findings require an evidence digest, evidence class,
exact model-identity digest and evaluation_identity_sha256 equal to the digest of
the full model/dataset/ordered-panel identity. UNKNOWN can be supplied with no
evidence or a complete evidence reference. UNSUPPORTED and NOT_APPLICABLE require a rationale
and cannot carry positive evidence. Missing rows are filled with UNKNOWN.

Only native controlled or independently replayed native evidence can establish
a stage, handoff or dimension for an OPERABLE verdict. Constructed and
observational findings remain visible, but are provisional. A stage or handoff
cannot be declared NOT_APPLICABLE: every link in the chain is part of the
claim. A dimension may be NOT_APPLICABLE only with a rationale, and then it
cannot contribute to an OPERABLE verdict.

### Causal evidence

The causal object distinguishes OBSERVED_EFFECT, NECESSITY and SUFFICIENCY
claims. A supported or contradicted record must bind:

- the targeted mechanism ID, exact model-identity digest and full
  evaluation_identity_sha256;
- a focal-outcome digest;
- baseline and targeted-intervention digests;
- sham and unrelated-control digests;
- the evidence class and originating receipt digest.

The presence of these references is a structural condition, not proof that the
upstream experiment actually implemented the named controls. A necessity claim
requires a valid necessity protocol (for example, a controlled removal or
ablation); a sufficiency claim requires a valid sufficiency protocol (for
example, a controlled insertion or patch). The assessor does not infer either
claim from a change in activations or predictions. Keep paired panel identity,
state/RNG resets, frozen-weight identity, full-answer scoring and collateral
outcomes in the upstream TrainLab experiment receipt.

The output reports non-native causal records as PROVISIONAL. A native
contradiction on the intended mechanism prevents an OPERABLE verdict. A native
causal contribution finding is mandatory for OPERABLE even when all other
findings are positive.

### Controllability is separate

The optional controllability object carries a native evidence receipt plus
separate hashes for:

- repeatability;
- target selectivity;
- reversibility;
- collateral/off-target outcomes.

A CONTROLLABLE result requires supported native evidence and at least two
declared repetitions. A one-shot perturbation, constructed-only test or
observational report is NOT_DEMONSTRATED. Native contradictory evidence is
reported as NOT_CONTROLLABLE. Controllability does not upgrade or downgrade the
separate operability verdict; both are returned.

## Verdict semantics

The overall verdict is deliberately weakest-link:

| Verdict | Meaning |
| --- | --- |
| OPERABLE | Every stage, handoff and dimension has native support, and the causal intervention has native support for the declared mechanism. |
| PARTIAL | Some native evidence exists, but at least one required finding or causal link is missing, unsupported, provisional or incomplete. |
| NOT_OPERABLE | Native evidence contradicts a required stage, handoff, dimension or causal contribution. |
| INCONCLUSIVE | There is not enough native evidence to establish or refute operability; constructed and observational evidence alone remain here. |
| UNSUPPORTED | The required stage/handoff/dimension surface is explicitly unsupported and no native evidence is available. |

The report includes individual findings, missing gaps, native contradictions,
evidence references and count-based coverage. Free-text rationale and intended
role inputs are hashed into the report rather than copied into its public
serialization; the report exposes only safe aliases, hashes and controlled
status fields. Counts are inventory only, not percentages or an aggregate score.

The overall verdict is a structural assessment over caller-declared evidence
classes. `provenance_verification` is always `NOT_VERIFIED` in this module:
valid-looking hashes and a declared native class do not authenticate an upstream
execution receipt or prove that the model performed the named operation. Do not
present `OPERABLE` as independently verified until a trusted native receipt
verifier and replay boundary is available (tracked separately in
NATIVE-OPERABILITY-ADAPTERS-001).

verify_report(report) recomputes the report's content hash. It detects changes
to the report after assessment, but a hash is not a digital signature, secure
timestamp, receipt-authenticity check or independent replay. Preserve the
original TrainLab receipts and verify them through their owning evidence
contracts. The module always sets scientific_qualification to NOT_QUALIFIED and provenance_verification to NOT_VERIFIED.

## Controlled experiment design

A useful operability campaign starts with a frozen model/checkpoint and one
task-specific mechanism hypothesis. Freeze the dataset, ordered panel, model
identity, adapter, precision, reset semantics, state/RNG handling, intervention
recipe, stopping rule and focal/collateral outcomes before looking at results.

For a memory mechanism, separate the following contrasts rather than treating
them as interchangeable:

1. **Availability:** normal history versus no relevant evidence.
2. **Write contribution:** normal write versus omitted or corrupted write.
3. **Retrieval:** normal decoder path versus declared forced-correct retrieval.
4. **Integration:** normal retrieved payload versus a matched intervention at
   the decoder's consumption boundary.
5. **Specificity:** focal donor/state patch versus sham and unrelated donor.
6. **Retention:** query at predeclared ages, with and without controlled
   interference.
7. **Restoration:** uninterrupted continuation versus snapshot/restore and
   independent peer restore.

Record exact answer or action outcomes and full-answer likelihood separately.
A changed activation is not a success; a lower-dimensional probe score does not
show that the native decoder used the representation. A correct prediction does
not prove that the named memory mechanism caused it. Preserve collateral harms,
unknown labels, missing arms and failed attempts.

This design composes with existing TrainLab surfaces:

- neural_capture for model-exposed activation capture and substitution;
- neural_campaign for original/edited/no-evidence, capture-only, sham, edited
  patch and unrelated-patch arms;
- intervention_comparison for paired focal and collateral answer outcomes;
- state_diagnostics for lifecycle, omitted-write and restore-isolation probes;
- memory_inspection for routing/write snapshots;
- neural_readers and neural_retention for held-out recoverability and fixed-age
  probes;
- answer-likelihood and dark-memory extensions remain separate proposals until
  their respective PRs are merged and verified.

Use model-specific adapters to bind actual COG, FACPA, CMT, SET or WD-1 internal
state to these reports. Do not claim architecture coverage because a generic
callback or synthetic store passed.

## Limits and next scientific gate

This module validates a declared evidence bundle's shape, content hashes and
cross-references. It does not call the upstream model or adapter, verify that a
receipt digest resolves to an authentic receipt, test that a callback performs
the named intervention, or inspect source code for bypass pathways. Evidence
class is a declaration by the caller until the upstream execution and replay
contracts independently establish it.

No private prompts, target answers, activation tensors, raw checkpoint bytes,
private IDs or customer identifiers belong in this public summary. Keep raw
research artifacts in their authorized evidence store and place only safe
hashes and references in a public report.

The next scientific step is separate from this implementation: build native
memory adapters, run matched real-data panels with capable attention and
non-attention baselines, and independently replay the focal/collateral
interventions. No COG, FACPA, CMT, SET or WD-1 operability finding is implied by
this software or its constructed unit tests.
