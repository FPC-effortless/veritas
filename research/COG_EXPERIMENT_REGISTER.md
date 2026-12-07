# COG experiment register: binding, revision, and execution

Part of the [joint research index](PUBLIC_RESEARCH_INDEX.md). Backfilled from study reports and GPU result receipts on 2026-12-06. Counts are scoped to their stated panels. Unless marked public, a row is a public aggregate record of an existing research artifact; the original evidence is not mirrored and no public source URL was verified for that study in this pass. The controlled panels below were generated and are not new work, real-text qualification, or evidence of a competitive language model.

## Identity and payload fidelity

| Experiment | Verified scope and result | Decision / provenance |
|---|---|---|
| COG-BIND-OPEN-001 | Untrained engineering handoff: 3,072 generated families, 15,360 views; bounded routes carried 3,136 FP32 bytes per session and had no preset identity table. Shape, gradient and chunk/resume checks only. | Superseded for outcomes by OPEN-002; retain panel and implementation for replay. |
| COG-BIND-OPEN-002 | Nine GPU fits: learned soft, learned hard, and event-level attention, each with three seeds. Every fit scored 0/128 on strict paired corrections. Soft routing abstained on 2,263/2,304 known-name queries; the hard arms returned the replacement for 575/768 intended positions and also for 575/768 non-target positions, as aggregate counts. | Reject promotion. Distinguish false abstention and collateral changes. This was not a token-level Transformer comparison. |
| COG-FIDELITY-001 | In 16-record panels, fixed four-bank sharding changed same-bank strict accuracy from 633/1,152 to 472/1,152, and cross-bank from 605/1,152 to 628/1,152. The assigned-address reference reached 1,152/1,152 in both. | Fixed sharding failed the robustness gate; assigned addresses are a diagnostic, not learned binding. |
| COG-FIDELITY-002 | Token roles with exact name matching reached 1,152/1,152 on similar-name families with familiar wording, versus 49/1,152 for pooled representations. Both were 0/1,152 on reworded alias statements. | Preserve the distinction between matching known surface forms and transferring linguistic roles. |
| COG-FIDELITY-003 | Broader generated training wording lifted the reverse-known panel from 0/1,152 to 1,152/1,152 and a held-out verb within the same frame from 0/1,152 to 1,148/1,152. | Evidence for transfer within a controlled grammar, not unrestricted wording. Keep conflict-refusal results and its measured cost separate from ordinary five-view scores. |
| [COG-SEMANTIC-002](https://github.com/FPC-effortless/cdl-attention-experiment/blob/972e9f26f9fd35b823dd7fe98f3bade50561de64/research/cog-semantic-002-gpu-20261205/GPU_REPORT.md) | Public pinned report. Twelve GPU fits. Local clause-joint scoring reached 1,152/1,152 on the hardest held-out frame plus transfer-form panel; local global scoring reached 0/1,152 and clause-joint narrow attention 45/1,152. 384 underlying families were reused per seed. | The fixed matcher and punctuation-derived clause boundaries were shared assumptions. This supports testing learned grouping inside COG; it does not qualify free-form factivity. |

## Communication between units

| Experiment | Verified scope and result | Decision |
|---|---|---|
| COG-UNIT-001 | Nine GPU fits. Sparse one-sender reached 1,076/2,304 strict families, dense two-neighbor 2,304/2,304, local-only 0/2,304. Removing messages or allowing only two rounds yielded zero strict families. | Inter-unit communication mattered on the task; learned top-one selection failed its admission rule. |
| COG-UNIT-002 | For dense-trained weights, top-one routing got 2,167/2,304 on unseen exact tags and 1,817/2,304 on near collisions. Straight-through training got 1,860 and 1,397 respectively. Substituting exact matching reached 2,304/2,304 in both panels. | Neither learned top-one method passed the per-seed gate. Keep exact routing as a control. |
| COG-UNIT-003 | Tied cosine rank-8 top-one recovered 2,261/2,304 on softened cues near distractors, versus 514/2,304 for untied rank-5 top-one. Exact raw-code routing passed by construction. | Good on controlled tags; do not generalize to aliases. Compact kernel path did not show a general measured speedup. |
| COG-UNIT-004 | Tied hard route: 119/1,152 literal, 5/1,152 seen-wording aliases, 1/1,152 reworded aliases, 0/1,152 close public names plus rewording. Inserting the grammar route into the trained relay reached 1,152/1,152. | Learned text-to-route remains unqualified. Do not infer the cause from the oracle replacement alone. |

## Execution and retained state

| Experiment | Verified scope and result | Decision |
|---|---|---|
| COG-CARRY-001 | 20 GPU timing rows with untrained generated parameters and inputs. The differential checks reproduced 160/160 teacher-forced next-token choices with zero measured logit difference. | Engineering-only. Separate cached decode, prefill and request totals; verify on trained checkpoints before broad qualification. |
| COG-PREFILL-001 | Scan with batched Grams matched 19,202/19,202 fixture token choices. At batch one and 4,096 tokens the best COG path was still 8.2× slower than the in-house LFM3-style control despite about 177× smaller retained state. | Retained state is not peak request memory or latency. Fully batched variants with BF16 parity failures were excluded from timing. |
| COG-PREFILL-002 | At batch one and 4,096 tokens: 271.33 ms last-only COG, 78.31 ms full-Gram COG, 9.53 ms LFM3-style control. CUDA Graph replay measured 32.57 vs. 5.29 ms for full-Gram COG vs. that same control; capture and staging excluded. Blocking into windows did not cut the observed eager allocation peak. | Keep full-Gram as the COG comparator; do not adopt the window variants. These are implementation timings, not quality-matched model rankings. |

## Revision, wording transfer, and depth

| Experiment | Verified scope and result | Decision |
|---|---|---|
| COG-DEPTH-001 | Six GPU fits, COG and small Transformer with three seeds. Both scored 0/500 owner-pair test cases per mode and seed under the joint shift. | Do not use a zero-state intervention on a zero-score task as evidence about memory causality. |
| COG-DEPTH-002 | Nine GPU fits. Dense contextual COG recovered 197, 199 and 200 of 200 familiar all-six revision families; all three arms scored 0/200 per seed for revision under novel prose alone and the combined shift. | New prose was already enough to break transfer. Retain the familiar and one-factor controls. |
| COG-MANIFOLD-001 | Eighteen GPU fits across two backbones, three objectives and three seeds. No fit achieved a complete six-answer family under held-out story wording in either revision or source polarity (0/200 each). | Masked reconstruction and the paired ranking loss did not fix wording transfer. Family exposure was matched, not FLOPs or labels. |
| COG-MANIFOLD-002 | Twelve GPU fits. Neither diverse supervised training nor its paired-render objective passed either whole-renderer revision panel; both were 0/200 all-six per fit and renderer. | No support for adopting the paired objective on this evidence. Exact render splits were generated, not authentic text. |
| COG-MANIFOLD-003 | Six retrained reference fits. Bounded COG reached 128/128 familiar revision owner pairs in each seed but 0/128 for both tested modes under the combined shift in all three seeds. | Separate native results from the offline evidence-anchor insertion control. Insertion is not a qualifying mechanism. |

## Custody and next reconciliation

This register preserves measured aggregates and negative decisions, not the raw examples, run notebook URLs, credentials, model weights or limited-access source bundles. For an independently replayable release, add a public source commit and a released manifest to the relevant row. Researcher handoff should begin with the active native language model in the main index, not by re-running these generated panels as product qualification. Older private NEURO and Nexus records still need a separate scope/custody reconciliation.
