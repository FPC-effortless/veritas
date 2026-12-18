# Native streaming diagnostic catalog

`trainlab.causal_streaming` extends the existing research-diagnostics Workbench.
Provide trusted callbacks for initializing and advancing native carry, a full-prefix
reference execution, serializing/restoring carry, and exposing evaluation weights.
Callbacks return actual tensor/state trees, not size claims. Use `StreamPlan` and
`stream_diagnostics(plan)` with the Workbench's identity and budget contracts.

Five independent checks cover chunk/reference output parity, future-token prefix
causality, serialized carry identity and peer isolation, actual unique tensor
storage at declared boundaries, and evaluation weight immutability. A failure,
missing callback, incomplete attempt, or nonfinite result must not be accepted.

State supports plain dictionaries with string keys, lists, tuples, bounded scalar
leaves and dense PyTorch tensors. Tensor storage is deduplicated by device and
allocation, including backing storage for views. Scalar and Python overhead,
temporary allocations, allocator reservations, external state, training memory,
and serving throughput are not included. The adapter must expose all carry.
The reference must represent independent full-prefix execution; shared kernels
or algorithms mean this is not an independent mathematical implementation.
The hash is a typed logical state digest, not an alias-topology equivalence proof.
Use only locally produced trusted snapshots, and safe model-specific loading.
Tolerance and panel size are declared by the caller; a finite panel cannot prove
global causal correctness, memory bounds or long-range recall.

Run through TrainLab engineering diagnostics before scientific training. These
checks are not quality qualification or authorization for compute spend; release
and adequacy contracts still apply.
