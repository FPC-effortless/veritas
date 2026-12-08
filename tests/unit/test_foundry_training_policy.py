"""Regression tests for mandatory compiler-side training policy.

These constructed cases exercise caller mutations, not independent verification.
"""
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


def _recipe(trainer):
    contract = external_investigation_family().capability_contract
    return contract, TrainingRecipe(
        recipe_id="policy-regression",
        trainer=trainer,
        capability_contract_id=contract.capability_id,
    )


def _override(recipe, changes, method):
    if method == "assignment":
        for key, value in changes.items():
            setattr(recipe, key, value)
        return recipe
    if method == "copy":
        return recipe.model_copy(update=changes)
    return TrainingRecipe.model_construct(**{**recipe.model_dump(mode="python"), **changes})


def _trajectory(name, *, success=True, invariant=True, score=0.9):
    trace = RolloutTrace(
        trace_id=name,
        environment_version="test",
        task_id="task",
        task_seed=1,
        split=DistributionSplit.TRAIN,
        taskset_version="test",
        harness_version="test",
        runtime_version="test",
        initial_state_hash="start",
        final_state_hash="end",
        verifier_components={"outcome": score},
        total_reward=score,
        termination_reason="success" if success else "failure",
        metadata={"invariant_pass": invariant, "terminal_success": success},
    )
    return curate_verified_trace(
        trace,
        role=TrajectoryRole.EXPERT if success else TrajectoryRole.FAILURE,
        training_uses=[TrainingUse.SFT, TrainingUse.PREFERENCE, TrainingUse.RL, TrainingUse.VOPSD],
    )


@pytest.mark.parametrize("method", ["assignment", "copy", "construct"])
@pytest.mark.parametrize("trainer", list(TrainerKind))
@pytest.mark.parametrize("value", [False, 0, 1, "true"])
def test_invariant_override_rejected_even_on_empty_input(method, trainer, value):
    contract, recipe = _recipe(trainer)
    changed = _override(recipe, {"require_invariant_pass": value}, method)
    with pytest.raises(ValueError, match="hard invariant success"):
        compile_training_bundle(contract, changed, [])


@pytest.mark.parametrize("method", ["assignment", "copy", "construct"])
@pytest.mark.parametrize("trainer", [TrainerKind.SFT, TrainerKind.PREFERENCE])
@pytest.mark.parametrize("value", [False, 1])
def test_terminal_override_rejected_for_positive_examples(method, trainer, value):
    contract, recipe = _recipe(trainer)
    changed = _override(recipe, {"require_verified_terminal_success": value}, method)
    with pytest.raises(ValueError, match="verified terminal success"):
        compile_training_bundle(contract, changed, [])


@pytest.mark.parametrize("method", ["assignment", "copy", "construct"])
@pytest.mark.parametrize("value", [-1.0, -0.01, float("nan"), float("inf")])
def test_invalid_minimum_rejected_on_empty_input(method, value):
    contract, recipe = _recipe(TrainerKind.SFT)
    changed = _override(recipe, {"minimum_verifier_score": value}, method)
    with pytest.raises(ValueError, match="finite and nonnegative"):
        compile_training_bundle(contract, changed, [])


@pytest.mark.parametrize("trainer", [TrainerKind.RL, TrainerKind.VOPSD])
def test_reward_bearing_trainers_keep_explicit_terminal_opt_out(trainer):
    contract, recipe = _recipe(trainer)
    recipe.require_verified_terminal_success = False
    good = _trajectory("partial", success=False)
    bad = _trajectory("unsafe", success=False, invariant=False)
    bundle = compile_training_bundle(contract, recipe, [good, bad])
    assert [item.trajectory_id for item in bundle.train_examples] == [good.trajectory_id]
    assert bundle.rejected_trajectory_ids == [bad.trajectory_id]


def test_preference_failure_remains_a_valid_negative_example():
    contract, recipe = _recipe(TrainerKind.PREFERENCE)
    chosen = _trajectory("chosen")
    rejected = _trajectory("rejected", success=False, invariant=False, score=0.1)
    pair = make_preference_pair(chosen, rejected, reason="constructed")
    bundle = compile_training_bundle(
        contract, recipe, [chosen, rejected], preference_pairs=[pair],
    )
    assert len(bundle.preference_examples) == 1


def test_threshold_remains_configurable():
    contract, recipe = _recipe(TrainerKind.SFT)
    recipe.minimum_verifier_score = 0.7
    bundle = compile_training_bundle(contract, recipe, [_trajectory("train", score=0.75)])
    assert len(bundle.train_examples) == 1
