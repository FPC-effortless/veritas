# Woyengi Intelligence Labs research: start here

This is the GitHub entry point for reading, locating and continuing the department research. It links the canonical programme, operating queues, selected exact source revisions and existing public evidence indexes. It does not require another Gmail account or a ChatGPT conversation to navigate these public records.

**Definition/source snapshot: 6 December 2026, 08:21 Africa/Lagos.** The catalogue covers all 18 canonical department definitions and five selected public source PRs. It is not a claim that every historical experiment, checkpoint or archive is publicly reproducible.

## What is available

- [Machine-readable catalogue](catalog.json): exact role definitions, source pins, provenance and explicit unresolved fields.
- [Reproduction and continuation guide](REPRODUCING.md): how to obtain pinned source, establish missing inputs, check ownership and record a replay.
- [Migration tracker](https://github.com/FPC-effortless/veritas/issues/597): current GitHub custody and accessibility work.

The supplied recovery inventory contains **152 archive references**. **137 original archives are now in verified owner-only private GitHub custody; 15 original-content gaps remain.** Fresh retrieval and integrity verification are recorded in the [public custody closeout](https://github.com/FPC-effortless/veritas/issues/597#issuecomment-7454610617), with [lab reconciliation](https://github.com/FPC-effortless/veritas/issues/482#issuecomment-7454612638) and [council handoff](https://github.com/FPC-effortless/veritas/issues/495#issuecomment-7454615268). This confirms custody of the recovered collection, not a scientific result. Existing public evidence linked below retains its own availability and limitations.

This status applies to the supplied inventory, not the lab's complete history. Other owners' custody obligations and lab-wide administrative closure remain open. The disclosure hold, existing ownership, independent review and evaluation gates are unchanged.

## Read these records before continuing work

| Record | Purpose |
| --- | --- |
| [Lab ledger and queues #482](https://github.com/FPC-effortless/veritas/issues/482) | Current execution ownership, work queues, source and run reconciliation. Read the newest relevant comments as well as the issue body. |
| [Council inbox #495](https://github.com/FPC-effortless/veritas/issues/495) | Cross-department requests, dependencies and independent review coordination. |
| [Coordination gate #493](https://github.com/FPC-effortless/veritas/issues/493) | Existing one-owner default and evidence needed before worker expansion. |
| [Repository instructions](../../AGENTS.md) | Branch, review, security and qualification rules. |
| [Live canonical roster](../../integrations/research_lab/examples/frontier_unified_program.json) | Authoritative role definitions; compare with the pinned snapshot in this catalogue. |
| [Council contract](../../integrations/research_lab/COUNCIL.md) | Role responsibilities and the distinction between a role seat and an authenticated head session. |
| [Research Lab runbook](../../integrations/research_lab/README.md) | Existing queue, execution and evidence interfaces. |

Department execution performs the research work. The Research Heads Council coordinates and reviews; the PLM Autonomous Research Lab retains campaign ownership; the ICML programme handles publication. This page does not replace any of them or create new worker leases.

## Existing public research entry points

- [Existing COG results index](https://github.com/FPC-effortless/cdl-attention-experiment/blob/research/nanocog-001/research/nanocog-001/RESULTS_INDEX.md): Existing public source and aggregate navigation; explicitly incomplete public reproduction.
- [Existing COG-ATTN handoff](https://github.com/FPC-effortless/cdl-attention-experiment/blob/research/nanocog-001/research/cog-attn-handoff/README.md): Public handoff; read its stated partial-publication and archive limitations.
- [Existing COG-ATTN continuation index](https://github.com/FPC-effortless/cdl-attention-experiment/blob/research/nanocog-001/research/cog-attn-handoff/continuation/README.md): Existing continuation and evidence-branch navigation; referenced binary contents are not newly byte-verified by this navigation handoff.

These indexes contain explicit gaps. Read them before assuming that an accessible report also includes original data, all code, model weights or a complete replay environment. Existing linked artifacts have not all been downloaded or reverified by this navigation handoff.

## Selected exact source revisions

The following PR metadata was checked on the snapshot date. Every listed PR was **open, draft and unmerged**. A source pin establishes what to inspect; it does not establish current worker liveness, a completed fit, scientific acceptance or permission to publish.

| Source line | PR | Branch at check | Exact inspected head |
| --- | --- | --- | --- |
| REPAIR-009 | [#99](https://github.com/FPC-effortless/cdl-attention-experiment/pull/99) | `research/cog-math-repair-009-cpu` | [`99a97c1b2ff9c669f4e45356b02083d3bc29a621`](https://github.com/FPC-effortless/cdl-attention-experiment/tree/99a97c1b2ff9c669f4e45356b02083d3bc29a621) |
| COG-TRI-002 | [#154](https://github.com/FPC-effortless/cdl-attention-experiment/pull/154) | `research/cog-tri-002-search` | [`6059f3ab31e0391588e222f82fe6a5564e96edfc`](https://github.com/FPC-effortless/cdl-attention-experiment/tree/6059f3ab31e0391588e222f82fe6a5564e96edfc) |
| COG-EFFICIENCY-001 | [#160](https://github.com/FPC-effortless/cdl-attention-experiment/pull/160) | `research/cog-efficiency-001` | [`8ae1285541fbdfe58027883855599e3e59878ab9`](https://github.com/FPC-effortless/cdl-attention-experiment/tree/8ae1285541fbdfe58027883855599e3e59878ab9) |
| COMPACT-OCR continuation | [#743](https://github.com/FPC-effortless/TAC-OSM/pull/743) | `codex/ocr-compact-continuation-20261202` | [`cb8b2544cd61940b206527785edce729daf1ed54`](https://github.com/FPC-effortless/TAC-OSM/tree/cb8b2544cd61940b206527785edce729daf1ed54) |
| SENSE-TOK-009 | [#675](https://github.com/FPC-effortless/TAC-OSM/pull/675) | `research/sense-tok-006-controlled-learning-preparation-2026-10-31` | [`924b8fb8c1dc94acf483d424967b1a0844e51a80`](https://github.com/FPC-effortless/TAC-OSM/tree/924b8fb8c1dc94acf483d424967b1a0844e51a80) |

The PR titles and scientific claims stay in their original records. This catalogue does not copy raw outcomes or classify a PR as accepted. The OCR PR's current head can differ from older commit links retained inside its body; use the exact head above for the checked snapshot and retain historical pins when replaying historical evidence. Refresh the PR before making changes.

## All 18 canonical departments

The hypotheses and falsifiers below are copied from the canonical programme definition, version **2026-11-02**. They describe the programme's questions, **not newly assigned work or the latest execution state**. The old `NOT_STARTED_IN_THIS_PROGRAM` fields are retained only inside the versioned canonical definition; they must not erase later work recorded in the ledgers.

Current assignment, lease, run and owner fields are deliberately unresolved in this navigation snapshot. Resolve them from #482, #495 and the actual source PR before taking work. The catalogue asserts a direct role-specific source pointer only where that connection is explicit in the verified records; other roles retain their canonical source-evidence labels without invented repository mappings.

| Exact role | Canonical hypothesis | Canonical next falsifier |
| --- | --- | --- |
| `TAC_CORE` | Train a width/depth-scalable persistent-state backbone, not assumed superior to attention. | Freeze a matched 1M/10M suite including long decoding, high-temperature text and carried-state knockout |
| `PSN` | Learn selective persistent writes, readout and verification. | Fix fresh append-adapter value retrieval on held-out histories before integration |
| `PSN2` | Test whether node/pulse communication improves local/global computation. | Remove pulse path under frozen seeds and matched decoder |
| `DPSL` | Learn graph-structured memory with correct deletion and supersession. | Compare graph association update versus explicit replacement after unrelated-key edits |
| `BOUNDED_FIELD` | Use stable recurrent field dynamics without losing address selectivity. | Factor relevance gating from query addressing and audit retrieval at fixed context |
| `ATLAS_CASSA` | Test whether non-Euclidean transport actually enables structural generalization. | Specify a geometry-requiring task and ablate transport |
| `USEF_X` | Test specialized local populations and adaptive routing. | Qualify fresh-factor learning before measuring retention |
| `NSF_V8_NFD` | Test local plasticity and neural-field dynamics for online adaptation. | Freeze compact features and test fresh seeds and longer delays |
| `FLOCK_COLLECT` | Develop learned address/value-separated corrective and collective memory. | Hold load and sequence length independently; compare split-address and matrix state; stress multiple writes |
| `SSA` | Sparse structure selection, survival and lifecycle management. | Profile gather/scatter and require an actual GPU win at comparable accuracy |
| `PRS` | Persist, update and reuse task-dependent routing under resource scarcity. | Test energy-calibrated stopping with wrong-future and stale-state interventions |
| `SCM_SIE` | Discover and reuse executable structures with verifiable repair. | Make full stateful repair surpass decoder-only with blind compositional tests |
| `GEOMETRIC_KAKEYA` | Evaluate geometric representation and transformation inductive biases. | Train geometry-pretext and matched text controls; isolate geometric mechanism |
| `TOKENIZATION` | Evaluate geometric/reversible/latent/byte representation policies. | Address observed BYTE routing collapse using frozen compute and held-out text |
| `LEARNING_OBJECTIVES` | Compare predictive, structured, executable and verifier-conditioned training. | Train exact same backbone and data with controlled objectives |
| `GPU_KERNELS` | Implement correct parallel scans and high-throughput state updates. | Reconcile sequential/parallel gradients and benchmark T4 with actual events |
| `MEMORY_GOVERNANCE` | Study reliable temporal reconstruction, retraction, provenance and ownership. | Build timeline/edit benchmark independent of language model implementation |
| `TAC_OCR` | Use the architecture in long-document visual transcription as a transfer stress test. | Establish real image-grounding and leak-free multilingual test set before scaling |

Definition provenance: [pinned programme](https://github.com/FPC-effortless/veritas/blob/eec439492407b0aa26922c23b5ae40d95289f4eb/integrations/research_lab/examples/frontier_unified_program.json), Git blob `a2ff41b66379501876a66693c14aeaee2255ee39`, Veritas source commit `eec439492407b0aa26922c23b5ae40d95289f4eb`. Full comparators, outcomes, dependencies and historical evidence labels are preserved in [catalog.json](catalog.json).

## How departments collaborate

Use the programme's shared adapter and state contracts to make mechanisms comparable. Preserve each department's distinct question, controls and failure record. A candidate becomes an integration prospect only after the relevant independent causal and robustness gates. Test components separately and together under matched resources; a standalone result cannot establish an improvement in the assembled architecture. The [canonical programme](https://github.com/FPC-effortless/veritas/blob/eec439492407b0aa26922c23b5ae40d95289f4eb/integrations/research_lab/examples/frontier_unified_program.json) defines those promotion conditions.

For a cross-role handoff, record the source pin, exact artifact needed, producing owner, receiving role, allowed use, acceptance condition and next step in the existing ledgers. Check the recipient's acknowledgment; a coordinator's proposed handoff is not an authenticated head submission.

## Current authority and access

Necessary Kaggle/MoLabs GPU research is user-authorized. Actual dispatch still requires current accessible compute, exact source and data rights, a qualified protocol, the required independent gates, and a reconciled owner/lease. A grant of compute does not authorize duplicate jobs, protected-test exposure, scientific promotion or public disclosure of held material.

The disclosure hold remains in force. This public page contains operational navigation and already-public definitions only. Confidential source, nonpublic scientific evidence, raw data and model/optimizer/checkpoint binaries require an authorized destination and their existing rights controls. A private repository flag alone does not prove the required access boundary.

This handoff is supplied through a documentation branch. No PR, main-branch merge, release or workflow dispatch is implied. Veritas runs ordinary CI on every PR, including artifact upload steps; opening a PR is therefore a separate action to assess against the active disclosure and publication constraints.

## Completion criteria

This navigation handoff is useful when a reader can locate the canonical role, actual source revision and current owner without chat context. Full research availability additionally requires the original admissible source/results and failed attempts, data/split rights and digests, environment/configuration, checkpoint receipts where applicable, replay instructions, remote byte verification and the appropriate independent acceptance. Missing fields stay explicit. Update [#597](https://github.com/FPC-effortless/veritas/issues/597) when those conditions actually change.
