# Woyengi research: public source index

This is the public GitHub joint index for Woyengi architecture research. It links source, results, and continuation points, including studies that failed or stopped. It does not mirror private evidence or certify production readiness. Last reconciled: **2026-12-06 UTC**.

## Start here

- [Public architecture research bibliography](PUBLIC_ARCHITECTURE_BIBLIOGRAPHY.md): 287 public PR records across eight research repositories. The appendix records query coverage and where historical backfill is incomplete.
- [Historical companion backfill](PUBLIC_HISTORICAL_RESEARCH_BACKFILL.md): 73 additional public PR pointers, primarily earlier TAC-OSM studies.
- Open a study's linked report for data, comparator, checkpoints and replay instructions. A GitHub branch can hold valid evidence without being merged; a draft or running job is not a qualified result.

## Programme and coordination

- [Unified research programme](https://github.com/FPC-effortless/veritas/blob/main/integrations/research_lab/examples/frontier_unified_program.json)
- [Research Lab evidence and operating ledger](https://github.com/FPC-effortless/veritas/issues/482)
- [Research Heads Council](https://github.com/FPC-effortless/veritas/issues/495)

## Architecture and systems

- [COG-040 research handoff](https://github.com/FPC-effortless/cdl-attention-experiment/blob/research/cog-kaggle-040/COG_THREAD_HANDOFF.md)
- [NanoCOG public results index](https://github.com/FPC-effortless/cdl-attention-experiment/blob/research/nanocog-001/research/nanocog-001/RESULTS_INDEX.md)
- [TAC-OSM project and research entry](https://github.com/FPC-effortless/TAC-OSM/blob/master/README.md)
- [Woyengi platform entry](https://github.com/FPC-effortless/Woyengi/blob/main/README.md)

## Applied research and device qualification

- [COG sprite generation research ledger](https://github.com/FPC-effortless/cdl-attention-experiment/issues/158)
- [Compact COG/TAC OCR comparison (draft)](https://github.com/FPC-effortless/TAC-OSM/pull/743)
- [Woyengi Android physical-device qualification](https://github.com/FPC-effortless/Woyengi/issues/60)

## Active model development: native COG language modeling

| Study | Evidence and decision |
|---|---|
| [COG-LM-001–003](https://github.com/FPC-effortless/cdl-attention-experiment/pull/85) · [revision and cost](https://github.com/FPC-effortless/cdl-attention-experiment/pull/86) · [horizon and lookup ablation](https://github.com/FPC-effortless/cdl-attention-experiment/pull/87) | Working attention-free generation at 30.9M parameters. The exact-successor path explained the tested literal recall; reworded corrections remained unsolved. Retain the native backbone, not the lookup workaround. |
| [COG-TRI/Baselines](https://github.com/FPC-effortless/cdl-attention-experiment/pull/154) · [COG-TRI-003](https://github.com/FPC-effortless/cdl-attention-experiment/pull/156) · [contextual factual writes](https://github.com/FPC-effortless/cdl-attention-experiment/pull/147) | Existing language-model architecture and comparison harness. Earlier controlled contextual-write evidence motivates testing the same change in ordinary language prediction rather than adding a fact reader. |
| [COG-LM-CONTEXT-002 paired source and protocol](https://github.com/FPC-effortless/cdl-attention-experiment/tree/4220b57e751ea1d50d2a9e2bec2eedf76fd980b7/research/cog-lm-context-002-paired) · [Verified GPU report](https://github.com/FPC-effortless/cdl-attention-experiment/blob/bfe7602deafa1726f807f2afd7b2d6ba190daac8/research/cog-lm-context-002-paired/REPORT.md) | Completed both native next-byte GPU fits (1,200 updates each, one shared seed). Native 1.91976 vs. contextual 1.92223 bits/byte on 60 aligned WikiText-103 development articles. No measurable average prefix-carry advantage on this probe. Retain native; do not promote this writer change. State compaction is a separate engineering fix (1,219,616 → 58,400 retained bytes in the earlier FP32 CPU check). No new language coherence, factual revision, Transformer parity or GPU throughput result. |
| [COG-LM-PREFIX-001](https://github.com/FPC-effortless/cdl-attention-experiment/blob/8af8be823ec8bf139333e24718e0387261538505/research/cog-lm-prefix-001/README.md) | Launched the matched TRI attention fit on the same WikiText-103 training windows as native COG. Audited 256 real LAMBADA development passages to compare full context and identical suffixes with and without carried prefix. No verified model result yet. |
| [COG native sparse implementation](https://github.com/FPC-effortless/cdl-attention-experiment/blob/483c944690e5ea1d934b58c213bd4483c6e580d2/research/cog-native-sparse-003/README.md) · [native slot routing](https://github.com/FPC-effortless/cdl-attention-experiment/blob/38d22caadcf84cb81cdfe978831ac1b1af4bc15a/research/cog-native-slot-route/README.md) | Separate engineering candidates. Grouped FFN sparsity and learned memory routing are distinct. Do not interpret forced inference sparsity or implementation checks as trained ability. |
| [CPU request/decode and state results](https://github.com/FPC-effortless/cdl-attention-experiment/pull/160) · [four-way benchmark ledger](https://github.com/FPC-effortless/cdl-attention-experiment/issues/163) | Report prefill and complete request separately from cached decode; count real backing storage and distinguish carried state from peak allocation. |

## Binding, payload fidelity, and authentic document evidence

| Study | Evidence and decision |
|---|---|
| [COG-QUERY-SUPERVISION-021](https://github.com/FPC-effortless/cdl-attention-experiment/pull/161) | 36 GPU fits with 72 checkpoints, matched model families and replay. On the controlled 16-record strict holdout, fully supervised COG reached 29.82% versus 99.61% for attention. Not real-language qualification. |
| [COG-BIND-022](https://github.com/FPC-effortless/cdl-attention-experiment/pull/162) · [frozen payload diagnostic](https://github.com/FPC-effortless/cdl-attention-experiment/blob/03c0bd06b9f866d5967905f51b98fcec5dbd9da1/research/cog-query-binding-022/FROZEN_021_DIAGNOSTIC.md) | On 384 controlled 16-record cases: 384 correct supports, 271 correct ordered answers, 184 strict families. Intervening on messages changed answers. Distinct-address repair is diagnostic with controlled identities, not a learned open-world fix. |
| [Native revisions and overwrite repairs](https://github.com/FPC-effortless/cdl-attention-experiment/pull/139) · [cross-person write interference](https://github.com/FPC-effortless/cdl-attention-experiment/pull/142) · [owner binding](https://github.com/FPC-effortless/cdl-attention-experiment/pull/145) | Track separately whether a write found the right person, preserved another person's record and changed the answer under correction. Existing draft evidence is not an interchangeable language checkpoint. |
| [Real-language evidence use](https://github.com/FPC-effortless/cdl-attention-experiment/pull/122) · [COG-REAL-RELATION-001](https://github.com/FPC-effortless/cdl-attention-experiment/blob/94a4f6e4a287bc3dbfb4fe05430d2fbdd3d5e5c7/research/cog-real-relation-001/REPORT.md) · [COG-REAL-RELATION-002](https://github.com/FPC-effortless/cdl-attention-experiment/blob/e8cfb4993e42e56904bb5ecd690b04f332b14108/research/cog-real-relation-002/REPORT.md) | On the latter real-document scorer comparison, endpoints alone scored 29.62 triple F1 and nearby sentence evidence 29.78; the document-bootstrap interval for the gain included zero. Keep the simpler scorer as the reference. |
| [DWIE frozen MiniLM reference](https://github.com/FPC-effortless/cdl-attention-experiment/blob/7e52c8f7b7eb1b32914b688c63906cca83e89aae/research/cog-dwie-pretrained-001/REPORT.md) · [training-only teacher](https://github.com/FPC-effortless/cdl-attention-experiment/blob/aaf221d5632f398f79a10447acc2755f70932468/research/cog-nexus-distill-001/REPORT.md) | MiniLM is an external pretrained comparison, not part of COG. MiniLM+heads reached 20.93 vs. 19.18 F1 for COG in the pinned comparison; the teacher objective did not improve COG over true labels. This is not a comparison of equally pretrained foundation models. |
| [Standalone reader comparison, BUILD-005](https://github.com/FPC-effortless/cdl-attention-experiment/blob/db10697355f3215f45f4de622aea699d147307ae/research/cog-reader-build-005/RESULTS.md) | Archived, not the native generation model and not the current development path. |

## Learning objectives, memory utility, and architecture families

- **Nexus:** [equal-memory compression](https://github.com/FPC-effortless/cdl-attention-experiment/tree/a15be2741dc422f7df8b6c7843bf6cfccde37ca7/research/nexus-info-002), [persistent-state utility](https://github.com/FPC-effortless/cdl-attention-experiment/tree/aa298913ee353464a1722c5aba1d76711258ac9e/research/nexus-utility-003), [branch-bypass and transfer](https://github.com/FPC-effortless/cdl-attention-experiment/tree/e944455c2ce4203c572b5a93218ac69ae68f19c1/research/nexus-adapt-005), [matched asymmetric training](https://github.com/FPC-effortless/cdl-attention-experiment/tree/5b06f34c306ac3820ae1e063413ce165fccebeb5/research/nexus-asymmetry-006), and [NEXUS-ELASTIC-008](https://github.com/FPC-effortless/cdl-attention-experiment/blob/0e2bc1727abc8b75544c81d352312dc869bb0a90/research/nexus-elastic-008/REPORT.md). In ELASTIC-008, nine fits were deployed with the branch off; history training edged out plain training by 0.28% on 100 held-out DWIE articles, below its predeclared bar. Preserve as a training reference, not a COG or W-SPU design adoption.
- **Predictive representation learning:** [COG-JEPA-001 public launch branch](https://github.com/FPC-effortless/cdl-attention-experiment/tree/db55dcc03463a8d918c71441f1727d0c4c47c05d). Keep objective studies separate from the deployed memory update and report engineering readiness separately from trained outcomes.
- **Relational composition and explicit state:** [LRR-005](https://github.com/FPC-effortless/cdl-attention-experiment/pull/41), [CSM and BDH handoff](https://github.com/FPC-effortless/cdl-attention-experiment/pull/70), [parallel CSM](https://github.com/FPC-effortless/cdl-attention-experiment/pull/69), [output-memory negative result](https://github.com/FPC-effortless/cdl-attention-experiment/pull/68), and [recovered LRR/LRC/CSM history](PUBLIC_ARCHITECTURE_BIBLIOGRAPHY.md#cog-nanocog-casm-lrrlrc-and-csm).
- **Whole-model and long-horizon branches:** [COG-UNIFIED](https://github.com/FPC-effortless/cdl-attention-experiment/pull/91), [HH/U architecture search](https://github.com/FPC-effortless/cdl-attention-experiment/pull/117), [whole-model search](https://github.com/FPC-effortless/cdl-attention-experiment/pull/119), [selective weight updates](https://github.com/FPC-effortless/cdl-attention-experiment/pull/89), [COG-LR](https://github.com/FPC-effortless/cdl-attention-experiment/pull/148), [Standard/Thinking](https://github.com/FPC-effortless/cdl-attention-experiment/pull/149), [world model and ADM](https://github.com/FPC-effortless/cdl-attention-experiment/pull/150), [MOLT depth memory](https://github.com/FPC-effortless/cdl-attention-experiment/issues/155), and [Woyengi Audio](https://github.com/FPC-effortless/cdl-attention-experiment/issues/152).
- **Other foundations:** [PNDS Lean](https://github.com/FPC-effortless/pnds-lean), [PSN2](https://github.com/FPC-effortless/PSN2), [Neural Field Dynamics](https://github.com/FPC-effortless/Neural-Field-Dynamics), and [TAC Transformer](https://github.com/FPC-effortless/TAC-transformer). See bibliography for the individual public studies. Veritas is the external training/verification ecosystem, not a COG inference component.

## Backfill and artifact custody

- The [COG experiment register](COG_EXPERIMENT_REGISTER.md) now records 18 studies across open binding, fidelity, semantic grouping, unit routing, carried state and prefill, manifold training and depth. It preserves aggregate results and negative decisions; individual public replay packages remain unverified where noted.
- Research discussed separately in the private joint index, including the **COG-NEURO-023/025** and early **Nexus INFO/RELIABILITY/DECAY/SCAFFOLD** work, was not fully reconciled in this GitHub pass. Historical companion PRs and private repositories are not exhaustive in the public bibliography.
- Keep weights, per-example restricted outputs, protected splits, raw private documents and archive access links in their existing authorized private storage. Publish source pins, public reports and approved aggregate results only. For source-only, unverified, failed or superseded runs, say so explicitly.
- For each completed run or repair, index its experiment ID, source commit, result status, corpus/split, comparator, key result with denominator, reproducibility location and what should be resumed or retired. Use an existing entry where possible; never turn an engineering check, proposal, or oracle control into scientific qualification.
