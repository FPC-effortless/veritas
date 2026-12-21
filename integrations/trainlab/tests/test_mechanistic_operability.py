import copy
import hashlib
import json
import unittest

import trainlab.mechanistic_operability


IDENTITY = {
    "model_id": "fixture-model-v1",
    "source_sha256": "1" * 64,
    "configuration_sha256": "2" * 64,
    "checkpoint_sha256": "3" * 64,
    "adapter_sha256": "4" * 64,
    "dataset_sha256": "5" * 64,
    "panel_sha256": "6" * 64,
    "precision": "float32",
}


def digest(value):
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


EVALUATION_IDENTITY_SHA256 = digest(IDENTITY)

MODEL_IDENTITY_SHA256 = digest(
    {
        key: IDENTITY[key]
        for key in (
            "model_id",
            "source_sha256",
            "configuration_sha256",
            "checkpoint_sha256",
            "adapter_sha256",
        )
    }
)


def finding(kind, name, *, status="SUPPORTED", evidence_class="NATIVE_CONTROLLED_EXECUTION"):
    return {
        kind: name,
        "status": status,
        "evidence_class": evidence_class if status in ("SUPPORTED", "CONTRADICTED") else None,
        "evidence_sha256": "a" * 64 if status in ("SUPPORTED", "CONTRADICTED") else None,
        "model_identity_sha256": (
            MODEL_IDENTITY_SHA256 if status in ("SUPPORTED", "CONTRADICTED") else None
        ),
        "evaluation_identity_sha256": (
            EVALUATION_IDENTITY_SHA256 if status in ("SUPPORTED", "CONTRADICTED") else None
        ),
        "rationale": (
            "Declared fixture finding."
            if status in ("UNSUPPORTED", "NOT_APPLICABLE")
            else None
        ),
    }


def causal(*, status="SUPPORTED", evidence_class="NATIVE_CONTROLLED_EXECUTION"):
    supported = status in ("SUPPORTED", "CONTRADICTED")
    return {
        "status": status,
        "claim_type": "OBSERVED_EFFECT" if supported else None,
        "target_mechanism_id": "persistent-memory" if supported else None,
        "evidence_class": evidence_class if supported else None,
        "evidence_sha256": "b" * 64 if supported else None,
        "model_identity_sha256": MODEL_IDENTITY_SHA256 if supported else None,
        "evaluation_identity_sha256": EVALUATION_IDENTITY_SHA256 if supported else None,
        "focal_outcome_sha256": "c" * 64 if supported else None,
        "baseline_sha256": "d" * 64 if supported else None,
        "targeted_sha256": "e" * 64 if supported else None,
        "sham_sha256": "f" * 64 if supported else None,
        "unrelated_sha256": "0" * 64 if supported else None,
        "rationale": "No causal evidence was admitted." if not supported else None,
    }


def controllability(
    *,
    status="SUPPORTED",
    evidence_class="NATIVE_CONTROLLED_EXECUTION",
    repetitions=3,
):
    supported = status in ("SUPPORTED", "CONTRADICTED")
    return {
        "status": status,
        "evidence_class": evidence_class if supported else None,
        "evidence_sha256": "7" * 64 if supported else None,
        "model_identity_sha256": MODEL_IDENTITY_SHA256 if supported else None,
        "evaluation_identity_sha256": EVALUATION_IDENTITY_SHA256 if supported else None,
        "repetitions": repetitions,
        "repeatability_sha256": "8" * 64 if supported else None,
        "selectivity_sha256": "9" * 64 if supported else None,
        "reversibility_sha256": "a" * 64 if supported else None,
        "collateral_sha256": "b" * 64 if supported else None,
        "rationale": "No controllability evidence was admitted." if not supported else None,
    }


