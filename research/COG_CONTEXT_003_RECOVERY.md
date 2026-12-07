# CONTEXT-003: historical corpus and inference baseline recovery

Engineering receipt, not a new model-quality result. The archived package identifies [GitHub Actions run 46039004295](https://github.com/FPC-effortless/cdl-attention-experiment/actions/runs/46039004295) as the historical source. Independently checked the two recovered archives against their receipts: 19 code/receipt entries, all eight corpus payload hashes and the corpus manifest. Manifest SHA-256: `2955e5b6e772cf4539615b0585c1b522f7cf168c3c8e47c95b29dc97dda40c35`. The corpus uses UTF-8 byte IDs and comes from a historical partition of the upstream WikiText-103 training split. The official test is absent.

| Historical partition | Articles | Bytes | Articles longer than 3,072 bytes |
|---|---:|---:|---:|
| Train | 28,720 | 529,079,832 | 27,866 |
| Development | 282 | 5,029,466 | 274 |

## Reuse decision: not a holdout for the current checkpoints

The historical development set has 280 distinct normalized titles. Of those, 279 occur in the **eligible and ineligible combined** CONTEXT-002 training article set. More importantly, recomputing the exact seed-9301 CONTEXT-002 draw from its pinned current train artifact reproduced the archived draw SHA-256. Of 9,600 sampled windows, **90 exact 513-byte sequences** (512 inputs plus their final target byte) occurred in the same-title historical development article, across **73 titles**. This is an exact lower bound from the title-conditioned check, not an estimate of all overlap. Do not evaluate the current native checkpoint or the matched PREFIX-001 Transformer on this historical dev partition as if independent. Use the recovered corpus for historical reconstruction or a fresh fully matched fit with a separately audited held-out split. The live PREFIX-001 study already uses its separately audited LAMBADA development panel and does not need changing.

## Reuse decision: preallocated cache for future inference qualification

The recovery package records a comparison of dynamic concatenation with reserved single-owner KV storage for two untrained 17M attention configurations over 512, 2,048 and 3,072 bytes. Its FP32 CPU receipt shows zero tested prefill/decode logit differences, stable storage addresses and 96/96 identical greedy decode decisions. The receipt was checked; those six parity comparisons were not rerun for this note. The single-owner cache must be copied before a prefix is reused for branches. Re-test using trained checkpoints at the actual GPU precision and include reserve time, used versus allocated bytes, prefill and end-to-end request latency before reporting a speed or memory advantage. None of this changes the active PREFIX-001 fit or its numerical protocol. Private archive and raw document links are not published here.
