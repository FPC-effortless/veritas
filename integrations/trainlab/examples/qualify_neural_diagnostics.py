"""Fail-closed neural diagnostics acceptance check for a local installation."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unittest
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="Write a new acceptance receipt")
    args = parser.parse_args()
    if args.json is not None and args.json.exists():
        parser.error("receipt path must not exist")
    try:
        import torch

        from trainlab import (
            neural_alignment,
            neural_campaign,
            neural_capture,
            neural_pathway,
            neural_readers,
            neural_retention,
        )
    except ImportError as exc:
        print(f"NOT_READY: {exc}", file=sys.stderr)
        return 2

    # Record the resolved package source hashes, including editable installs.
    modules = (
        neural_alignment, neural_campaign, neural_capture, neural_pathway,
        neural_readers, neural_retention,
    )
    source_hashes = {
        module.__name__: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
        for module in modules
    }
    suite = unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parents[1] / "tests"), pattern="test_neural*.py"
    )
    expected = suite.countTestCases()
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    ready = expected >= 19 and result.testsRun == expected and result.wasSuccessful()
    ready = ready and not result.skipped and not result.expectedFailures
    receipt = {
        "schema": "trainlab.neural-local-acceptance.v1",
        "status": "LOCAL_CONTROLS_PASSED" if ready else "NOT_READY",
        "scientific_qualification": "NOT_QUALIFIED",
        "python": sys.version.split()[0],
        "torch": str(torch.__version__),
        "tests_discovered": expected,
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "expected_failures": len(result.expectedFailures),
        "source_sha256": source_hashes,
        "scope": "Constructed CPU controls only; no GPU or native checkpoint qualification.",
    }
    if args.json is not None:
        with args.json.open("x", encoding="utf-8") as out:
            json.dump(receipt, out, indent=2, allow_nan=False)
            out.write("\n")
    print(json.dumps(receipt, indent=2, allow_nan=False))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
