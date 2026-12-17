"""Bounded paired representation alignment for frozen neural captures."""

from __future__ import annotations

from .neural_pathway import _hash, _names, _vector


def compare_representations(
    rows, *, required_ids, max_elements=1_000_000, max_gram_work=100_000_000
):
    """Compare paired feature matrices with centered linear CKA.

    Each row contains id, group, reference and candidate vectors. Feature
    dimensions may differ. IDs must exactly cover the declared panel.
    CKA measures representational geometry, not equivalent intelligence.
    This uses CPU float64 and no trained alignment or evaluation tuning.
    """
    import torch

    ids = _names(required_ids, "required_ids")
    if not 3 <= len(ids) <= 1024 or len(rows) != len(ids):
        raise ValueError("invalid alignment panel size")
    if type(max_elements) is not int or not 1 <= max_elements <= 4_000_000:
        raise ValueError("invalid element budget")
    if type(max_gram_work) is not int or not 1 <= max_gram_work <= 200_000_000:
        raise ValueError("invalid Gram budget")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    ordered = [by_id[i] for i in ids]
    if any(not isinstance(r["group"], str) or not r["group"] for r in ordered):
        raise ValueError("invalid group")
    widths = {
        key: len(_vector(ordered[0][key])) for key in ("reference", "candidate")
    }
    n = len(ids)
    if n * sum(widths.values()) > max_elements:
        raise ValueError("alignment capture budget exceeded")
    if n * n * sum(widths.values()) > max_gram_work:
        raise ValueError("alignment Gram budget exceeded")
    matrices = {}
    for key, width in widths.items():
        if any(len(_vector(r[key])) != width for r in ordered):
            raise ValueError("inconsistent feature dimension")
        x = torch.tensor([r[key] for r in ordered], dtype=torch.float64, device="cpu")
        # Remove the reference row before scaling or averaging. Constant
        # columns become exact zeros, rather than floating-point mean residues.
        # The validated feature bound makes the subtraction safe in float64.
        x = x - x[0]
        scale = x.abs().max().item()
        x = x / scale if scale else x
        matrices[key] = x - x.mean(dim=0)
    a, b = matrices["reference"], matrices["candidate"]
    ga, gb = a @ a.T, b @ b.T
    na, nb = torch.linalg.vector_norm(ga).item(), torch.linalg.vector_norm(gb).item()
    degenerate = na == 0 or nb == 0
    cka = None if degenerate else ((ga / na) * (gb / nb)).sum().item()
    if cka is not None:
        cka = min(1.0, max(0.0, cka))
    # Direct error only makes sense in an externally declared common basis.
    return {
        "schema": "trainlab.representation-alignment.v1",
        "scientific_qualification": "NOT_QUALIFIED",
        "status": "INCONCLUSIVE" if degenerate else "TESTED",
        "input_sha256": _hash({
            "rows": rows, "required_ids": ids, "max_elements": max_elements,
            "max_gram_work": max_gram_work,
        }),
        "rows": n,
        "groups": len({r["group"] for r in ordered}),
        "widths": widths,
        "linear_cka": cka,
        "zero_centered_reference": na == 0,
        "zero_centered_candidate": nb == 0,
        "torch_version": str(torch.__version__),
        "interpretation": (
            "Paired centered geometry only; no proof of functional equivalence."
        ),
    }
