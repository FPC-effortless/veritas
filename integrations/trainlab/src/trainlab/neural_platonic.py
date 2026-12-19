"""Calibrated cross-architecture geometry and dark-memory evidence gates.

These functions score caller-supplied frozen observations. They do not capture
models, attest adapters, establish semantic equivalence, or qualify a model.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from collections.abc import Mapping

from .neural_pathway import MAX_ROWS, _hash, _names, _vector


def _matrix(rows, key):
    import torch
    width = len(_vector(rows[0][key]))
    if any(len(_vector(row[key])) != width for row in rows):
        raise ValueError("inconsistent feature dimension")
    x = torch.tensor([row[key] for row in rows], dtype=torch.float64, device="cpu")
    if not bool(torch.isfinite(x).all()):
        raise ValueError("non-finite feature matrix")
    x = x - x[0]
    scale = x.abs().max().item()
    if scale:
        x = x / scale
    return x - x.mean(dim=0)


def _cka_from_gram(a, b):
    import torch
    na = torch.linalg.vector_norm(a).item()
    nb = torch.linalg.vector_norm(b).item()
    if na == 0 or nb == 0:
        return None
    return min(1.0, max(0.0, float(((a / na) * (b / nb)).sum().item())))


def _permutation_factory(rows, seed, blocked):
    """Shuffle entire groups of matching size within a declared stratum.

    Position within each group is the order in required_ids and must have the
    same meaning across groups. The caller owns exchangeability.
    """
    rng = random.Random(seed)
    n = len(rows)
    if not blocked:
        def unrestricted():
            order = list(range(n))
            rng.shuffle(order)
            return order
        return unrestricted
    blocks = {}
    for i, row in enumerate(rows):
        stratum = row.get("stratum", "")
        if not isinstance(stratum, str):
            raise ValueError("invalid stratum")
        blocks.setdefault(row["group"], []).append((i, stratum))
    buckets = {}
    for members in blocks.values():
        signature = tuple(stratum for _, stratum in members)
        buckets.setdefault(signature, []).append([i for i, _ in members])
    if not any(len(bucket) > 1 for bucket in buckets.values()):
        raise ValueError("no exchangeable groups for blocked permutation")
    def blocked_order():
        order = list(range(n))
        for bucket in buckets.values():
            donors = list(bucket)
            rng.shuffle(donors)
            for target, donor in zip(bucket, donors):
                for i, j in zip(target, donor):
                    order[i] = j
        return order
    return blocked_order


def _relabel_neighbors(neighbors, order):
    inverse = [0] * len(order)
    for i, j in enumerate(order):
        inverse[j] = i
    return [{inverse[j] for j in neighbors[i]} for i in order]


def calibrated_cka(rows, *, required_ids, permutations=999, seed=0,
                   max_elements=1_000_000, max_gram_work=100_000_000, blocked=False):
    """Linear CKA with row/column-permuted candidate-Gram empirical null.

    Rows contain id, group, reference and candidate vectors. The permutation
    null tests correspondence of paired examples, not independence of models.
    """
    import torch
    ids = _names(required_ids, "required_ids")
    if len(ids) < 4 or len(ids) > min(MAX_ROWS, 2048) or len(rows) != len(ids):
        raise ValueError("invalid calibrated CKA panel size")
    if type(permutations) is not int or not 99 <= permutations <= 9999:
        raise ValueError("permutations must be in [99, 9999]")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be nonnegative")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    ordered = [by_id[i] for i in ids]
    if any(not isinstance(r.get("group"), str) or not r["group"] for r in ordered):
        raise ValueError("invalid group")
    if len({r["group"] for r in ordered}) < 2:
        raise ValueError("at least two provenance groups are required")
    widths = {k: len(_vector(ordered[0][k])) for k in ("reference", "candidate")}
    n = len(ids)
    if n * sum(widths.values()) > max_elements or n*n*sum(widths.values()) > max_gram_work:
        raise ValueError("calibration work budget exceeded")
    x, y = _matrix(ordered, "reference"), _matrix(ordered, "candidate")
    gx, gy = x @ x.T, y @ y.T
    observed = _cka_from_gram(gx, gy)
    if observed is None:
        return {"schema":"trainlab.calibrated-cka.v1","status":"INCONCLUSIVE",
                "scientific_qualification":"NOT_QUALIFIED","linear_cka":None,
                "permutation_p_value":None,"null_mean":None,"null_sd":None,
                "permutations":0,"reason":"degenerate centered representation",
                "input_sha256":_hash({"rows":rows,"ids":ids,"seed":seed})}
    permutation = _permutation_factory(ordered, seed, blocked)
    null = []
    for _ in range(permutations):
        order = permutation()
        idx = torch.tensor(order, dtype=torch.long)
        permuted = gy.index_select(0, idx).index_select(1, idx)
        score = _cka_from_gram(gx, permuted)
        if score is not None:
            null.append(score)
    if len(null) != permutations:
        raise RuntimeError("permutation null unexpectedly degenerate")
    mean = math.fsum(null) / len(null)
    variance = math.fsum((v-mean)**2 for v in null) / (len(null)-1)
    p = (1 + sum(v >= observed for v in null)) / (permutations + 1)
    return {"schema":"trainlab.calibrated-cka.v1","status":"TESTED",
            "scientific_qualification":"NOT_QUALIFIED","linear_cka":observed,
            "permutation_p_value":p,"null_mean":mean,"null_sd":math.sqrt(variance),
            "observed_minus_null_mean":observed-mean,"permutations":permutations,
            "seed":seed,"blocked":blocked,"rows":n,"groups":len({r["group"] for r in ordered}),
            "widths":widths,"input_sha256":_hash({"rows":rows,"ids":ids,"seed":seed,
            "permutations":permutations,"blocked":blocked}),
            "interpretation":"Empirical row-correspondence test; not semantic equivalence."}


def _neighbors(vectors, k):
    distances = []
    for i, x in enumerate(vectors):
        row = []
        for j, y in enumerate(vectors):
            if i != j:
                row.append((math.dist(x, y), j))
        row.sort(key=lambda pair: (pair[0], pair[1]))
        distances.append({j for _, j in row[:k]})
    return distances


def local_neighborhood_alignment(rows, *, required_ids, k=5, permutations=999, seed=0, blocked=False):
    """Compare k-nearest-neighbor sets across unequal-width paired features.

    Reports mean per-row Jaccard overlap and an empirical row-correspondence
    null. Ties are deterministic by panel order; no fitted projection is used.
    """
    ids = _names(required_ids, "required_ids")
    n = len(ids)
    if n < 5 or n > 2048 or len(rows) != n:
        raise ValueError("invalid neighborhood panel size")
    if type(k) is not int or not 1 <= k < n-1:
        raise ValueError("k must be in [1, n-2]")
    if type(permutations) is not int or not 99 <= permutations <= 9999:
        raise ValueError("permutations must be in [99, 9999]")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be nonnegative")
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != n or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    ordered = [by_id[i] for i in ids]
    if any(not isinstance(r.get("group"), str) or not r["group"] for r in ordered):
        raise ValueError("invalid group")
    a = [_vector(r["reference"]) for r in ordered]
    b = [_vector(r["candidate"]) for r in ordered]
    if sum(map(len,a))+sum(map(len,b)) > 4_000_000:
        raise ValueError("neighborhood feature budget exceeded")
    na, nb = _neighbors(a,k), _neighbors(b,k)
    scores = [len(x & y)/len(x | y) for x,y in zip(na,nb)]
    observed = math.fsum(scores)/n
    rng = random.Random(seed)
    order = list(range(n))
    null = []
    for _ in range(permutations):
        rng.shuffle(order)
        permuted = _relabel_neighbors(nb, order)
        null.append(math.fsum(len(x & y)/len(x | y) for x,y in zip(na,permuted))/n)
    mean = math.fsum(null)/len(null)
    sd = math.sqrt(math.fsum((v-mean)**2 for v in null)/(len(null)-1))
    p = (1+sum(v>=observed for v in null))/(permutations+1)
    return {"schema":"trainlab.local-neighborhood-alignment.v1","status":"TESTED",
            "scientific_qualification":"NOT_QUALIFIED","k":k,"rows":n,
            "mean_jaccard_overlap":observed,"permutation_null_mean":mean,
            "permutation_null_sd":sd,"permutation_p_value":p,
            "observed_minus_null_mean":observed-mean,"permutations":permutations,
            "seed":seed,"blocked":blocked,"input_sha256":_hash({"rows":rows,"ids":ids,"k":k,
            "permutations":permutations,"seed":seed}),
            "interpretation":"Local rank agreement on this panel; not shared semantics."}


def dark_memory_evidence(rows, *, required_ids):
    """Apply a conservative five-level dark-memory evidence ladder.

    Each case declares booleans for trace_retained, diagnostic_recoverable,
    native_address_correct, causal_correct_source, functional_correct and
    controls: capture_parity, sham_parity, wrong_source_rejected,
    no_evidence_rejected, unrelated_record_preserved. Missing/invalid fields
    are INCONCLUSIVE. This scores supplied evidence; it does not verify it.
    """
    ids = _names(required_ids, "required_ids")
    if len(ids) > MAX_ROWS or len(rows) != len(ids):
        raise ValueError("invalid dark-memory panel size")
    by_id = {r["id"]:r for r in rows}
    if len(by_id) != len(rows) or set(by_id) != set(ids):
        raise ValueError("panel IDs must match exactly")
    levels = ("trace_retained","diagnostic_recoverable","native_address_correct",
              "causal_correct_source","functional_correct")
    controls = ("capture_parity","sham_parity","wrong_source_rejected",
                "no_evidence_rejected","unrelated_record_preserved")
    counts = {k:0 for k in levels}
    missing = 0
    cases = []
    for case_id in ids:
        row = by_id[case_id]
        if not isinstance(row.get("controls"), Mapping):
            missing += 1
            cases.append({"id":case_id,"status":"INCONCLUSIVE","levels":{k:None for k in levels}})
            continue
        values = [row.get(k) for k in levels] + [row["controls"].get(k) for k in controls]
        if any(type(v) is not bool for v in values):
            missing += 1
            cases.append({"id":case_id,"status":"INCONCLUSIVE","levels":{k:None for k in levels}})
            continue
        c = row["controls"]
        eligible = all(c[k] for k in controls)
        result = {}
        prior = True
        for level in levels:
            prior = prior and row[level]
            result[level] = bool(prior and (eligible if level in
                ("causal_correct_source","functional_correct") else True))
            counts[level] += int(result[level])
        cases.append({"id":case_id,"status":"TESTED" if eligible else "CONTROL_FAILED",
                      "controls_pass":eligible,"levels":result})
    return {"schema":"trainlab.dark-memory-evidence.v1",
            "scientific_qualification":"NOT_QUALIFIED",
            "status":"INCONCLUSIVE" if missing else "TESTED",
            "required_cases":len(ids),"missing_cases":missing,
            "counts":counts,"rates":{k:(v/len(ids) if not missing else None)
            for k,v in counts.items()},"cases":cases,
            "interpretation":"Evidence ladder is conjunctive; trace or probe success alone is not functional recall."}
