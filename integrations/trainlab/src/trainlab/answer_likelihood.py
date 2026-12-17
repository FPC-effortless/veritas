"""Full-vocabulary causal answer likelihood for trusted local model adapters."""

from __future__ import annotations

import hashlib
import math

from .prediction_artifacts import _bytes, _require, _text

MAX_TOKENS = 4096
MAX_VOCAB = 262144
MAX_ELEMENTS = 8_000_000


def _tokens(ids, vocab_size):
    _require(
        type(ids) is list and 1 <= len(ids) <= MAX_TOKENS
        and all(type(i) is int and 0 <= i < vocab_size for i in ids),
        "bounded nonempty token IDs within the declared vocabulary required",
    )


def score_answer(forward, reset, *, prompt_ids, answer_ids, vocab_size,
                 max_logit_elements=MAX_ELEMENTS):
    """Score an explicit continuation, with the entire vocabulary in each denominator.

    A trusted forward callback receives a tuple of prompt + answer[:-1] IDs
    and returns dense real floating logits [input positions, vocabulary].
    Row j must predict token j+1. Reset is invoked before each evaluation;
    the adapter owns frozen weights, eval mode, causal masking and RNG/state.
    No generation, implicit tokenization or candidate-only normalization.
    """
    import torch

    _require(callable(forward) and callable(reset), "trusted callbacks required")
    _require(type(vocab_size) is int and 2 <= vocab_size <= MAX_VOCAB,
             "invalid vocabulary size")
    _require(type(max_logit_elements) is int and 1 <= max_logit_elements <= MAX_ELEMENTS,
             "invalid logit budget")
    _tokens(prompt_ids, vocab_size)
    _tokens(answer_ids, vocab_size)
    sequence = tuple(prompt_ids + answer_ids[:-1])
    _require(len(sequence) <= MAX_TOKENS, "context budget exceeded")
    _require(len(sequence) * vocab_size <= max_logit_elements, "logit budget exceeded")
    reset()
    with torch.no_grad():
        logits = forward(sequence)
        _require(
            isinstance(logits, torch.Tensor) and logits.layout == torch.strided
            and logits.is_floating_point() and tuple(logits.shape) == (len(sequence), vocab_size),
            "expected aligned dense logits with the declared full vocabulary",
        )
        values = []
        for offset, token in enumerate(answer_ids):
            # Work on one vocabulary row at a time; avoid copying the full tensor.
            row = logits[len(prompt_ids) - 1 + offset].detach().to(
                device="cpu", dtype=torch.float64
            )
            _require(torch.isfinite(row).all().item(), "nonfinite answer logits")
            top = int(row.argmax().item())
            centered = row - row[top]
            target_centered = centered[token].item()
            tail = centered.exp()
            tail[top] = 0.0
            target_logp = target_centered - math.log1p(tail.sum().item())
            _require(math.isfinite(target_logp), "unrepresentable target log probability")
            values.append({
                "answer_position": offset,
                "target_id": token,
                "log_probability": target_logp,
                "top1_id": top,
                "strict_rank": 1 + int((row > row[token]).sum().item()),
                "tied_at_target": int((row == row[token]).sum().item()),
            })
    try:
        total = math.fsum(v["log_probability"] for v in values)
    except OverflowError:
        _require(False, "unrepresentable sequence log probability")
    _require(math.isfinite(total), "unrepresentable sequence log probability")
    return {
        "schema": "trainlab.full-answer-likelihood.v1",
        "status": "TESTED",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": hashlib.sha256(_bytes({
            "prompt_ids": prompt_ids, "answer_ids": answer_ids,
            "vocab_size": vocab_size, "max_logit_elements": max_logit_elements,
        })).hexdigest(),
        "torch_version": str(torch.__version__),
        "answer_tokens": len(answer_ids),
        "vocab_size": vocab_size,
        "sum_log_probability": total,
        "mean_token_log_probability": total / len(answer_ids),
        "teacher_forced_top1_accuracy": sum(
            v["target_id"] == v["top1_id"] for v in values
        ) / len(values),
        "positions": values,
        "scope": "Caller-declared causal teacher forcing; not autonomous generation.",
    }


def compare_candidates(forward, reset, *, prompt_ids, candidates, vocab_size,
                       max_total_logit_elements=MAX_ELEMENTS):
    """Score distinct continuations under one prefix, resetting before every call.

    Compare sequence log likelihoods and per-token means separately. No
    candidate-only softmax, correctness claim or length-bias correction.
    """
    _require(type(vocab_size) is int and 2 <= vocab_size <= MAX_VOCAB,
             "invalid vocabulary size")
    _require(type(candidates) is list and 2 <= len(candidates) <= 32,
             "bounded candidate list required")
    _require(type(max_total_logit_elements) is int
             and 1 <= max_total_logit_elements <= MAX_ELEMENTS,
             "invalid campaign budget")
    _tokens(prompt_ids, vocab_size)
    ids, sequences = [], []
    work = 0
    for candidate in candidates:
        _require(type(candidate) is dict and set(candidate) == {"id", "answer_ids"}
                 and _text(candidate["id"]), "invalid candidate")
        _tokens(candidate["answer_ids"], vocab_size)
        ids.append(candidate["id"])
        sequences.append(tuple(candidate["answer_ids"]))
        context = len(prompt_ids) + len(candidate["answer_ids"]) - 1
        _require(context <= MAX_TOKENS, "context budget exceeded")
        work += context * vocab_size
    _require(len(set(ids)) == len(ids) and len(set(sequences)) == len(ids),
             "distinct candidate IDs and token sequences required")
    _require(work <= max_total_logit_elements, "campaign logit budget exceeded")
    records = []
    for candidate in candidates:
        try:
            score = score_answer(
                forward, reset, prompt_ids=prompt_ids, answer_ids=candidate["answer_ids"],
                vocab_size=vocab_size, max_logit_elements=max_total_logit_elements,
            )
            records.append({"id": candidate["id"], "score": score, "error": None})
        except Exception as exc:
            records.append({"id": candidate["id"], "score": None,
                            "error": type(exc).__name__})
    complete = all(r["score"] is not None for r in records)

    def winners(key):
        if not complete:
            return None
        best = max(r["score"][key] for r in records)
        return [r["id"] for r in records if r["score"][key] == best]

    return {
        "schema": "trainlab.answer-candidate-comparison.v1",
        "status": "TESTED" if complete else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": hashlib.sha256(_bytes({
            "prompt_ids": prompt_ids, "candidates": candidates,
            "vocab_size": vocab_size, "max_total_logit_elements": max_total_logit_elements,
        })).hexdigest(),
        "planned_logit_elements": work,
        "records": records,
        "sequence_likelihood_winners": winners("sum_log_probability"),
        "mean_token_likelihood_winners": winners("mean_token_log_probability"),
        "scope": "Likelihood ranking only; incomplete panels never get winners.",
    }
