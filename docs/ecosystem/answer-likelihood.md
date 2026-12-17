# Full-vocabulary answer likelihood and research expansion

This adds a small, architecture-neutral TrainLab scoring capability that
complements the existing behavioral, intervention and prediction-artifact
contracts. It is not native architecture qualification.

## Usage

Install the declared PyTorch extra in a trusted local research environment.
Supply a frozen, causal model in evaluation mode, an explicit tokenized
prompt and continuation, and a reset callback that restores initial cache,
recurrent state and RNG. The callback must return dense logits in input
position order and include every vocabulary entry, not just chosen labels.

```python
from trainlab.answer_likelihood import score_answer, compare_candidates

# model, tokenizer, reset_state and torch are supplied by your own loader.
# This example assumes an ordinary causal-LM interface.
model.eval()
def forward(ids):
    inputs = torch.tensor([ids], device=next(model.parameters()).device)
    return model(input_ids=inputs, use_cache=False).logits[0]

report = score_answer(
    forward, reset_state, prompt_ids=prompt_ids, answer_ids=answer_ids,
    vocab_size=model.config.vocab_size,
    max_logit_elements=8_000_000,
)
```

The scorer uses prompt + answer[:-1] as input and reads the causal row
immediately before each answer token. It records the full-vocabulary
log probability, top-1 token, strict rank and tie count per answer position.
The sequence score is the sum of conditional log probabilities; the mean
token score is separate. Neither equals autonomous generation accuracy.
If an EOS token is part of the desired answer, explicitly include it.
Candidate comparison resets before each continuation, preserves the
full-vocabulary denominator and withholds rankings for incomplete panels.
Do not compare different tokenization conventions, truncated answers or
unequal conditioning as though they were matched experiments.

The element limit bounds declared logits processed by the scorer, not
peak memory, device residency, callback cost or actual FLOPs. The model
must implement the expected causal mask and position shift. Do not use
untrusted model code or callbacks. The input digest binds token declarations
and budget, not model identity or truthful execution; use existing TrainLab
prediction-artifact identities for checkpoint, tokenizer, data, code,
adapter, precision and configuration. Store raw captures only with
authorization. The caller must bind the initial state and instrumented
condition for original/edited/no-evidence and sham comparisons.

## Expansion acceptance map

| Capability | Missing next step | Minimum evidence |
| --- | --- | --- |
| Native FACPA/COG | Read/write/slot/state adapter on existing checkpoints | Replay parity, causal patching, state isolation, documented capture points |
| Native Atlas | Teacher/student block and expert adapter | Matched token positions, held-out likelihood, swap/reconstruction fidelity |
| Reader | Question-conditioned full-answer scoring and generation | Frozen natural document pairs, no-evidence and shortcut controls |
| Memory inspection | Address occupancy, collision, interference and retention | Actual slot traces plus independent behavioral intervention evidence |
| Architecture surgery | Learn block-interface maps and recovery | Matched held-out behavior, checkpoint lineage, recovery cost and ablations |
| Checkpoint portability | Manifest, restart and provider integration | Actual optimizer/RNG/sampler state, interrupted-run restoration |
| Training intelligence | Gradient, optimizer and capability trajectories | Frozen evaluation panel, measured overhead, real training failure controls |
| Inference | Complete-call GPU and CPU profiles | Synchronization, throughput, latency, allocated/reserved/persistent bytes |
| Discovery | Hypothesis ledger and experiment prioritization | Predeclared falsifiers, bounded budget, unresolved outcomes and fresh tests |
| Microscope | Offline linked layer/slot/time visualization | Real captured artifacts, accessible inspection and no invented data |

The existing diagnostic roadmap remains authoritative for the broader
workbench. This expansion does not claim that all listed tools exist.
Qualification must include software controls, independent exact-head
review, actual native checkpoint execution and separate scientific
acceptance. No research checkpoints are part of this public contribution.
