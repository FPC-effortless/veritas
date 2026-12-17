"""Bounded CPU weight-space inspection of explicitly selected trusted tensors."""

from __future__ import annotations

import math

MAX_ELEMENTS = 4_000_000
MAX_TOTAL_ELEMENTS = 40_000_000
MAX_SVD_WORK = 100_000_000


def inspect_parameters(model, *, parameter_names, reference=None, spectral_names=None,
                       max_elements=MAX_TOTAL_ELEMENTS):
    """Inspect selected named parameters; never loads checkpoints or trains a model.

    Optional reference is another compatible model. Exact name, shape and dtype
    must match for each comparison. Shared parameters follow named_parameters()
    deduplication. CPU dense real floating tensors only; trusted frozen models
    with no concurrent mutation. Spectra are opt-in for bounded 2D matrices.
    """
    import torch

    if (not isinstance(parameter_names, list) or not 1 <= len(parameter_names) <= 2048
            or any(not isinstance(n, str) or not n for n in parameter_names)
            or len(set(parameter_names)) != len(parameter_names)):
        raise ValueError("invalid parameter selection")
    if type(max_elements) is not int or not 1 <= max_elements <= MAX_TOTAL_ELEMENTS:
        raise ValueError("invalid parameter budget")
    if spectral_names is None:
        spectral_names = []
    if (not isinstance(spectral_names, list)
            or any(not isinstance(n, str) or n not in parameter_names for n in spectral_names)
            or len(set(spectral_names)) != len(spectral_names)):
        raise ValueError("invalid spectral selection")
    selected = dict(model.named_parameters())
    other = dict(reference.named_parameters()) if reference is not None else None
    total, svd_work = 0, 0

    def validate(tensor):
        if (not isinstance(tensor, torch.Tensor) or tensor.device.type != "cpu"
                or tensor.layout != torch.strided or not tensor.is_floating_point()
                or not 1 <= tensor.numel() <= MAX_ELEMENTS):
            raise ValueError("bounded dense real CPU parameter required")

    for name in parameter_names:
        if name not in selected or (other is not None and name not in other):
            raise ValueError("missing named parameter")
        t = selected[name]
        validate(t)
        total += t.numel()
        if other is not None:
            validate(other[name])
            if t.shape != other[name].shape or t.dtype != other[name].dtype:
                raise ValueError("reference shape or dtype mismatch")
            total += t.numel()
        if total > max_elements:
            raise ValueError("total parameter budget exceeded")
        if name in spectral_names:
            if t.ndim != 2:
                raise ValueError("spectral analysis requires a matrix")
            svd_work += t.numel() * min(t.shape)
            if svd_work > MAX_SVD_WORK or min(t.shape) > 512:
                raise ValueError("spectral work budget exceeded")

    def norm(x):
        scale = x.abs().max().item()
        return scale * torch.linalg.vector_norm(x / scale).item() if scale else 0.0

    def describe(x):
        finite = torch.isfinite(x)
        count = int(finite.sum().item())
        result = {"elements": x.numel(), "nonfinite_elements": x.numel() - count}
        if count != x.numel():
            return result
        scale = x.abs().max().item()
        if scale > 1e100:
            raise ValueError("parameter magnitude exceeds numeric contract")
        z = x / scale if scale else x
        rms = scale * z.square().mean().sqrt().item()
        result.update(
            mean=scale * z.mean().item(),
            rms=None if scale > 0 and rms == 0 else rms,
            l2=norm(x),
            min=x.min().item(),
            max=x.max().item(),
            max_abs=scale,
            exact_zero_elements=int((x == 0).sum().item()),
            rms_underflow=scale > 0 and rms == 0,
        )
        if x.ndim == 2:
            result["exact_zero_rows"] = int((x == 0).all(dim=1).sum().item())
            result["exact_zero_columns"] = int((x == 0).all(dim=0).sum().item())
        return result

    records = []
    incomplete = False
    with torch.no_grad():
        for name in parameter_names:
            t = selected[name]
            x = t.detach().to(dtype=torch.float64)
            result = {"name": name, "shape": list(t.shape), "dtype": str(t.dtype),
                      "statistics": describe(x)}
            if result["statistics"]["nonfinite_elements"]:
                incomplete = True
            if name in spectral_names:
                result["spectrum"] = None
                if not result["statistics"]["nonfinite_elements"]:
                    scale = result["statistics"]["max_abs"]
                    # Report normalized singular values to avoid overflow/underflow
                    # of individual singular values when rescaling extreme inputs.
                    s = torch.linalg.svdvals(x / scale if scale else x)
                    if not torch.isfinite(s).all().item():
                        incomplete = True
                    else:
                        values = s.tolist()
                        top = max(values)
                        tol = max(x.shape) * torch.finfo(torch.float64).eps * top
                        result["spectrum"] = {
                            "input_max_abs": scale, "normalized_singular_values": values,
                            "rank_at_machine_tolerance": sum(v > tol for v in values),
                            "normalized_rank_tolerance": tol,
                            "stable_rank": (
                                math.fsum((v / top) ** 2 for v in values) if top else 0.0
                            ),
                        }
            if other is not None:
                y = other[name].detach().to(dtype=torch.float64)
                ref = describe(y)
                result["reference_statistics"] = ref
                result["comparison"] = None
                if ref["nonfinite_elements"] or result["statistics"]["nonfinite_elements"]:
                    incomplete = True
                else:
                    difference = x - y
                    delta = norm(difference)
                    delta_scale = difference.abs().max().item()
                    scale = max(result["statistics"]["max_abs"], ref["max_abs"])
                    relative = 0.0
                    if delta_scale:
                        dn = torch.linalg.vector_norm(difference / delta_scale).item()
                        sn = max(
                            torch.linalg.vector_norm(x / scale).item(),
                            torch.linalg.vector_norm(y / scale).item(),
                        )
                        dm, de = math.frexp(delta_scale)
                        sm, se = math.frexp(scale)
                        relative = math.ldexp((dn / sn) * (dm / sm), de - se)
                    underflow = delta_scale > 0 and relative == 0.0
                    result["comparison"] = {
                        "exact_changed_elements": int((x != y).sum().item()),
                        "l2_change": delta,
                        "relative_l2_change": None if underflow else relative,
                        "relative_l2_underflow": underflow,
                    }
            records.append(result)
    return {
        "schema": "trainlab.parameter-inspection.v1",
        "status": "INCONCLUSIVE" if incomplete else "TESTED",
        "scientific_qualification": "NOT_QUALIFIED",
        "torch_version": str(torch.__version__),
        "selected_parameters": len(parameter_names),
        "available_named_parameters": len(selected),
        "planned_elements_including_reference": total,
        "planned_spectral_work": svd_work,
        "records": records,
        "scope": "Selected weight statistics, not learned semantic capabilities.",
    }
