# Semantic discovery, matched interventions and local microscope

This layer complements the neural pathway, retention, memory and weight
inspection APIs. It does not automatically discover a complete neural circuit,
train an architecture, or certify model repairs.

| API | Purpose |
| --- | --- |
| trainlab.subspace_discovery.discover_subspace | Fit a supervised discriminative feature subspace on train-only class means; evaluate on held-out groups with random and shuffled-label controls. |
| trainlab.subspace_discovery.matched_directional_controls | Construct target and seeded random donor patches with matched subspace rank and realized FP64 L2 norm. |
| trainlab.repair_controls.assess_repair | Screen a proposed intervention against focal benefit, sham parity, control benefit and collateral damage. |
| trainlab.repair_controls.inspect_subspace_gradients | Measure gradient magnitude projected into a supplied orthonormal slot basis. |
| trainlab.neural_microscope.build_microscope | Inspect pinned local JSON reports in a standalone expandable offline page. |

## Discover a candidate information-bearing subspace

```python
from trainlab.subspace_discovery import discover_subspace

report = discover_subspace(train_rows, held_out_rows, rank=1, seed=17)
```

Each row has id, group, label and a finite feature vector. Row and group
identities must be disjoint across train/evaluation, with known evaluation
classes. Feature coordinates must match. Choose rank and seed before seeing
the evaluation outcomes. The fit uses class-mean differences and train-only
reference subtraction, scaling and centering. The report retains the fitted
basis and the transformation needed to apply it. Degenerate or rank-ambiguous
fits withhold their scores. Shuffled labels and random rank-matched directions
are comparison controls; a single shuffle is not a significance test.
Repeat independent seeds and natural document groups. This is a supervised
closed-label probe, not unsupervised concept discovery or native decoder use.

## Construct matched causal intervention arms

```python
from trainlab.subspace_discovery import matched_directional_controls

controls = matched_directional_controls(
    recipient_bank, donor_bank, basis_rows=slot_basis, seeds=[17, 29, 43],
)
```

Here the basis acts across bank rows, not feature columns. A discovery basis
over flattened features cannot be used as a slot-space basis without a
separately validated mapping. The random arms project the same donor contrast
into a seeded orthonormal basis of the same rank, then rescale to the target
patch norm. The full panel is withheld if a projection is empty or a realized
norm/patch error fails its FP64 tolerance. A norm-matched random patch can
amplify an otherwise small projection: this is a diagnostic control, not a
claim of realistic natural memory content. Check the actual native cast,
insertion, state reset, untouched/sham and full-donor parity before using
the patches in a model. The function does not execute the model.

## Assess repairs and training geometry

```python
from trainlab.repair_controls import assess_repair, inspect_subspace_gradients

screen = assess_repair(
    observed_rows, required_ids=planned_ids,
    min_focal_gain=0.1, max_collateral_damage=0.01,
)
gradient_report = inspect_subspace_gradients(captured_cpu_gradient, basis_rows=slot_basis)
```

Repair rows contain id, slice (focal or collateral), target, baseline, sham,
candidate and control. Both slices must exist; missing outcomes are explicitly
inconclusive, sham mismatch fails, and a candidate must exceed the declared
focal gain and beat the control while respecting conditional collateral damage.
No baseline-correct collateral observations means damage cannot be assessed.
This screens supplied observed answers, not statistical generalization,
confidence bounds, or whether the intervention executed. Require held-out
evaluation, predeclared thresholds, verified checkpoint and intervention
identity, repeated independent runs and resource receipts before claiming
repair efficacy.

Gradient inspection consumes an actual captured CPU gradient tensor. It
measures projected and residual L2 fractions, not gradient influence on the
eventual objective or an optimizer update. Zero gradients are inconclusive
for relative geometry. Pair with actual optimizer and parameter trajectories,
loss gradients, controlled training ablations and native checkpoint lineage.
No automatic retraining or parameter surgery is performed here.

## Local private report inspection

```sh
python -m trainlab.neural_microscope \
  --report /authorized/local/retention.json RETENTION_SHA256 \
  --report /authorized/local/repair.json REPAIR_SHA256 \
  --authorized-local-only --output /authorized/local/microscope.html
```

The local viewer checks exact SHA256 pins, bounds source bytes and node counts,
rejects duplicate/nonfinite JSON, escapes imported text, uses no scripts or
external resources and refuses to overwrite an output. The generated HTML
embeds the report values: keep it within authorized private storage. It does
not sanitize private information or authenticate report authors. Existing
public-authorized portable diagnostic bundles remain a separate workflow.
This is a structured report viewer with expandable objects/arrays, not a
live model debugger, graph visualization engine or hosted collaborative UI.

## Acceptance and remaining boundaries

Seventeen constructed regression controls cover held-out isolation, constant
features, subnormal signals, matched random patches, true autograd observations,
repair decisions, missing evidence, and private report rendering/integrity.
Dedicated CPU CI uses the declared PyTorch extra on Python 3.11 and 3.13,
without skips. Native trained checkpoints, GPU profiling, full circuit
discovery, architecture mutation/training orchestration and production
deployment qualification remain separate work. Do not publish private
research artifacts in this public repository.
