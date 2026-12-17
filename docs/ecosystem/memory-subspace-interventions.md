# Memory subspace inspection and directional donor patches

This complements the existing memory inspection and conditional retention
spectra. It consumes the right singular vectors (rows) and descending
singular values of a caller-declared fixed transition at one horizon.
Neither helper loads a checkpoint or mutates a model.

## Inspect a contrast

```python
from trainlab.memory_subspaces import inspect_subspaces, patch_subspace

spec = {
    "singular_values": horizon_report["singular_values"],
    "right_vectors": horizon_report["right_singular_vectors_by_row"],
    "threshold": 0.5,
    "margin": 1e-10,
}
report = inspect_subspaces(paired_bank_difference, **spec)
patch = patch_subspace(recipient_bank, donor_bank, band="stable", **spec)
```

Each bank and contrast is a rectangular slot-by-feature list. The complete
right basis must be orthonormal within the stated FP64 tolerance. Inputs
must be finite bounded FP64-compatible values. Oversized panels or
normalization that erases a nonzero component are rejected. Choose the
threshold and margin prospectively; the displayed 0.5 is an example, not
a learned or scientifically qualified cutoff.

The stable band contains singular values above threshold + margin; the
vulnerable band contains values below threshold - margin. Adjacent singular
values separated by no more than margin are grouped transitively. Any such
group crossing the cutoff region stays in the boundary band. This prevents
a split between nearly degenerate singular directions; it is a declared
numerical convention, not a bound on SVD estimation error.

For a contrast X and right-basis row matrix V, the coefficients are VX.
Band initial L2 fraction is norm((VX)_band)/norm(X). Band conditional gain
is norm((diag(s)VX)_band)/norm(X). Within-band gain uses the initial band
norm as denominator. These are magnitude ratios, not additive percentages:
the squares of the initial fractions sum to approximately one. Conditional
gains depend on the supplied singular spectrum, not on a new execution of
the model. The report retains reconstruction error and flags detected
underflow of weighted components with null dependent gains. Zero contrast
is inconclusive; numerical zero is not exact erasure.

## Directional donor patches

A patch adds the orthogonal projection of donor minus recipient into the
selected stable or vulnerable band. Boundary directions are not patched.
The returned bank is new CPU FP64 data. Empty, zero or excessively rounded
patches are INCONCLUSIVE and do not return a usable bank. The helper checks
the realized FP64 change against the intended change, but does not validate
native state insertion, the subsequent model's behavior or changes in
other carried state. Casting the bank back to a model's dtype needs a
separate numerical check. No GPU execution is performed.

Use untouched, sham, full-bank donor, stable and vulnerable controls.
Stable and vulnerable patches can differ in rank and norm; neither is
a matched causal control for the other. For scientific conclusions,
predeclare independent natural evidence pairs, compare rank- and
norm-matched random subspaces and measure complete native answer behavior
and likelihood on held-out documents. A fixed-coefficient band gain is
not semantic recoverability. Live routing, write targets and upstream
interactions can regenerate state differences. Bind all source, checkpoint,
dataset, initial state and intervention identities in TrainLab evidence.
Never publish private model weights, state captures or datasets without
authorization.

Nine constructed tests cover orthogonal projection, rotated bases,
near-degenerate groups, zero/invalid inputs, subnormals and rounding loss.
Declared-runtime CI runs on Python 3.11 and 3.13 with no skips. A model-
specific engineering preflight and trained-checkpoint or GPU qualification
remain separate acceptance boundaries. The arithmetic work cap is not a
measured wall-time or peak-memory guarantee.
