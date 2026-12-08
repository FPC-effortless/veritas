"""Constructed regression tests for the legacy training compiler admission boundary."""
import pytest

from investigation_world.foundry import (
    DistributionSplit,
    RolloutTrace,
    TrainerKind,
    TrainingRecipe,
    TrainingUse,
    TrajectoryRole,
    compile_training_bundle,
    curate_verified_trace,
    external_investigation_family,
    make_preference_pair,
)


def _trajectory(name, *, split=DistributionSplit.TRAIN, score=1.0, invariant=True):
    trace = RolloutTrace(
        trace_id=name, environment_version="test", task_id="task",
        task_seed=1, split=split, taskset_version="test",
        harness_version="test", runtime_version="test",
        initial_state_hash="start", final_state_hash="end",
        verifier_components={"outcome": score}, total_reward=score,
        termination_reason="success" if score >= 0.8 else "failure",
        metadata={"invariant_pass": invariant},
    )
    return curate_verified_trace(
        trace, role=TrajectoryRole.EXPERT if score >= 0.8 else TrajectoryRole.FAILURE,
        training_uses=[TrainingUse.SFT, TrainingUse.PREFERENCE],
    )


def _contract_recipe(trainer=TrainerKind.SFT):
    contract = external_investigation_family().capability_contract
    recipe = TrainingRecipe(
        recipe_id="admission-test", trainer=trainer,
        capability_contract_id=contract.capability_id,
    )
    return contract, recipe


@pytest.mark.parametrize("split", [
    DistributionSplit.IID_TEST, DistributionSplit.OOD, DistributionSplit.ADVERSARIAL,
])
def test_reconfigured_recipe_cannot_admit_heldout(split):
    contract, recipe = _contract_recipe()
    recipe.train_splits.append(split)
    recipe.heldout_splits.remove(split)
    with pytest.raises(ValueError, match="split isolation"):
        compile_training_bundle(contract, recipe, [_trajectory("heldout", split=split)])


def test_wrapper_cannot_relabel_heldout_trace():
    contract, recipe = _contract_recipe()
    row = _trajectory("heldout", split=DistributionSplit.OOD)
    row.split = DistributionSplit.TRAIN
    with pytest.raises(ValueError, match="source trace"):
        compile_training_bundle(contract, recipe, [row])


def test_duplicate_trajectory_rejected():
    contract, recipe = _contract_recipe()
    row = _trajectory("train")
    with pytest.raises(ValueError, match="duplicate trajectory"):
        compile_training_bundle(contract, recipe, [row, row])


def test_nonfinite_score_not_admitted():
    contract, recipe = _contract_recipe()
    row = _trajectory("train")
    row.assessment.verifier_score = float("nan")
    bundle = compile_training_bundle(contract, recipe, [row])
    assert not bundle.train_examples
    assert bundle.rejected_trajectory_ids == [row.trajectory_id]


def test_preference_chosen_must_pass_hard_invariants():
    contract, recipe = _contract_recipe(TrainerKind.PREFERENCE)
    chosen = _trajectory("chosen", invariant=False)
    rejected = _trajectory("rejected", score=0.2)
    pair = make_preference_pair(chosen, rejected, reason="constructed")
    bundle = compile_training_bundle(
        contract, recipe, [chosen, rejected], preference_pairs=[pair],
    )
    assert not bundle.preference_examples


def test_preference_rejected_must_be_authorized_for_preference():
    contract, recipe = _contract_recipe(TrainerKind.PREFERENCE)
    chosen = _trajectory("chosen")
    rejected = _trajectory("rejected", score=0.2)
    rejected.training_uses = [TrainingUse.EVAL_ONLY]
    pair = make_preference_pair(chosen, rejected, reason="constructed")
    bundle = compile_training_bundle(
        contract, recipe, [chosen, rejected], preference_pairs=[pair],
    )
    assert not bundle.preference_examples


@pytest.mark.parametrize("field,value,error", [
    ("task_id", "wrong-task", "task identity mismatch"),
    ("score_margin", 0.99, "score margin mismatch"),
])
def test_preference_pair_metadata_checked(field, value, error):
    contract, recipe = _contract_recipe(TrainerKind.PREFERENCE)
    chosen = _trajectory("chosen")
    rejected = _trajectory("rejected", score=0.2)
    pair = make_preference_pair(chosen, rejected, reason="constructed")
    setattr(pair, field, value)
    with pytest.raises(ValueError, match=error):
        compile_training_bundle(
            contract, recipe, [chosen, rejected], preference_pairs=[pair],
        )


def test_valid_preference_retained():
    contract, recipe = _contract_recipe(TrainerKind.PREFERENCE)
    chosen = _trajectory("chosen")
    rejected = _trajectory("rejected", score=0.2)
    pair = make_preference_pair(chosen, rejected, reason="constructed")
    bundle = compile_training_bundle(
        contract, recipe, [chosen, rejected], preference_pairs=[pair],
    )
    assert len(bundle.preference_examples) == 1
    assert bundle.preference_examples[0].score_margin == 0.8
