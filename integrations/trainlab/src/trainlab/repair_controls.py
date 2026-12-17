"""Evidence-bound repair assessment and subspace gradient observations."""

from __future__ import annotations

import hashlib
import json
import math

MAX_CASES = 2048
MAX_VALUES = 2_000_000


def _digest(value):
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()).hexdigest()


def assess_repair(rows, *, required_ids, min_focal_gain, max_collateral_damage):
    """Assess paired exact-answer outcomes, with sham and independent random control.

    Each case declares a focal or collateral slice, a target and observed
    baseline, sham, candidate and control answers. Missing is never success.
    This is a deterministic acceptance screen, not a statistical generalization
    or verification that the named interventions actually executed.
    """
    if (type(rows) is not list or type(required_ids) is not list
            or not 1 <= len(rows) <= MAX_CASES or len(rows) != len(required_ids)
            or any(type(i) is not str or not i or len(i) > 256 for i in required_ids)
            or len(set(required_ids)) != len(required_ids)):
        raise ValueError("invalid paired panel")
    for threshold in (min_focal_gain, max_collateral_damage):
        if (type(threshold) not in (int, float) or not 0 <= threshold <= 1
                or not math.isfinite(threshold)):
            raise ValueError("threshold must be in [0,1]")
    by_id = {}
    for row in rows:
        if (type(row) is not dict or set(row) != {
            "id", "slice", "target", "baseline", "sham", "candidate", "control"
        } or type(row["id"]) is not str or row["id"] in by_id
                or row["slice"] not in ("focal", "collateral")
                or type(row["target"]) is not str or len(row["target"]) > 8192):
            raise ValueError("invalid repair row")
        if any(row[k] is not None and (type(row[k]) is not str or len(row[k]) > 8192)
               for k in ("baseline", "sham", "candidate", "control")):
            raise ValueError("invalid observed answer")
        by_id[row["id"]] = row
    if set(by_id) != set(required_ids):
        raise ValueError("case IDs must match exactly")
    slices = {}
    failures, missing = [], []
    for kind in ("focal", "collateral"):
        panel = [by_id[i] for i in required_ids if by_id[i]["slice"] == kind]
        if not panel:
            raise ValueError("both focal and collateral panels required")
        complete = []
        for row in panel:
            if row["baseline"] is not None and row["sham"] is not None:
                if row["baseline"] != row["sham"]:
                    failures.append(row["id"])
            if any(row[k] is None for k in ("baseline", "sham", "candidate", "control")):
                missing.append(row["id"])
            else:
                complete.append(row)
        metrics = None
        if len(complete) == len(panel):
            n = len(panel)
            baseline = sum(r["baseline"] == r["target"] for r in panel)
            candidate = sum(r["candidate"] == r["target"] for r in panel)
            control = sum(r["control"] == r["target"] for r in panel)
            damaged = [r["id"] for r in panel if r["baseline"] == r["target"]
                       and r["candidate"] != r["target"]]
            rescued = [r["id"] for r in panel if r["baseline"] != r["target"]
                       and r["candidate"] == r["target"]]
            metrics = {
                "baseline_accuracy": baseline / n,
                "candidate_accuracy": candidate / n,
                "control_accuracy": control / n,
                "candidate_gain": (candidate - baseline) / n,
                "gain_over_control": (candidate - control) / n,
                "baseline_correct": baseline,
                "damage_rate_among_baseline_correct": len(damaged) / baseline
                if baseline else None,
                "damaged_ids": damaged, "rescued_ids": rescued,
            }
        slices[kind] = {"expected": len(panel), "complete": len(complete), "metrics": metrics}
    status, decision = "INCONCLUSIVE", None
    if failures:
        status, decision = "FAILED", "SHAM_PARITY_FAILURE"
    elif not missing:
        f, c = slices["focal"]["metrics"], slices["collateral"]["metrics"]
        damage = c["damage_rate_among_baseline_correct"]
        if damage is not None:
            passed = (f["candidate_gain"] >= min_focal_gain
                      and f["gain_over_control"] > 0 and damage <= max_collateral_damage)
            status, decision = ("TESTED", "MEETS_DECLARED_SCREEN") if passed else (
                "FAILED", "DOES_NOT_MEET_DECLARED_SCREEN"
            )
    return {
        "schema": "trainlab.paired-repair-screen.v1",
        "status": status, "decision": decision,
        "scientific_qualification": "NOT_QUALIFIED",
        "input_sha256": _digest([rows, required_ids, min_focal_gain, max_collateral_damage]),
        "thresholds": {"min_focal_gain": min_focal_gain,
                       "max_collateral_damage": max_collateral_damage},
        "slices": slices, "missing_ids": missing, "sham_failures": failures,
        "scope": "Caller-declared paired outcomes; no claim of causal or statistical validity.",
    }


def inspect_subspace_gradients(gradient, *, basis_rows):
    """Measure captured gradient magnitude in a declared orthonormal slot basis.

    Does not execute backward, modify weights or qualify optimizer dynamics.
    Requires an actual gradient for the declared tensor, not its activation.
    """
    import torch

    if (not isinstance(gradient, torch.Tensor) or gradient.device.type != "cpu"
            or gradient.layout != torch.strided or not gradient.is_floating_point()
            or gradient.ndim != 2 or not 1 <= gradient.numel() <= MAX_VALUES
            or gradient.shape[0] > 1024):
        raise ValueError("bounded dense real CPU gradient matrix required")
    n, features = gradient.shape
    if (type(basis_rows) is not list or not 1 <= len(basis_rows) <= n
            or n * len(basis_rows) * (features + len(basis_rows)) > 100_000_000):
        raise ValueError("gradient projection budget exceeded")
    for row in basis_rows:
        if (type(row) is not list or len(row) != n
                or any(type(v) not in (float, int) or abs(v) > 1
                       or not math.isfinite(v) for v in row)):
            raise ValueError("invalid basis")
    with torch.no_grad():
        g = gradient.detach().to(dtype=torch.float64)
        if not torch.isfinite(g).all().item() or g.abs().max().item() > 1e100:
            raise ValueError("finite bounded gradient required")
        v = torch.tensor(basis_rows, dtype=torch.float64, device="cpu")
        rank = v.shape[0]
        if not torch.allclose(v @ v.T, torch.eye(rank, dtype=torch.float64, device="cpu"),
                              atol=1e-10, rtol=0):
            raise ValueError("orthonormal basis required")
        scale = g.abs().max().item()
        z = g / scale if scale else g
        if ((g != 0) & (z == 0)).any().item():
            raise ValueError("gradient normalization loses nonzero components")

        def norm(x):
            peak = x.abs().max().item()
            return peak * torch.linalg.vector_norm(x / peak).item() if peak else 0.0

        total = norm(z)
        coordinates = v @ z
        projected = norm(coordinates)
        residual = norm(z - v.T @ coordinates)
        ratio = projected / total if total else None
        remainder = residual / total if total else None
    return {
        "schema": "trainlab.gradient-subspace-inspection.v1",
        "status": "TESTED" if total else "INCONCLUSIVE",
        "scientific_qualification": "NOT_QUALIFIED",
        "shape": [n, features], "rank": rank, "torch_version": str(torch.__version__),
        "gradient_l2": total * scale, "projected_l2_fraction": ratio,
        "residual_l2_fraction": remainder,
        "exact_nonzero_gradient_values": int((g != 0).sum().item()),
        "input_sha256": _digest([g.tolist(), basis_rows]),
        "scope": "Observed gradient geometry only; no inferred training benefit.",
    }
