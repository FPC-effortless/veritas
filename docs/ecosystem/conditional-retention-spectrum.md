# Conditional retention spectra

The TrainLab retention-spectrum API measures conditional linear propagation
of an initial bank difference under a coupled prediction-error update.
It complements temporal readers, routing inspection and causal interventions;
it does not replace a model's behavioral evaluation.

## Contract

For actual unmasked write coefficients alpha, define
p = alpha / max(sum(alpha), 1e-12), with the denominator floor matching the
supported FACPA coupled-delta recurrence. For fixed targets and coefficients,
a slot mask D produces the transition A = I - (D alpha) p^T. The accumulated
operator at horizon h is A_h ... A_1. In particular, protected rows suppress
writes but do not renormalize the original prediction address.

```python
from trainlab.retention_spectrum import retention_spectrum

report = retention_spectrum(
    captured_alpha,
    horizons=[0, 32, 128, 512],
    protected_slots=[],
    contrasts=[
        {"id": "evidence-edit", "difference": paired_bank_difference},
    ],
)
```

The alpha panel must contain the actual write strengths (including gates),
not normalized routing probabilities in place of those strengths. Every
contrast is a slot-by-feature difference in the same coordinate basis.
Horizon zero represents the initial bank. Output singular values descend
from largest to smallest. Right singular vectors are stored as rows in the
matching order; degenerate singular subspaces have nonunique bases. The
reported contrast gain is the ratio of propagated to initial L2 magnitude
(Frobenius norm for a matrix). A zero initial contrast has null gain.
Positive computed gains that round to zero are flagged when detectable.
A numerically zero singular value or propagated contrast is not proof of
mathematical exact erasure; finite-precision cancellation, extreme dynamic
range and conditioning limit these measurements.

The returned quantities are conditional on subsequent coefficients AND write
targets being identical. They are not the full neural network Jacobian,
mutual information, semantic recoverability, or learned specialization.
A live-model contrast can contain newly generated differences and must be
reported separately. Gains can exceed one, particularly with masks, and
must not be clipped to percentages.

## Reproduction and admission

Use an authorized frozen model, capture actual per-step alpha and targets,
check instrumentation-off/on equality, and compare the conditional operator
to the native recurrence on the same input difference. Bind capture, bank
coordinate system, checkpoint, data, code, precision and intervention
identities with existing TrainLab receipts. Measure both fixed-coefficient
and live-model propagation. For learned retention, use held-out natural
evidence contrasts, independent group splits, matched random directions and
behavioral readouts. Repeat across seeds, examples, banks and checkpoints;
a single initialized model is only an engineering baseline.

The work and output caps restrict analyzed matrix sizes, not total process
memory, runtime or GPU use. The implementation runs CPU FP64 arithmetic;
the source does not load checkpoints. Eight constructed tests cover exact
overwrite, protected-address semantics, fixed-coefficient recurrence,
subnormal contrasts, invalid input and spectral budgets. The declared-runtime
CI runs on Python 3.11 and 3.13 without skips. Native model, scientific,
accelerator and deployment qualification remain separate. Private FACPA
source, data and checkpoint artifacts are not published by this PR.
