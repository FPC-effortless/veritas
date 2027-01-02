#!/usr/bin/env python3
"""Compute a conservative TrainLab acceptance result from observed checks.

This tool records operator-supplied evidence only. It does not execute recipes,
verify run receipts, authenticate a device, or independently qualify software.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_CHECKS = (
    "checkout",
    "install",
    "linear",
    "mean",
    "dashboard",
    "receipts",
    "tests",
)


def parse_time(value: str) -> datetime:
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("timestamps must include a UTC offset")
    return parsed.astimezone(timezone.utc)


def build_result(started_at: datetime, finished_at: datetime, checks: dict[str, str]) -> dict:
    if finished_at < started_at:
        raise ValueError("finished_at must not precede started_at")
    unknown = sorted(set(checks) - set(REQUIRED_CHECKS))
    missing = [name for name in REQUIRED_CHECKS if name not in checks]
    invalid = {name: value for name, value in checks.items() if value not in {"PASS", "FAIL", "SKIPPED"}}
    elapsed = (finished_at - started_at).total_seconds()

    if unknown or invalid or missing or any(v == "SKIPPED" for v in checks.values()):
        status = "INCOMPLETE"
    elif any(v == "FAIL" for v in checks.values()):
        status = "FAIL"
    elif elapsed <= 600:
        status = "PASS — UNDER_600_SECONDS"
    else:
        status = "PASS — OVER_600_SECONDS"

    return {
        "schema": "trainlab.acceptance-clock.v1",
        "started_at": started_at.isoformat().replace("+00:00", "Z"),
        "finished_at": finished_at.isoformat().replace("+00:00", "Z"),
        "elapsed_seconds": round(elapsed, 3),
        "target_seconds": 600,
        "status": status,
        "checks": {name: checks.get(name, "NOT_RECORDED") for name in REQUIRED_CHECKS},
        "unknown_checks": unknown,
        "invalid_check_values": invalid,
        "qualification": "NOT_QUALIFIED",
        "evidence_boundary": "Operator-supplied check labels and timestamps; not independent verification.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--started-at", required=True, type=parse_time, help="ISO-8601 timestamp with UTC offset")
    parser.add_argument("--finished-at", type=parse_time, default=datetime.now(timezone.utc))
    parser.add_argument("--check", action="append", default=[], metavar="NAME=STATUS",
                        help="Repeat for checkout, install, linear, mean, dashboard, receipts, tests; STATUS is PASS, FAIL, or SKIPPED")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    args = parser.parse_args()

    checks: dict[str, str] = {}
    for item in args.check:
        if "=" not in item:
            parser.error(f"invalid --check {item!r}; expected NAME=STATUS")
        name, status = item.split("=", 1)
        if name in checks:
            parser.error(f"duplicate check: {name}")
        checks[name] = status.upper()

    try:
        result = build_result(args.started_at, args.finished_at, checks)
    except ValueError as exc:
        parser.error(str(exc))
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 1 if result["status"] == "FAIL" else 2 if result["status"] == "INCOMPLETE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
