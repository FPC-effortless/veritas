"""Public constructed ecosystem comparison and evidence falsifiers."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing

import pytest

pytest.importorskip("forge_data")
pytest.importorskip("trainlab")
pytest.importorskip("research_lab")

from research_lab.ecosystem import run, verify, verify_index
from trainlab.runner import LabError, digest, read_json, write_json


@pytest.fixture
def comparison(tmp_path):
    root = tmp_path / "comparison"
    report = run(root)
    return root, report


def test_full_ecosystem_comparison_is_reverified_and_never_promoted(comparison):
    root, report = comparison
    assert report["source_kind"] == "CONSTRUCTED"
    assert report["promotion"]["decision"] == "NOT_PROMOTED"
    assert report["training"]["status"] == "NOT_PERFORMED"
    assert report["results"]["public_evidence_reference"]["mean_reward"] == 1
    assert report["results"]["projection_trust"]["mean_reward"] == 0
    assert verify(root) == report
    evidence = read_json(root / "evidence.json")
    assert evidence["outcome"] == "OBSERVED"
    assert evidence["artifacts"][0]["content_sha256"] == digest(root / "comparison.json")
    assert "expected_value" not in json.dumps(evidence)
    assert "oracle" not in json.dumps(evidence)
    assert (root / "research_lab/lab.sqlite3").is_file()
    public = (root / "agents/dataset/validation.jsonl").read_text()
    assert '"oracle"' not in public and '"expected_value"' not in public


@pytest.mark.parametrize(
    "target", ["dataset", "oracle", "metrics", "report", "report_bytes", "run_metadata", "runtime"]
)
def test_changed_evidence_is_rejected(comparison, target):
    root, _ = comparison
    if target == "runtime":
        path = root / "agents/protocol.json"
        protocol = read_json(path)
        protocol["runtime"]["source_trees"]["investigation_world"] = "0" * 64
        write_json(path, protocol)
    elif target == "dataset":
        path = root / "agents/dataset/validation.jsonl"
        path.write_bytes(path.read_bytes() + b"\n")
    elif target == "oracle":
        path = root / "operator/episodes.json"
        values = read_json(path)
        values[0]["oracle"]["facts"][0]["expected_value"] = "ALTERED"
        write_json(path, values)
    elif target == "report":
        path = root / "comparison.json"
        report = read_json(path)
        report["results"]["projection_trust"]["mean_reward"] = 1
        write_json(path, report)
    elif target == "report_bytes":
        path = root / "comparison.json"
        path.write_text(json.dumps(read_json(path), separators=(",", ":")))
    else:
        directory = next((root / "runs").iterdir())
        path = directory / ("output/metrics.json" if target == "metrics" else "run.json")
        record = read_json(path)
        if target == "metrics":
            record["submission_count"] = 999
        else:
            record["budget"]["agent_invocations"] += 1
        write_json(path, record)
    with pytest.raises((LabError, ValueError)):
        verify(root)


def test_demo_refuses_overwrite(comparison):
    root, _ = comparison
    with pytest.raises((LabError, ValueError)):
        run(root)


def test_broken_verifier_controls_are_rejected(comparison, monkeypatch):
    from investigation_world.companyworld import verifier

    root, _ = comparison
    original = verifier.verify_companyworld

    def broken(*args, **kwargs):
        return original(*args, **kwargs).model_copy(update={"overall_reward": 1.0})

    monkeypatch.setattr(verifier, "verify_companyworld", broken)
    with pytest.raises((LabError, ValueError), match="control"):
        verify(root)


def test_raw_oracle_in_agent_payload_is_rejected(comparison, monkeypatch):
    from forge_data.dataset import Dataset

    root, _ = comparison
    original = Dataset.examples

    def leaked(self, *args, **kwargs):
        rows = original(self, *args, **kwargs)
        rows[0]["features"]["episode"]["oracle"] = {"fixture_marker": "MUST_NOT_REACH_AGENT"}
        return rows

    monkeypatch.setattr(Dataset, "examples", leaked)
    with pytest.raises((LabError, ValueError), match="public episode"):
        verify(root)


@pytest.mark.parametrize(
    "damage",
    [
        "missing_database",
        "unreadable_database",
        "missing_forge",
        "changed_run",
        "changed_pin",
        "missing_finding",
        "missing_link",
        "extra_derivation",
        "symlink",
        "partial_wal",
    ],
)
def test_incomplete_restored_research_index_is_rejected(comparison, damage):
    root, _ = comparison
    path = root / "research_lab/lab.sqlite3"
    if damage == "missing_database":
        path.unlink()
    elif damage == "unreadable_database":
        path.write_bytes(b"invalid database")
    elif damage == "symlink":
        path.rename(path.with_suffix(".original"))
        path.symlink_to(path.with_suffix(".original"))
    elif damage == "partial_wal":
        path.with_name(path.name + "-wal").write_bytes(b"incomplete")
    else:
        from research_lab.core import canonical, identity

        with closing(sqlite3.connect(path)) as db, db:
            if damage == "missing_forge":
                db.execute("DELETE FROM nodes WHERE id LIKE 'forge.%'")
            elif damage == "changed_run":
                body = {"source": "TrainLab", "status": "rewritten"}
                pin = identity({"kind": "evidence", "body": body})
                db.execute(
                    "UPDATE nodes SET body=?,pin=? WHERE id LIKE 'trainlab.%'",
                    (canonical(body), pin),
                )
            elif damage == "changed_pin":
                db.execute("UPDATE nodes SET pin='unbound' WHERE kind='finding'")
            elif damage == "missing_finding":
                db.execute("DELETE FROM nodes WHERE kind='finding'")
            elif damage == "missing_link":
                db.execute("DELETE FROM links WHERE rowid=(SELECT MIN(rowid) FROM links)")
            elif damage == "extra_derivation":
                db.execute(
                    "INSERT INTO links SELECT a.id,'derived_from',b.id FROM nodes a,nodes b "
                    "WHERE a.kind='finding' AND b.id LIKE 'forge.%'"
                )
    entries = set(path.parent.iterdir())
    with pytest.raises(LabError):
        verify(root)
    assert set(path.parent.iterdir()) == entries


def test_relocated_comparison_and_unrelated_research_survive_verification(comparison):
    from research_lab.core import Controller
    from research_lab.evidence import link, put_node

    root, report = comparison
    root = root.rename(root.with_name("restored comparison #1"))
    lab = Controller(root / "research_lab")
    put_node(lab, "later-review", "evidence", {"scope": "unrelated research"})
    with lab.connect() as db:
        finding = db.execute("SELECT id FROM nodes WHERE kind='finding'").fetchone()[0]
    link(lab, "later-review", "supports", finding)
    db_path = root / "research_lab/lab.sqlite3"
    before = {f.name: digest(f) for f in db_path.parent.iterdir()}
    assert verify(root) == report
    assert {f.name: digest(f) for f in db_path.parent.iterdir()} == before


def test_research_index_verification_observes_committed_wal(comparison):
    root, _ = comparison
    with closing(sqlite3.connect(root / "research_lab/lab.sqlite3")) as db:
        db.execute("DELETE FROM links")
        db.commit()
        with pytest.raises(LabError, match="research"):
            verify(root)


def test_index_only_verification_uses_original_report_pin_without_rescoring(
    comparison, monkeypatch
):
    root, _ = comparison
    path = root / "comparison.json"
    pin = digest(path)

    def unexpected_rescore(*args, **kwargs):
        pytest.fail("index-only verification must not execute the original scorer")

    monkeypatch.setattr("research_lab.ecosystem._assess", unexpected_rescore)
    assert verify_index(root, pin) == {
        "schema": "veritas.ecosystem-index-verification.v1",
        "comparison_sha256": pin,
        "research_index": "VERIFIED_AGAINST_PINNED_COMPARISON",
        "score_recomputation": "NOT_PERFORMED",
    }
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(LabError, match="pinned JSON"):
        verify_index(root, pin)


@pytest.mark.parametrize("damage", ["receipt", "manifest", "unsafe_run_id"])
def test_index_only_verification_rejects_invalid_references(comparison, damage):
    root, report = comparison
    result = report["results"]["projection_trust"]
    if damage == "unsafe_run_id":
        result["run_id"] = "../outside"
        write_json(root / "comparison.json", report)
    else:
        path = (
            root / "runs" / result["run_id"] / "run.json"
            if damage == "receipt"
            else root / "agents/dataset/manifest.json"
        )
        path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        verify_index(root, digest(root / "comparison.json"))


def test_index_check_rejects_receipt_replacement_during_validation(comparison, monkeypatch):
    from research_lab import adapters

    root, _ = comparison
    original_verify_run = adapters.verify_run

    def replace_and_restore(directory):
        path = directory / "run.json"
        original = path.read_bytes()
        replacement = path.with_suffix(".replacement")
        replacement.write_bytes(original + b"\n")
        replacement.replace(path)
        try:
            return original_verify_run(directory)
        finally:
            replacement.write_bytes(original)
            replacement.replace(path)

    monkeypatch.setattr(adapters, "verify_run", replace_and_restore)
    with pytest.raises(LabError, match="receipt changed"):
        verify_index(root, digest(root / "comparison.json"))
