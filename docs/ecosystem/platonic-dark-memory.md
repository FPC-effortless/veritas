# Platonic representation and dark-memory diagnostics

This implementation adds bounded offline scoring to TrainLab. It consumes
frozen observations supplied by a trusted adapter; it does not execute models,
capture private state, validate adapter honesty, or qualify scientific claims.

## New APIs

- `trainlab.neural_platonic.calibrated_cka`: paired centered linear CKA plus a
  seeded empirical row-correspondence null. The null permutes both axes of the
  candidate Gram matrix. Report the raw CKA, null mean/SD and empirical
  p-value. The p-value is conditional on this permutation scheme and panel;
  it is not a universal significance test or proof of semantic convergence.
- `trainlab.neural_platonic.local_neighborhood_alignment`: per-example
  k-nearest-neighbor Jaccard overlap across unequal feature widths, with a
  seeded row-correspondence null. Ties resolve by panel order. Use identical
  examples and natural document groups across architectures.
- `trainlab.neural_platonic.dark_memory_evidence`: five conjunctive levels:
  trace retained, diagnostic recoverability, native address correctness,
  causal correct-source use and functional correct answer. Causal and
  functional levels require capture/sham parity, wrong-source rejection,
  no-evidence rejection and unrelated-record preservation. Missing fields are
  INCONCLUSIVE; failed controls do not silently become successes.

All APIs return `scientific_qualification=NOT_QUALIFIED`. They are descriptive
and evidence-aggregation primitives, not inferential certification.

## Usage

```python
from trainlab.neural_platonic import (
    calibrated_cka, local_neighborhood_alignment, dark_memory_evidence,
)
cka = calibrated_cka(rows, required_ids=panel_ids, permutations=999, seed=41)
knn = local_neighborhood_alignment(rows, required_ids=panel_ids, k=10,
                                   permutations=999, seed=41)
ladder = dark_memory_evidence(case_evidence, required_ids=case_ids)
```

Rows for geometry contain `id`, `group`, `reference`, and `candidate`.
Dark-memory rows contain the five level booleans and a `controls` mapping.
Use separate panels for each stage and cohort; do not pool unlike tasks,
tokenizers, layer locations or capture definitions.

## Scientific protocol

1. Freeze checkpoint, tokenizer, source, configuration, adapter, precision,
   prompt, dataset and capture-spec hashes in the TrainLab receipt.
2. Use document/alias-group-disjoint splits and exact-value counterfactuals.
   Keep the query and recent context fixed while editing one historical fact.
3. Capture evidence encoding, post-write state, delayed state, pre-query state,
   native read, decoder input and output distribution. Missing stages remain
   missing; do not interpolate.
4. Report calibrated CKA and local-neighborhood agreement independently at
   each matched stage. Include same-arm, cross-arm, unrelated-task and
   shuffled-correspondence controls. Correct for searching across many layers
   or stages in the preregistered analysis; this helper does not do that.
5. Score the dark-memory ladder independently. A diagnostic probe is
   recoverability only. Native addressing, causal patching and unrestricted
   answer correctness need their own controls and receipts.
6. SET must pass a nearby competence gate before delayed-memory claims.
   Retain failed cases, missing receipts, wrong-source substitutions and
   bystander corruption. Do not promote claims from aggregate scores alone.

## Limits

The permutation procedures do not implement aggregation-aware correction for
layer searches, group-blocked permutations, confidence intervals or multiple
testing correction. They must not be used as a substitute for a preregistered
inferential plan. The geometry helpers require PyTorch, already an optional
TrainLab dependency. The dark-memory scorer only checks declared booleans; an
independent reviewer must inspect raw outputs, interventions and receipts.

Run the local controls with:

```sh
python -m unittest integrations/trainlab/tests/test_neural_platonic.py
```

A passing constructed-fixture suite is software evidence only. It is not a
native COG, COG-BIND, FACPA, SET, CMT or Nexus experiment.