def protocol():
    return {
        "schema": trainlab.mechanistic_operability.SCHEMA,
        "protocol_version": "1",
        "identity": copy.deepcopy(IDENTITY),
        "mechanism": {
            "id": "persistent-memory",
            "intended_role": "Preserve and supply task-relevant facts to answer generation.",
        },
        "stages": [finding("stage", stage) for stage in trainlab.mechanistic_operability.STAGES],
        "handoffs": [
            {
                "source": source,
                "target": target,
                "status": "SUPPORTED",
                "evidence_class": "NATIVE_CONTROLLED_EXECUTION",
                "evidence_sha256": "c" * 64,
                "model_identity_sha256": MODEL_IDENTITY_SHA256,
                "evaluation_identity_sha256": EVALUATION_IDENTITY_SHA256,
                "rationale": None,
            }
            for source, target in trainlab.mechanistic_operability.HANDOFFS
        ],
        "dimensions": [
            finding("dimension", dimension)
            for dimension in trainlab.mechanistic_operability.DIMENSIONS
        ],
        "causal": causal(),
        "controllability": controllability(),
    }


class MechanisticOperabilityTests(unittest.TestCase):
    def test_complete_native_chain_and_all_dimensions_are_operable(self):
        report = trainlab.mechanistic_operability.assess(protocol())
        self.assertEqual(report["status"], "OPERABLE")
        self.assertEqual(report["scientific_qualification"], "NOT_QUALIFIED")
        self.assertEqual(report["coverage"]["stages_native_established"], 7)
        self.assertEqual(report["coverage"]["handoffs_native_established"], 6)
        self.assertEqual(report["coverage"]["dimensions_native_established"], 8)
        self.assertEqual(report["controllability"]["status"], "CONTROLLABLE")
        self.assertTrue(trainlab.mechanistic_operability.verify_report(report))

    def test_constructed_controls_cannot_establish_native_operability(self):
        data = protocol()
        for collection in ("stages", "dimensions"):
            for row in data[collection]:
                row["evidence_class"] = "CONSTRUCTED_CONTROL"
        for row in data["handoffs"]:
            row["evidence_class"] = "CONSTRUCTED_CONTROL"
        data["causal"]["evidence_class"] = "CONSTRUCTED_CONTROL"
        data["controllability"]["evidence_class"] = "CONSTRUCTED_CONTROL"

        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "INCONCLUSIVE")
        self.assertEqual(report["causal"]["status"], "PROVISIONAL")
        self.assertEqual(report["controllability"]["status"], "NOT_DEMONSTRATED")
        self.assertEqual(report["coverage"]["stages_native_established"], 0)

    def test_native_counterevidence_fails_the_weakest_link(self):
        data = protocol()
        data["stages"][3]["status"] = "CONTRADICTED"
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "NOT_OPERABLE")
        self.assertEqual(report["native_contradictions"], ["stage:retention"])
        self.assertIn("NATIVE_COUNTEREVIDENCE", report["falsifiers"])

    def test_missing_stage_and_handoff_are_not_averaged_away(self):
        data = protocol()
        data["stages"] = [row for row in data["stages"] if row["stage"] != "retrieval"]
        data["handoffs"] = [
            row
            for row in data["handoffs"]
            if not (row["source"] == "retention" and row["target"] == "retrieval")
        ]
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "PARTIAL")
        self.assertEqual(report["coverage"]["stages_native_established"], 6)
        self.assertEqual(report["coverage"]["handoffs_native_established"], 5)
        self.assertTrue(
            any(row["item"] == "retrieval" and row["kind"] == "stage" for row in report["gaps"])
        )

    def test_native_causal_claim_requires_all_four_control_receipts(self):
        data = protocol()
        data["causal"]["sham_sha256"] = None
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_causal_control_arms_must_have_distinct_receipts(self):
        data = protocol()
        data["causal"]["sham_sha256"] = data["causal"]["baseline_sha256"]
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_causal_receipt_must_bind_the_same_model_checkpoint(self):
        data = protocol()
        data["causal"]["model_identity_sha256"] = "f" * 64
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_causal_receipt_must_bind_the_same_evaluation_panel(self):
        data = protocol()
        data["causal"]["evaluation_identity_sha256"] = "f" * 64
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_controllability_requires_repeated_native_interventions(self):
        data = protocol()
        data["controllability"]["repetitions"] = 1
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "OPERABLE")
        self.assertEqual(report["controllability"]["status"], "NOT_DEMONSTRATED")

    def test_controllability_reports_native_counterevidence_separately(self):
        data = protocol()
        data["controllability"]["status"] = "CONTRADICTED"
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "OPERABLE")
        self.assertEqual(report["controllability"]["status"], "NOT_CONTROLLABLE")

    def test_missing_evidence_is_unknown_not_a_pass(self):
        data = protocol()
        data["dimensions"] = [
            row for row in data["dimensions"] if row["dimension"] != "semantic"
        ]
        report = trainlab.mechanistic_operability.assess(data)
        semantic = next(row for row in report["dimensions"] if row["dimension"] == "semantic")
        self.assertEqual(semantic["status"], "UNKNOWN")
        self.assertFalse(semantic["native_established"])
        self.assertEqual(report["status"], "PARTIAL")

    def test_not_applicable_requires_an_explicit_rationale(self):
        data = protocol()
        row = data["dimensions"][0]
        row.update(
            status="NOT_APPLICABLE",
            evidence_class=None,
            evidence_sha256=None,
            model_identity_sha256=None,
            evaluation_identity_sha256=None,
            rationale=None,
        )
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)
        row["rationale"] = "This dimension is outside the declared mechanism scope."
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "PARTIAL")

    def test_chain_stages_and_handoffs_cannot_be_not_applicable(self):
        data = protocol()
        stage = data["stages"][0]
        stage.update(
            status="NOT_APPLICABLE",
            evidence_class=None,
            evidence_sha256=None,
            model_identity_sha256=None,
            evaluation_identity_sha256=None,
            rationale="Perception is outside the adapter scope.",
        )
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

        data = protocol()
        handoff = data["handoffs"][0]
        handoff.update(
            status="NOT_APPLICABLE",
            evidence_class=None,
            evidence_sha256=None,
            model_identity_sha256=None,
            evaluation_identity_sha256=None,
            rationale="The handoff is outside the adapter scope.",
        )
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_duplicate_findings_are_rejected(self):
        data = protocol()
        data["stages"].append(copy.deepcopy(data["stages"][0]))
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_all_unsupported_is_reported_as_unsupported(self):
        data = protocol()
        for collection in ("stages", "dimensions"):
            for row in data[collection]:
                row.update(
                    status="UNSUPPORTED",
                    evidence_class=None,
                    evidence_sha256=None,
                    model_identity_sha256=None,
                    evaluation_identity_sha256=None,
                    rationale="The adapter does not expose this observation.",
                )
        for row in data["handoffs"]:
            row.update(
                status="UNSUPPORTED",
                evidence_class=None,
                evidence_sha256=None,
                model_identity_sha256=None,
                evaluation_identity_sha256=None,
                rationale="The adapter does not expose this handoff.",
            )
        data["causal"] = causal(status="UNKNOWN")
        report = trainlab.mechanistic_operability.assess(data)
        self.assertEqual(report["status"], "UNSUPPORTED")

    def test_report_digest_detects_post_assessment_mutation(self):
        report = trainlab.mechanistic_operability.assess(protocol())
        report["stages"][0]["status"] = "CONTRADICTED"
        self.assertFalse(trainlab.mechanistic_operability.verify_report(report))

    def test_invalid_status_type_is_rejected_cleanly(self):
        data = protocol()
        data["stages"][0]["status"] = []
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_raw_activation_or_answer_payload_is_rejected(self):
        data = protocol()
        data["stages"][0]["activation_tensor"] = [1.0, 2.0]
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_public_report_hashes_free_text_and_requires_safe_aliases(self):
        data = protocol()
        private_reason = "PRIVATE ANSWER: the hidden target is blue."
        data["dimensions"][0].update(
            status="UNSUPPORTED",
            evidence_class=None,
            evidence_sha256=None,
            model_identity_sha256=None,
            evaluation_identity_sha256=None,
            rationale=private_reason,
        )
        report = trainlab.mechanistic_operability.assess(data)
        self.assertNotIn(private_reason, repr(report))
        self.assertNotIn(data["mechanism"]["intended_role"], repr(report))
        self.assertIn("intended_role_sha256", report["mechanism"])
        self.assertIsNotNone(report["dimensions"][0]["rationale_sha256"])

        data = protocol()
        data["identity"]["model_id"] = "private/checkpoint/path"
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)

    def test_wrong_schema_is_rejected(self):
        data = protocol()
        data["schema"] = "trainlab.some-other-schema.v1"
        with self.assertRaises(trainlab.mechanistic_operability.MechanisticOperabilityError):
            trainlab.mechanistic_operability.assess(data)


if __name__ == "__main__":
    unittest.main()
