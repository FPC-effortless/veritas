# Neural pathway investigation: research expansion

This extends the [diagnostic roadmap](diagnostic-roadmap.md) and reuses the
existing TrainLab, Forge, Veritas and Research Lab boundaries. It does not
create a separate evidence authority or qualify any native architecture.

## First implemented slice

`trainlab.neural_pathway.paired_pathway` consumes a frozen, complete ID
panel of original/edited evidence pairs and ordered capture stages. It records
per-case L2 and relative L2 distances, exact paired answer success, unchanged
answers and an optional no-evidence control. It reports missing channels
explicitly. Relative L2 is distance divided by the larger vector norm (zero
when both are zero); it is not percent information retained. Compare only
matching coordinates within a stage; comparing magnitude across different
representations requires care. TESTED denotes measurement coverage, not
correctness. A complete zero-accuracy panel is not a pass on model competence.

`frozen_centroid_probe` is a bounded nearest-centroid reader with disjoint
declared train/evaluation groups, deterministic ties, held-out accuracy and
a train-majority baseline. This is a cheap representation readout, not a
linear regression probe, proof of causal utilization or semantic independence.
Do not use evaluation labels for selecting layers, hyperparameters or
thresholds. Capture the same declared feature location from independent
documents; compare with question-only, randomized-label and ordinary attention
controls using separate frozen protocols.

Both APIs are standard-library only; reports bind supplied inputs by SHA256
but do not attest model identity or execution. Store checkpoint, tokenizer,
configuration, input, capture specification, adapter, precision and raw
artifact digests in the existing TrainLab receipt; use Forge for split identity
and Research Lab to link evidence. Do not export private examples or weights.
Use the outer recipe timeout and resource accounting. Constructed unit tests
are software controls only, not native model evidence.

```sh
python -m unittest discover -s integrations/trainlab/tests -p test_neural_pathway.py
```

## Expansion backlog (not implemented by this slice)

| Priority | Owner | Capability | Acceptance evidence |
| --- | --- | --- | --- |
| P0 | TrainLab | Model-specific opt-in hooks, state snapshots, layer/slot/time capture and capture budget | Native frozen checkpoint parity with instrumentation off; shape, dtype, sample and checkpoint binding; no mutation |
| P0 | TrainLab | Held-out linear/MLP, slot-specific and question-conditioned probes | Independent group split, no-evidence and shuffled-label controls, uncertainty; compare train-only selection and fresh evaluation |
| P0 | TrainLab / Veritas | Counterfactual state and activation patching, forced retrieval, ablation and full-answer likelihood | Matched edited/original/no-evidence histories, sham and unrelated-state controls, focal rescues and collateral harm |
| P0 | Research Lab | Checkpoint inventory, remote heartbeat, resume integrity and missing-receipt triage | Provider receipts, atomic artifact manifest, checksums, lossless resume with actual sampler/RNG/optimizer state |
| P0 | Forge | Natural paired evidence edits, document-group split, edit validity and shortcut audit | Independently reviewed examples, matched unedited control, disjoint documents and aliases |
| P1 | TrainLab | Layer alignment, expert contribution and block-interface recovery | Frozen teacher/student capture, matched held-out logits and quality, block swap or joint recovery and compute accounting |
| P1 | TrainLab | GPU profiling, compiled/eager parity, streaming and restore equivalence | Device-synchronized prefill/decode, allocated/reserved/peak/persistent state, exact or justified tolerance, independent repeated runs |
| P1 | Research Lab | Budget-aware cross-provider scheduling and portable checkpoint handoff | Authorized provider APIs, actual quota observations, no duplicate jobs, interrupted-run recovery; no quota evasion |
| P1 | Veritas | Quality and cost frontier with real task suites | Matched parameter/data/compute arms, seeds, native inference measurements and separate claim gates |
| P1 | Research Lab | Hypothesis ledger and bounded experiment selection | Explicit predicted signatures, competing hypotheses, CPU-first diagnostics, cost bounds, stop rules and unresolved statuses |
| P2 | TrainLab / Research Lab | Layer/slot/trajectory visualization and linked failure browser | Accessible mobile offline reports, raw-artifact drilldown, sampled projection clearly distinguished from causal evidence |
| P2 | Veritas | Cross-component interface contracts and integration ablations | Disabled/sham components, preserved baseline quality, native state isolation, end-to-end latency and failure propagation |

## First native campaign

Freeze existing memory-model checkpoints. Use natural held-out document edits,
exact answer likelihood including full vocabulary/sequence scoring, the same
cases across arms, independent document grouping, and a matched conventional
attention baseline. Capture immediately after evidence, after intervening
context, at retrieval and before answer generation. Separate representation
change, held-out recoverability, forced-correct retrieval and autonomous output.
Do not interpret small vector distance as loss of semantic information. Do
not launch new training until the cheap frozen-checkpoint checks identify
which explanations remain plausible, except where training is itself the
preregistered discriminating control. Retain failures and missing receipts.

This is a design and first offline implementation, not a completed native
campaign. No private checkpoints, data, metrics, or provider credentials are
part of this public contribution.

## Optional native capture and activation substitution

`trainlab.neural_capture.inspect_forward` executes a caller-provided synchronous
forward under no_grad on an explicitly eval-mode PyTorch model. It captures
selected named module outputs as independent bounded CPU vectors, with shape,
dtype, device and invocation index. It can replace a selected invocation output
with a caller-provided detached tensor matching shape, dtype and device. A missing
invocation or unapplied patch is INCONCLUSIVE. Hooks are removed even on failure.
Only dense real floating tensor module outputs are supported; internal state not
exposed as a module output requires a model-specific adapter. The value budget
limits recorded elements, not peak memory or full forward compute.

For a frozen counterfactual campaign, run an uninstrumented baseline first,
then capture-only, a sham same-history patch, the edited-history patch and an
unrelated-history control. Require baseline/capture parity and explicit reset of
model state and RNG for every arm. Do not infer that a changed answer is correct
or that a representation is necessary merely because it is sufficient under a
patch. Model side effects are not rolled back; the raw returned model result is
not a JSON receipt. Do not run concurrent forwards or export private activations.
Attach authorized capture vectors and exact prediction artifacts to TrainLab
receipts; use existing intervention-comparison for paired focal/collateral scores.

The optional test suite checks actual small PyTorch module execution when torch
is installed. A skipped test is not native validation, and the small fixture is
an engineering control rather than evidence about FACPA, COG or Atlas.

```sh
python -m unittest discover -s integrations/trainlab/tests -p 'test_neural*.py'
```
