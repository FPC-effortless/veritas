# Memory bank and weight-space inspection

These inspection helpers complement the existing state-diagnostics,
prediction-artifact and research workbench contracts. They are not a new
execution or qualification authority, and do not load arbitrary checkpoints.

## Weight-space inspection

`trainlab.weight_inspection.inspect_parameters(model, parameter_names=...,
reference=..., spectral_names=...)` consumes explicitly selected named CPU
parameters of a trusted PyTorch model. Names, shapes and dtypes must agree for
a reference comparison. It reports exact zero element/row/column counts,
nonfinite counts, approximate mean, RMS, L2 norm, range, optional normalized
singular values and numerical rank, stable rank, exact changed element count
and stable relative parameter change. Shared parameters follow PyTorch
named_parameters deduplication. This measures selected weights, not dead
activations, semantic dimensions or learned knowledge.

Spectra are computed only for requested 2D matrices within a separate SVD
work bound. The normalized singular values are relative to the reported
input_max_abs; machine-tolerance rank is a numerical rank, not semantic
rank. Exact zeros are distinct from tiny positive values. An unrepresentable
positive relative change is null with an underflow flag. RMS underflow is
also explicit. Nonfinite tensors withhold dependent statistics and mark the
report INCONCLUSIVE. Caller owns the checkpoint identity, eval/freeze
discipline and concurrency. The work caps are screening limits, not process
memory limits or guaranteed runtimes.

```python
from trainlab.weight_inspection import inspect_parameters

names = [name for name, _ in model.named_parameters()]
report = inspect_parameters(
    model, parameter_names=names,
    reference=initialized_model,
    spectral_names=selected_address_matrix_names,
)
```

For a large model, partition named parameters into declared bounded panels,
preserve omissions and bind each panel to the same checkpoint and comparison
identity. Never infer all-model coverage from a partial selection.

## Routing and memory-write inspection

`trainlab.memory_inspection.inspect_routing` requires a complete declared
row-ID panel. A row has id, bank, head, direction and a nonnegative finite
probability vector whose mass sums to one within 1e-6. It measures entropy,
top-slot ties, mean slot mass, zero-mass slots, effective slots of the mean,
and explicit same-bank overlap comparisons. It refuses logits, unnormalized
write strengths and cross-bank coordinate comparisons. The caller can provide
head-specific and mixed read/write probabilities, but must declare the
distinction. A positive average mass that underflows is not counted as an
unvisited slot.

```python
from trainlab.memory_inspection import inspect_routing, inspect_write

routing = inspect_routing(
    rows, required_ids=planned_ids, comparisons=paired_route_ids,
)
write = inspect_write(
    before_bank, after_bank, protected_slots=planned_protected_slots,
)
```

inspect_write compares paired rectangular slot-by-feature snapshots in the
same basis. Exact changed-slot counts, stable L2 and max absolute differences
are retained; any changed protected row gives FAILED. A no-protection arm
is NOT_APPLICABLE for the protection claim. Snapshot equality does not imply
semantic retention, and overlap does not prove collision or interference.
Compare causal behaviors under normal, sham, protected and matched random
intervention arms. For native adapters, verify unchanged weights, unmodified
output/carry parity and restore isolation before claiming instrumentation
validity. Persist checkpoint, code, data, precision, slot/bank coordinates
and intervention identities using existing TrainLab receipts.

## Next acceptance boundaries

Fourteen constructed controls cover probability mass validation, entropy,
head overlap, tiny-positive routing mass, protected writes, malformed and
nonfinite inputs, spectral rank, exact-zero dimensions, reference comparison
and subnormal/underflow behavior. The CPU workflow exercises the declared
PyTorch extra on supported Python versions without skipped tests.

A separate private adapter can bind these APIs to actual research
architectures. Public tests contain no private architecture, checkpoint or
dataset. Native model-specific engineering parity, learned-checkpoint
evaluation, semantic probes, causal intervention efficacy, training and GPU
qualification remain separate gates. No trained research-model performance
claim follows from these helpers.
