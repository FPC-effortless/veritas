# Language evidence wrapper (experimental)

This opt-in command wrapper extends existing TrainLab research adequacy; it does
not replace that gate or the native claim-assurance path. It is a first
enforcement bridge for FACPA-style language diagnostics. No historical recipe is
changed. Run with Python 3.11+ and no new dependency.

Recipe command:
```json
["python", "-m", "trainlab.language_evidence", "language-plan.json", "--", "python", "evaluate.py"]
```

Keep the usual research_adequacy contract for claim-bearing research, and pin
language-plan.json, evaluator source, the single checkpoint file, both JSONL
document splits and the evaluation case JSONL as recipe inputs. Declare the
prediction and report paths as artifacts, and declare generation_exact_match
or candidate_accuracy (max) as a metric. The evaluator receives
TRAINLAB_EVIDENCE_CHECKPOINT and the existing TRAINLAB_OUTPUT_DIR. The wrapper
checks actual source file bytes against both plan hashes and TrainLab input
hashes before launching the child; after it exits, the wrapper checks them again,
rescoring the complete output panel against the frozen key.

Plan exact fields (replace hash placeholders and choose justified thresholds
before evaluating):
```json
{
  "schema": "trainlab.language-evidence.v1",
  "mode": "generation",
  "train": {"file": "train.jsonl", "sha256": "<actual SHA256>"},
  "validation": {"file": "validation.jsonl", "sha256": "<actual SHA256>"},
  "cases": {"file": "cases.jsonl", "sha256": "<actual SHA256>"},
  "checkpoint": {"file": "model.safetensors", "sha256": "<actual SHA256>"},
  "predictions": "predictions.jsonl",
  "report": "language-report.json",
  "min_cases": 64,
  "min_documents": 16,
  "min_accuracy": 0.5
}
```
The thresholds are illustrations, not validated FACPA thresholds.
Document rows: {"id":"doc-1","text":"complete source document"}.
Case rows for generation: {"id":"case-1","document_id":"doc-1","answers":["answer"]}.
Prediction rows: {"id":"case-1","mode":"generation","generated_text":"answer"}.
For candidate_ranking, case rows additionally contain a candidates string array,
prediction rows instead contain chosen_candidate and mode candidate_ranking.
Teacher-forced likelihood is unsupported by this wrapper; do not report it as
generation or candidate accuracy. Exact match uses NFKC and whitespace
normalization, not substring matching or semantic equivalence.

The child must emit the matching metric in metrics.json. A wrong aggregate,
partial panel, extra/duplicate ID, wrong mode, checkpoint hash mismatch, duplicate
source-document IDs or identical normalized full documents across splits, or
failure to meet the frozen panel size/accuracy threshold, returns a nonzero
exit. The report includes scores, panel counts and input/prediction hashes.
Keep the evidence private. The child is trusted code, not sandboxed.

## Explicit limits
- This is opt-in recipe enforcement, not mandatory policy for every TrainLab run.
  Existing runner adequacy/claim-review checks still apply. No automatic upgrade
  to a scoped reviewed claim. The wrapper does not yet invoke the full PR #10
  debt gate or extend native capture.
- Recomputing checkpoint bytes proves file identity, not that an arbitrary
  child actually loaded those bytes. A native evaluator must capture the
  loaded model state, tokenizer, runtime and decoding trace itself.
- Generated-text records can be fabricated or populated by candidate selection.
  The wrapper rejects wrong-schema or explicitly wrong-mode records but cannot
  prove that a trusted child performed free generation. Both execution
  attestation flags are deliberately false.
- Exact full-document overlap does not detect near duplicates, partial excerpts,
  semantic paraphrases or pretraining contamination. Supply full source
  documents, not cropped chunks. The bounded JSONL reader supports at most
  64 MiB and 100,000 rows per file; larger corpus indexing remains future work.
- One checkpoint file only. Sharded model index/state checks, dataset provenance,
  causal memory interventions, independent native replay and independent review
  are separate work. Passing thresholds is a necessary condition, not general
  memory proof. A single success cannot establish a general claim.
