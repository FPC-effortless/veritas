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


## Frozen readers and controlled intervention campaign

`trainlab.neural_readers.fit_readers` fits a CPU linear classifier and
one-hidden-layer tanh classifier on frozen features. The only trained weights
are the diagnostic readers. Training and evaluation row IDs and declared
groups must be disjoint. Features are standardized on training rows only.
Both readers have a seeded shuffled-label control, a train-majority baseline,
and optional fully paired control features (for example, question-only).
A held-out score is closed-label recoverability, not native decoder competence.
An individual shuffle can leave labels unchanged, particularly on a tiny panel;
repeat declared seeds and use independent natural documents for inference.
The arithmetic work bound is a conservative screening heuristic, not a measured
wall-time or peak-memory guarantee. The caller must avoid running inside an
inference-mode context and supervise the recipe with a timeout.

`trainlab.neural_campaign.intervention_campaign` executes seven declared arms
on every required row: original, edited, no evidence, capture-only, sham,
edited patch and unrelated patch. Each callback runs after explicit caller
reset. The report retains errors and exact answers. A specific switch requires
a correct original answer, capture and sham parity, an edited-target response
under the edited patch, and no edited-target response under the unrelated patch.
Missing arms prevent a complete switch-rate claim. Cases without a correct
original answer are outside that switch denominator; separately inspect their
full outputs. This tests answer-level effects, not exact tensor/logit parity.
The adapter must bind the real state, weights, data, RNG and intervention recipe
to an existing TrainLab receipt. These orchestration callbacks are trusted;
the helper does not attest that the supplied callbacks implement the named arms.

For temporal retention, run the same frozen probe protocol at a predeclared
series of memory ages, holding panel IDs, split, class set and reader budget
constant; report individual stages, controls and coverage rather than declaring
a percentage of information lost from activation distance. Compare native
answer behavior and full-answer likelihood separately. Slot-conditioned and
question-conditioned captures require architecture-specific adapters.

The software tests use constructed fixtures only. No native FACPA, Atlas,
COG or LRC checkpoint has been executed in this branch's acceptance evidence.


## Representation alignment and temporal recoverability

`trainlab.neural_alignment.compare_representations` computes centered linear
CKA on a complete, ordered paired panel of frozen feature vectors. Different
feature widths are supported. Global scaling and orthogonal basis changes can
preserve this score; constant centered features yield INCONCLUSIVE rather than
a fabricated similarity. Bounds limit feature elements and Gram computation.
Use the same natural document/token positions, and retain capture specification,
model identities and group provenance. CKA is descriptive geometry, not proof
that two models have equivalent capabilities or compatible block interfaces.
Do not infer a repair from a high score. Pair this measurement with held-out
logits, actual task performance, block substitution and interface interventions.

`trainlab.neural_retention.memory_trajectory` compares centroid recoverability
at predeclared ages. All observed ages must use exactly the same train and
evaluation IDs, groups and labels; missing panels are reported as NOT_RUN.
When a common coordinate basis is declared, a reader fitted at the first age
is evaluated at every later age alongside a separately refitted reader. If
refitting succeeds but transfer fails, a change of accessible representation
is plausible; neither result establishes loss of semantic information or the
native decoder's use of it. A missing anchor disables fixed-reader transfer.
No interpolation, post-hoc age selection, or statistical qualification is
performed. Reuse natural examples and group-disjoint splits; repeat with
alternative readers and matched controls before drawing scientific conclusions.

The software controls cover orthogonal/scale/translation invariance, unequal
feature widths, constant representations, budget rejection, temporal sign
reversal and collapse, missing ages and changing labels. No native model
checkpoint is included.

```sh
python -m unittest discover -s integrations/trainlab/tests -p 'test_neural*.py'
```


## Local researcher quickstart and release gate

This development branch is not a production release. For controlled research
in a disposable environment with an existing trusted PyTorch installation,
check out the exact reviewed revision, then run from the repository root:

```sh
python -m pip install --no-deps -e integrations/trainlab
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python \
  integrations/trainlab/examples/qualify_neural_diagnostics.py \
  --json neural-local-acceptance.json
```

Use a new receipt path. The command fails if PyTorch or any new diagnostic
module cannot be imported, fewer than 25 controls are discovered, any test
fails or errors, or any test is skipped. It records the resolved module
source digests and runtime versions. LOCAL_CONTROLS_PASSED is limited to
constructed CPU controls, not production, security, GPU, model integration,
scientific or deployment qualification. Do not run this experimental branch
with production credentials or untrusted callbacks or checkpoints.

Start by using the offline capture-panel functions on authorized saved
observations. For native capture, explicitly put a trusted model in eval mode,
choose an output-bearing named module (not a hidden internal state), and use
a small input. For example, with an already loaded compatible PyTorch model:

```python
from trainlab.neural_capture import inspect_forward

# model and inputs are supplied by your existing model loader.
model.eval()
print([name for name, _ in model.named_modules() if name][:20])
# Replace the name with a valid tensor-output module in your model.
report = inspect_forward(
    model, lambda: model(inputs), module_names=["layers.0"],
    max_values=65536, max_calls=128,
)
print(report["capture_status"], report["invocations"])
```

The default capture budget is small intentionally. Select short contexts or
a specific tensor-producing module; do not blindly increase the budget.
Use adapter-level reset and deterministic replay, confirm capture/sham
parity, and store actual raw artifacts and checkpoint/data/code hashes in
TrainLab. The raw forward result is a tensor or model object and must not
be directly JSON serialized. Architecture-specific FACPA/COG memory writes,
slot reads, and custom state substitution remain unimplemented adapters.

Full release requires all required CI/security gates, exact-head independent
review, clean installation, a mandatory PyTorch acceptance run on the
supported target version, and representative native checkpoint evaluation
with parity, resource overhead and failure-path measurements. The local
acceptance command must not replace these gates.


## Numerical regression acceptance

Centered linear CKA subtracts a reference row before normalization and
centering. Constant feature columns therefore contribute exact zeros rather
than arithmetic mean residue. A constant representation on either side remains
INCONCLUSIVE with a null similarity. This also removes large constant offsets
before rescaling a small varying signal.

Paired pathway distances use stable Euclidean norms and independently scaled
mantissas/exponents for relative distances. Exact equal vectors report zero.
When a positive relative L2 cannot be represented in binary64, the per-case
relative_l2 is null and relative_l2_underflow is true. The stage retains the
number of observations and relative_l2_underflow_cases, and reports a null
mean rather than silently omitting cases. If a positive aggregate rounds to
zero, mean_relative_l2_underflow is true and the mean is null. Absolute L2
remains available in each case. Consumers must distinguish null from zero.

Centroid scoring uses Euclidean rather than squared Euclidean distance; the
ranking is mathematically equivalent but avoids squaring tiny differences.
The no-skips acceptance command requires at least 25 controls, including six
regressions for constant decimal features, tiny variation under a large offset,
small and subnormal distances, unrepresentable ratios/means, and centroid
separation. The dedicated CI installs the declared TrainLab PyTorch extra
(torch >=2.15,<2.16 plus NumPy); a passing legacy 2.10 local run is not proof
of acceptance on the declared runtime. No GPU or native checkpoint
qualification is implied.
