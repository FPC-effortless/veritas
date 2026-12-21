"""Conservative, architecture-neutral mechanistic-operability evidence composition.

This module validates a declared evidence bundle and computes a weakest-link
verdict. It does not execute model callbacks, verify upstream receipts, inspect
private activations, or confer scientific qualification.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re

SCHEMA = "trainlab.mechanistic-operability-input.v1"
REPORT_SCHEMA = "trainlab.mechanistic-operability-report.v1"

STAGES = (
    "perception",
    "encoding",
    "storage",
    "retention",
    "retrieval",
    "integration",
    "execution",
)
HANDOFFS = tuple(zip(STAGES[:-1], STAGES[1:], strict=True))
DIMENSIONS = (
    "functional",
    "causal",
    "semantic",
    "temporal",
    "selective",
    "compositional",
    "computational",
    "restorative",
)

EVIDENCE_CLASSES = (
    "CONSTRUCTED_CONTROL",
    "OBSERVATIONAL_IMPORT",
    "NATIVE_CONTROLLED_EXECUTION",
    "INDEPENDENTLY_REPLAYED_NATIVE_EXECUTION",
)
_NATIVE_CLASSES = frozenset(
    ("NATIVE_CONTROLLED_EXECUTION", "INDEPENDENTLY_REPLAYED_NATIVE_EXECUTION")
)
_FINDING_STATUSES = frozenset(
    ("SUPPORTED", "CONTRADICTED", "UNKNOWN", "UNSUPPORTED", "NOT_APPLICABLE")
)
_CLAIM_TYPES = frozenset(("OBSERVED_EFFECT", "NECESSITY", "SUFFICIENCY"))
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ALIAS = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_SAFE_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
MAX_CANONICAL_BYTES = 2 * 1024 * 1024


class MechanisticOperabilityError(ValueError):
    """Raised when an operability evidence bundle violates its contract."""


def _fail(condition: bool, message: str) -> None:
    if not condition:
        raise MechanisticOperabilityError(message)


def _canonical(value: object) -> bytes:
    try:
        encoded = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise MechanisticOperabilityError("evidence must be finite canonical JSON") from exc
    _fail(len(encoded) <= MAX_CANONICAL_BYTES, "evidence bundle exceeds the size budget")
    return encoded


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _is_sha256(value: object) -> bool:
    return type(value) is str and _SHA256.fullmatch(value) is not None


def _text(value: object, name: str, *, limit: int = 256) -> str:
    _fail(
        type(value) is str and 0 < len(value.strip()) <= limit,
        f"{name} must be a non-empty string of at most {limit} characters",
    )
    return value.strip()


def _safe_alias(value: object, name: str) -> str:
    clean = _text(value, name, limit=80)
    _fail(_SAFE_ALIAS.fullmatch(clean) is not None, f"{name} must be a safe alias")
    return clean


def _safe_token(value: object, name: str, *, limit: int = 80) -> str:
    clean = _text(value, name, limit=limit)
    _fail(_SAFE_TOKEN.fullmatch(clean) is not None, f"{name} must be a safe token")
    return clean


def _hash(value: object, name: str) -> str:
    _fail(_is_sha256(value), f"{name} must be a lowercase SHA-256 digest")
    return value


def _exact_keys(value: object, expected: set[str], name: str) -> dict:
    _fail(type(value) is dict, f"{name} must be an object")
    _fail(set(value) == expected, f"{name} has missing or unsupported fields")
    return value


def _identity(value: object) -> tuple[dict, str, str]:
    fields = {
        "model_id",
        "source_sha256",
        "configuration_sha256",
        "checkpoint_sha256",
        "adapter_sha256",
        "dataset_sha256",
        "panel_sha256",
        "precision",
    }
    identity = _exact_keys(value, fields, "identity")
    clean = {
        "model_id": _safe_alias(identity["model_id"], "identity.model_id"),
        "source_sha256": _hash(identity["source_sha256"], "identity.source_sha256"),
        "configuration_sha256": _hash(
            identity["configuration_sha256"], "identity.configuration_sha256"
        ),
        "checkpoint_sha256": _hash(
            identity["checkpoint_sha256"], "identity.checkpoint_sha256"
        ),
        "adapter_sha256": _hash(identity["adapter_sha256"], "identity.adapter_sha256"),
        "dataset_sha256": _hash(identity["dataset_sha256"], "identity.dataset_sha256"),
        "panel_sha256": _hash(identity["panel_sha256"], "identity.panel_sha256"),
        "precision": _safe_token(identity["precision"], "identity.precision"),
    }
    model_identity = {
        key: clean[key]
        for key in (
            "model_id",
            "source_sha256",
            "configuration_sha256",
            "checkpoint_sha256",
            "adapter_sha256",
        )
    }
    return clean, _digest(model_identity), _digest(clean)


def _validate_evidence_fields(
    item: dict,
    *,
    status: str,
    model_identity_sha256: str,
    evaluation_identity_sha256: str,
    name: str,
) -> None:
    evidence_class = item["evidence_class"]
    evidence_sha256 = item["evidence_sha256"]
    declared_identity = item["model_identity_sha256"]
    declared_evaluation_identity = item["evaluation_identity_sha256"]
    rationale = item["rationale"]

    if evidence_class is not None:
        _fail(evidence_class in EVIDENCE_CLASSES, f"{name}.evidence_class is invalid")
    if evidence_sha256 is not None:
        _hash(evidence_sha256, f"{name}.evidence_sha256")
    if declared_identity is not None:
        _hash(declared_identity, f"{name}.model_identity_sha256")
        _fail(
            declared_identity == model_identity_sha256,
            f"{name} refers to a different model/source/checkpoint identity",
        )
    if declared_evaluation_identity is not None:
        _hash(declared_evaluation_identity, f"{name}.evaluation_identity_sha256")
        _fail(
            declared_evaluation_identity == evaluation_identity_sha256,
            f"{name} refers to a different dataset/evaluation-panel identity",
        )
    if rationale is not None:
        _text(rationale, f"{name}.rationale", limit=1000)

    if status in ("SUPPORTED", "CONTRADICTED"):
        _fail(
            evidence_class is not None
            and evidence_sha256 is not None
            and declared_identity is not None
            and declared_evaluation_identity is not None,
            f"{name} requires evidence and matching model plus evaluation identities",
        )
    elif status in ("UNSUPPORTED", "NOT_APPLICABLE"):
        _fail(rationale is not None, f"{name} requires a rationale")
        _fail(
            evidence_class is None
            and evidence_sha256 is None
            and declared_identity is None
            and declared_evaluation_identity is None,
            f"{name} cannot attach positive evidence to {status}",
        )
    else:
        supplied = (
            evidence_class is not None,
            evidence_sha256 is not None,
            declared_identity is not None,
            declared_evaluation_identity is not None,
        )
        _fail(
            len(set(supplied)) == 1,
            f"{name} must provide all evidence fields together or none",
        )


def _normalise_findings(
    rows: object,
    *,
    key: str,
    expected: tuple[str, ...],
    model_identity_sha256: str,
    evaluation_identity_sha256: str,
) -> dict[str, dict]:
    _fail(type(rows) is list, f"{key} must be a list")
    _fail(len(rows) <= len(expected), f"{key} contains more rows than the declared panel")
    result: dict[str, dict] = {}
    fields = {
        key,
        "status",
        "evidence_class",
        "evidence_sha256",
        "model_identity_sha256",
        "evaluation_identity_sha256",
        "rationale",
    }
    for index, row in enumerate(rows):
        item = _exact_keys(row, fields, f"{key}[{index}]")
        identifier = _text(item[key], f"{key}[{index}].{key}", limit=80)
        _fail(identifier in expected, f"unexpected {key} identifier: {identifier}")
        _fail(identifier not in result, f"duplicate {key} identifier: {identifier}")
        status = item["status"]
        _fail(
            type(status) is str and status in _FINDING_STATUSES,
            f"invalid status for {identifier}",
        )
        _validate_evidence_fields(
            item,
            status=status,
            model_identity_sha256=model_identity_sha256,
            evaluation_identity_sha256=evaluation_identity_sha256,
            name=identifier,
        )
        result[identifier] = {
            "status": status,
            "evidence_class": item["evidence_class"],
            "evidence_sha256": item["evidence_sha256"],
            "model_identity_sha256": item["model_identity_sha256"],
            "evaluation_identity_sha256": item["evaluation_identity_sha256"],
            "rationale_sha256": (
                _digest(item["rationale"]) if item["rationale"] is not None else None
            ),
        }

    for identifier in expected:
        result.setdefault(
            identifier,
            {
                "status": "UNKNOWN",
                "evidence_class": None,
                "evidence_sha256": None,
                "model_identity_sha256": None,
                "evaluation_identity_sha256": None,
                "rationale_sha256": _digest("No finding supplied."),
            },
        )
    return result


def _causal(
    value: object,
    *,
    mechanism_id: str,
    model_identity_sha256: str,
    evaluation_identity_sha256: str,
) -> dict:
    if value is None:
        return {
            "declared_status": "UNKNOWN",
            "status": "UNKNOWN",
            "claim_type": None,
            "evidence_class": None,
            "evidence_sha256": None,
            "evaluation_identity_sha256": None,
            "control_receipts": dict.fromkeys(
                ("focal_outcome", "baseline", "targeted", "sham", "unrelated")
            ),
            "native_supported": False,
            "native_contradiction": False,
            "rationale_sha256": _digest("No causal intervention evidence supplied."),
        }

    fields = {
        "status",
        "claim_type",
        "target_mechanism_id",
        "evidence_class",
        "evidence_sha256",
        "model_identity_sha256",
        "evaluation_identity_sha256",
        "focal_outcome_sha256",
        "baseline_sha256",
        "targeted_sha256",
        "sham_sha256",
        "unrelated_sha256",
        "rationale",
    }
    item = _exact_keys(value, fields, "causal")
    status = item["status"]
    _fail(
        type(status) is str and status in _FINDING_STATUSES - {"NOT_APPLICABLE"},
        "causal.status is invalid",
    )
    rationale = item["rationale"]
    if rationale is not None:
        _text(rationale, "causal.rationale", limit=1000)

    if status in ("SUPPORTED", "CONTRADICTED"):
        _fail(
            type(item["claim_type"]) is str and item["claim_type"] in _CLAIM_TYPES,
            "causal.claim_type must distinguish observed effect, necessity or sufficiency",
        )
        _fail(
            item["target_mechanism_id"] == mechanism_id,
            "causal evidence targets a different mechanism",
        )
        _fail(item["evidence_class"] in EVIDENCE_CLASSES, "causal evidence class is invalid")
        _hash(item["evidence_sha256"], "causal.evidence_sha256")
        _fail(
            item["model_identity_sha256"] == model_identity_sha256,
            "causal evidence refers to a different model/source/checkpoint identity",
        )
        _fail(
            item["evaluation_identity_sha256"] == evaluation_identity_sha256,
            "causal evidence refers to a different dataset/evaluation-panel identity",
        )
        for field in (
            "focal_outcome_sha256",
            "baseline_sha256",
            "targeted_sha256",
            "sham_sha256",
            "unrelated_sha256",
        ):
            _hash(item[field], f"causal.{field}")
        intervention_receipts = (
            item["baseline_sha256"],
            item["targeted_sha256"],
            item["sham_sha256"],
            item["unrelated_sha256"],
        )
        _fail(
            len(set(intervention_receipts)) == len(intervention_receipts),
            "causal baseline, target, sham and unrelated receipts must be distinct",
        )
    else:
        _fail(rationale is not None, "causal UNKNOWN/UNSUPPORTED finding requires rationale")
        for field in (
            "claim_type",
            "target_mechanism_id",
            "evidence_class",
            "evidence_sha256",
            "model_identity_sha256",
            "evaluation_identity_sha256",
            "focal_outcome_sha256",
            "baseline_sha256",
            "targeted_sha256",
            "sham_sha256",
            "unrelated_sha256",
        ):
            _fail(item[field] is None, f"causal.{field} must be null without a supported finding")

    evidence_class = item["evidence_class"]
    native = status in ("SUPPORTED", "CONTRADICTED") and evidence_class in _NATIVE_CLASSES
    if status == "SUPPORTED":
        public_status = "SUPPORTED" if native else "PROVISIONAL"
    elif status == "CONTRADICTED":
        public_status = "CONTRADICTED" if native else "PROVISIONAL_CONTRADICTION"
    else:
        public_status = status
    return {
        "declared_status": status,
        "status": public_status,
        "claim_type": item["claim_type"],
        "evidence_class": evidence_class,
        "evidence_sha256": item["evidence_sha256"],
        "evaluation_identity_sha256": item["evaluation_identity_sha256"],
        "control_receipts": {
            key: item[f"{key}_sha256"]
            for key in ("focal_outcome", "baseline", "targeted", "sham", "unrelated")
        },
        "native_supported": native and status == "SUPPORTED",
        "native_contradiction": native and status == "CONTRADICTED",
        "rationale_sha256": _digest(rationale) if rationale is not None else None,
    }


def _controllability(
    value: object,
    *,
    model_identity_sha256: str,
    evaluation_identity_sha256: str,
) -> dict:
    if value is None:
        return {
            "declared_status": "UNKNOWN",
            "status": "UNKNOWN",
            "evidence_class": None,
            "repetitions": 0,
            "native_controlled": False,
            "evidence_sha256": None,
            "evaluation_identity_sha256": None,
            "controls": dict.fromkeys(
                ("repeatability", "selectivity", "reversibility", "collateral")
            ),
            "rationale_sha256": _digest("No controllability evidence supplied."),
        }

    fields = {
        "status",
        "evidence_class",
        "evidence_sha256",
        "model_identity_sha256",
        "evaluation_identity_sha256",
        "repetitions",
        "repeatability_sha256",
        "selectivity_sha256",
        "reversibility_sha256",
        "collateral_sha256",
        "rationale",
    }
    item = _exact_keys(value, fields, "controllability")
    status = item["status"]
    _fail(
        type(status) is str and status in _FINDING_STATUSES - {"NOT_APPLICABLE"},
        "controllability.status is invalid",
    )
    repetitions = item["repetitions"]
    _fail(type(repetitions) is int and 0 <= repetitions <= 100000, "invalid repetition count")
    rationale = item["rationale"]
    if rationale is not None:
        _text(rationale, "controllability.rationale", limit=1000)

    component_fields = (
        "repeatability_sha256",
        "selectivity_sha256",
        "reversibility_sha256",
        "collateral_sha256",
    )
    if status in ("SUPPORTED", "CONTRADICTED"):
        _fail(
            item["evidence_class"] in EVIDENCE_CLASSES,
            "controllability evidence class is invalid",
        )
        _hash(item["evidence_sha256"], "controllability.evidence_sha256")
        _fail(
            item["model_identity_sha256"] == model_identity_sha256,
            "controllability evidence refers to a different model/source/checkpoint identity",
        )
        _fail(
            item["evaluation_identity_sha256"] == evaluation_identity_sha256,
            "controllability evidence refers to a different dataset/evaluation-panel identity",
        )
        for field in component_fields:
            _hash(item[field], f"controllability.{field}")
    else:
        _fail(rationale is not None, "controllability UNKNOWN/UNSUPPORTED requires rationale")
        _fail(
            item["evidence_class"] is None
            and item["evidence_sha256"] is None
            and item["model_identity_sha256"] is None
            and item["evaluation_identity_sha256"] is None
            and all(item[field] is None for field in component_fields),
            "controllability without a finding cannot attach evidence",
        )

    native = status in ("SUPPORTED", "CONTRADICTED") and item["evidence_class"] in _NATIVE_CLASSES
    if status == "CONTRADICTED" and native:
        public_status = "NOT_CONTROLLABLE"
    elif status == "UNSUPPORTED":
        public_status = "UNSUPPORTED"
    elif status == "SUPPORTED" and native and repetitions >= 2:
        public_status = "CONTROLLABLE"
    elif status == "SUPPORTED":
        public_status = "NOT_DEMONSTRATED"
    elif status == "CONTRADICTED":
        public_status = "PROVISIONAL_CONTRADICTION"
    else:
        public_status = status

    return {
        "declared_status": status,
        "status": public_status,
        "evidence_class": item["evidence_class"],
        "repetitions": repetitions,
        "native_controlled": public_status == "CONTROLLABLE",
        "evidence_sha256": item["evidence_sha256"],
        "evaluation_identity_sha256": item["evaluation_identity_sha256"],
        "controls": {
            "repeatability": item["repeatability_sha256"],
            "selectivity": item["selectivity_sha256"],
            "reversibility": item["reversibility_sha256"],
            "collateral": item["collateral_sha256"],
        },
        "rationale_sha256": _digest(rationale) if rationale is not None else None,
    }


def assess(protocol: object) -> dict:
    """Validate a bounded evidence bundle and return a weakest-link report.

    Evidence classes are declarative provenance labels. This function checks
    structure and cross-references, not the truth of upstream execution claims.
    """
    fields = {
        "schema",
        "protocol_version",
        "identity",
        "mechanism",
        "stages",
        "handoffs",
        "dimensions",
        "causal",
        "controllability",
    }
    data = _exact_keys(protocol, fields, "protocol")
    _fail(data["schema"] == SCHEMA, "unsupported mechanistic-operability schema")
    protocol_version = _safe_token(data["protocol_version"], "protocol_version", limit=40)

    identity, model_identity_sha256, full_identity_sha256 = _identity(data["identity"])
    mechanism = _exact_keys(data["mechanism"], {"id", "intended_role"}, "mechanism")
    mechanism = {
        "id": _safe_alias(mechanism["id"], "mechanism.id"),
        "intended_role_sha256": _digest(
            _text(mechanism["intended_role"], "mechanism.intended_role", limit=1000)
        ),
    }

    stages = _normalise_findings(
        data["stages"],
        key="stage",
        expected=STAGES,
        model_identity_sha256=model_identity_sha256,
        evaluation_identity_sha256=full_identity_sha256,
    )
    _fail(
        all(finding["status"] != "NOT_APPLICABLE" for finding in stages.values()),
        "every mechanistic chain stage must be assessed",
    )
    handoff_keys = tuple(f"{source}->{target}" for source, target in HANDOFFS)
    raw_handoffs = data["handoffs"]
    _fail(
        type(raw_handoffs) is list and len(raw_handoffs) <= len(HANDOFFS),
        "handoffs must be a bounded list",
    )
    handoff_rows = []
    for index, row in enumerate(raw_handoffs):
        item = _exact_keys(
            row,
            {
                "source",
                "target",
                "status",
                "evidence_class",
                "evidence_sha256",
                "model_identity_sha256",
                "evaluation_identity_sha256",
                "rationale",
            },
            f"handoffs[{index}]",
        )
        source = _text(item["source"], f"handoffs[{index}].source", limit=80)
        target = _text(item["target"], f"handoffs[{index}].target", limit=80)
        key = f"{source}->{target}"
        handoff_rows.append(
            {
                "handoff": key,
                "status": item["status"],
                "evidence_class": item["evidence_class"],
                "evidence_sha256": item["evidence_sha256"],
                "model_identity_sha256": item["model_identity_sha256"],
                "evaluation_identity_sha256": item["evaluation_identity_sha256"],
                "rationale": item["rationale"],
            }
        )
    normalized_handoffs = _normalise_findings(
        [
            {
                "handoff": row["handoff"],
                "status": row["status"],
                "evidence_class": row["evidence_class"],
                "evidence_sha256": row["evidence_sha256"],
                "model_identity_sha256": row["model_identity_sha256"],
                "evaluation_identity_sha256": row["evaluation_identity_sha256"],
                "rationale": row["rationale"],
            }
            for row in handoff_rows
        ],
        key="handoff",
        expected=handoff_keys,
        model_identity_sha256=model_identity_sha256,
        evaluation_identity_sha256=full_identity_sha256,
    )
    _fail(
        all(finding["status"] != "NOT_APPLICABLE" for finding in normalized_handoffs.values()),
        "every adjacent chain handoff must be assessed",
    )
    handoffs = [
        {
            "source": source,
            "target": target,
            **normalized_handoffs[f"{source}->{target}"],
        }
        for source, target in HANDOFFS
    ]

    dimensions = _normalise_findings(
        data["dimensions"],
        key="dimension",
        expected=DIMENSIONS,
        model_identity_sha256=model_identity_sha256,
        evaluation_identity_sha256=full_identity_sha256,
    )
    causal = _causal(
        data["causal"],
        mechanism_id=mechanism["id"],
        model_identity_sha256=model_identity_sha256,
        evaluation_identity_sha256=full_identity_sha256,
    )
    controllability = _controllability(
        data["controllability"],
        model_identity_sha256=model_identity_sha256,
        evaluation_identity_sha256=full_identity_sha256,
    )

    required_findings = (
        [("stage", key, value) for key, value in stages.items()]
        + [
            ("handoff", f"{row['source']}->{row['target']}", row)
            for row in handoffs
        ]
        + [("dimension", key, value) for key, value in dimensions.items()]
    )
    native_findings = [
        (kind, name, finding)
        for kind, name, finding in required_findings
        if finding["evidence_class"] in _NATIVE_CLASSES
    ]
    native_contradictions = [
        f"{kind}:{name}"
        for kind, name, finding in native_findings
        if finding["status"] == "CONTRADICTED"
    ]
    if causal["native_contradiction"]:
        native_contradictions.append("causal_contribution")

    all_required_native_supported = all(
        finding["status"] == "SUPPORTED" and finding["evidence_class"] in _NATIVE_CLASSES
        for _, _, finding in required_findings
    )
    has_native_evidence = bool(native_findings) or causal["native_supported"] or causal[
        "native_contradiction"
    ]
    all_unsupported = all(
        finding["status"] in ("UNSUPPORTED", "NOT_APPLICABLE")
        for _, _, finding in required_findings
    )

    if native_contradictions:
        overall = "NOT_OPERABLE"
    elif all_required_native_supported and causal["native_supported"]:
        overall = "OPERABLE"
    elif all_unsupported and not has_native_evidence:
        overall = "UNSUPPORTED"
    elif has_native_evidence:
        overall = "PARTIAL"
    else:
        overall = "INCONCLUSIVE"

    gaps = []
    for kind, name, finding in required_findings:
        if finding["status"] != "SUPPORTED" or finding["evidence_class"] not in _NATIVE_CLASSES:
            gaps.append(
                {
                    "kind": kind,
                    "item": name,
                    "reason": (
                        "CONTRADICTED"
                        if finding["status"] == "CONTRADICTED"
                        else "NOT_NATIVE_SUPPORTED"
                    ),
                }
            )
    if not causal["native_supported"]:
        gaps.append({"kind": "causal", "item": mechanism["id"], "reason": "NOT_NATIVE_SUPPORTED"})

    falsifiers = []
    if native_contradictions:
        falsifiers.append("NATIVE_COUNTEREVIDENCE")
    if gaps:
        falsifiers.append("INCOMPLETE_OR_NON_NATIVE_CHAIN")
    if not causal["native_supported"]:
        falsifiers.append("CAUSAL_CONTRIBUTION_NOT_ESTABLISHED")
    if controllability["status"] != "CONTROLLABLE":
        falsifiers.append("MECHANISTIC_CONTROLLABILITY_NOT_ESTABLISHED")

    report = {
        "schema": REPORT_SCHEMA,
        "protocol_version": protocol_version,
        "status": overall,
        "identity": identity,
        "identity_sha256": full_identity_sha256,
        "evaluation_identity_sha256": full_identity_sha256,
        "model_identity_sha256": model_identity_sha256,
        "mechanism": mechanism,
        "stages": [
            {"stage": stage, **stages[stage], "native_established": (
                stages[stage]["status"] == "SUPPORTED"
                and stages[stage]["evidence_class"] in _NATIVE_CLASSES
            )}
            for stage in STAGES
        ],
        "handoffs": [
            {
                **row,
                "native_established": row["status"] == "SUPPORTED"
                and row["evidence_class"] in _NATIVE_CLASSES,
            }
            for row in handoffs
        ],
        "dimensions": [
            {
                "dimension": dimension,
                **dimensions[dimension],
                "native_established": (
                    dimensions[dimension]["status"] == "SUPPORTED"
                    and dimensions[dimension]["evidence_class"] in _NATIVE_CLASSES
                ),
            }
            for dimension in DIMENSIONS
        ],
        "causal": causal,
        "controllability": controllability,
        "gaps": gaps,
        "native_contradictions": native_contradictions,
        "falsifiers": falsifiers,
        "coverage": {
            "stages_required": len(STAGES),
            "stages_native_established": sum(
                stages[x]["status"] == "SUPPORTED"
                and stages[x]["evidence_class"] in _NATIVE_CLASSES
                for x in STAGES
            ),
            "handoffs_required": len(HANDOFFS),
            "handoffs_native_established": sum(
                normalized_handoffs[f"{a}->{b}"]["status"] == "SUPPORTED"
                and normalized_handoffs[f"{a}->{b}"]["evidence_class"] in _NATIVE_CLASSES
                for a, b in HANDOFFS
            ),
            "dimensions_required": len(DIMENSIONS),
            "dimensions_native_established": sum(
                dimensions[x]["status"] == "SUPPORTED"
                and dimensions[x]["evidence_class"] in _NATIVE_CLASSES
                for x in DIMENSIONS
            ),
        },
        "scientific_qualification": "NOT_QUALIFIED",
        "provenance_verification": "NOT_VERIFIED",
        "evidence_boundary": (
            "Evidence classes and receipt digests are caller-declared provenance. "
            "This report checks structure, exact identity binding and conservative "
            "coverage; it does not execute adapters, verify receipt authenticity, "
            "or prove that an upstream intervention had the declared semantics. "
            "Constructed or observational evidence cannot establish native operability."
        ),
    }
    report["input_sha256"] = _digest(data)
    report["report_sha256"] = _digest(report)
    return copy.deepcopy(report)


def verify_report(report: object) -> bool:
    """Return whether the report's content digest matches its current contents.

    A matching hash detects accidental or unauthorised content changes only;
    it is not a digital signature or independent execution attestation.
    """
    if type(report) is not dict or report.get("schema") != REPORT_SCHEMA:
        return False
    expected = report.get("report_sha256")
    if not _is_sha256(expected):
        return False
    unsigned = copy.deepcopy(report)
    unsigned.pop("report_sha256", None)
    try:
        return _digest(unsigned) == expected
    except MechanisticOperabilityError:
        return False


__all__ = [
    "DIMENSIONS",
    "EVIDENCE_CLASSES",
    "HANDOFFS",
    "MechanisticOperabilityError",
    "REPORT_SCHEMA",
    "SCHEMA",
    "STAGES",
    "assess",
    "verify_report",
]