- The standard runner retains artifact integrity hashes. Recompute this evidence
  from the same pinned input bytes on clean replay; the runner does not yet
  automatically invoke this wrapper's rescore on verify_run.
- A legitimate negative result can be retained as a failed-threshold diagnostic;
  don't discard it or change thresholds after seeing outcomes.
- The tests are constructed engineering fixtures only, not real model results.

Run targeted engineering checks from integrations/trainlab:
```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_language_evidence.py' -v
```

## Native CPU generation and replay (experimental second adapter)

Use the existing language plan with mode generation and a second pinned spec:
```json
{
  "schema": "trainlab.native-byte-evidence.v1",
  "factory": {"file": "model.py", "sha256": "<actual SHA256>"},
  "prompts": {"file": "prompts.jsonl", "sha256": "<actual SHA256>"},
  "max_new_bytes": 8,
  "stop_byte": 10,
  "shingle_width": 32,
  "trace": "native-trace.json"
}
```
Recipe command: ["python","-m","trainlab.native_byte_evidence","language-plan.json","native-spec.json"].
Declare both plans, factory, prompt file and every dependency/source/checkpoint
as inputs. Declare predictions, report and trace as artifacts and exactly
generation_exact_match as max metric. The adapter is optional; requires PyTorch,
NumPy (tensor serialization) and safetensors. It runs on CPU only. The factory
defines build_model() returning a torch.nn.Module whose forward accepts a
[1, sequence] tensor of UTF-8 byte IDs and returns [1, sequence, 256] logits.
It must implement a pure causal full-prefix forward (no hidden cross-call state).
The native adapter is not a streaming or memory-intervention evaluator. Model
factories and imported dependencies are trusted local code, not sandboxed.
Only a single dense unquantized safetensors checkpoint is supported; strict
load and tensor-state comparison reject missing keys, dtype conversions and
other state mismatches. No arbitrary pickle loading or remote model loading.

Prompt rows contain exactly id and prompt; the adapter's decoding loop takes
only the prompt and frozen decoding settings, not answer keys or candidate lists.
The loop performs greedy argmax on FP32 last-position logits, records each
selected byte and logit-vector hash, and independently scores generated text.
A fixed stop byte is optional and excluded from emitted text; invalid UTF-8
decodes with replacement. The trace records runtime, state hash, prompt hashes,
generated bytes and stop step. It does not certify an arbitrary factory's honesty,
tokenizer equivalence, causal masking, absence of hidden model state, or prompt
construction. No claim of free generation for a model whose factory already
selects from candidates. Pin, inspect and qualify the actual architecture first.

The partial-overlap screen detects shared contiguous normalized, case-folded
word sequences across full train/validation documents (8–128 word window,
1M total windows maximum). It catches verbatim embedded excerpts but not
paraphrases, short overlaps, pretraining contamination or all near duplicates.
A hit blocks this conservative native path; review corpus provenance rather than
silently deleting examples after evaluation. The native panel is bounded to
2,048 cases, 8,192 prompt bytes and 64 generated bytes per case.

For deterministic same-runtime CPU replay, from the original recipe directory:
```sh
python -m trainlab.native_byte_evidence language-plan.json native-spec.json --replay-run /path/to/run
```
This recomputes all four output artifact hashes in a new temporary output
directory, checks pinned inputs, compares exact bytes with the original, and
checks any recorded artifact hashes. It also reproduces valid negative
threshold outcomes. It is not cross-host independent review or tamper-proof
attestation. For a full independent replay use the existing Research Lab
clean-directory and signed review path. The native adapter is not yet supported
by the measured classification claim-promotion adapter, nor wired into mandatory
TrainLab policy. The original PR #10 gate is not automatically invoked.

Targeted CPU acceptance (constructed fixtures, not scientific benchmarks):
```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_*language_evidence.py' -v
PYTHONPATH=src python -m unittest discover -s tests -p 'test_native_byte_evidence.py' -v
```
