import importlib.util
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "acceptance_clock.py"
SPEC = importlib.util.spec_from_file_location("acceptance_clock", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)
REQUIRED_CHECKS = MODULE.REQUIRED_CHECKS
build_result = MODULE.build_result


class AcceptanceClockTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2027, 1, 2, 8, 0, tzinfo=timezone.utc)
        self.all_pass = {name: "PASS" for name in REQUIRED_CHECKS}

    def test_complete_run_under_ten_minutes_passes(self):
        result = build_result(self.start, self.start.replace(minute=9), self.all_pass)
        self.assertEqual(result["status"], "PASS — UNDER_600_SECONDS")
        self.assertEqual(result["elapsed_seconds"], 540)
        self.assertEqual(result["qualification"], "NOT_QUALIFIED")

    def test_complete_run_over_ten_minutes_is_not_a_failure(self):
        result = build_result(self.start, self.start.replace(minute=11), self.all_pass)
        self.assertEqual(result["status"], "PASS — OVER_600_SECONDS")

    def test_missing_check_is_incomplete(self):
        checks = dict(self.all_pass)
        checks.pop("dashboard")
        result = build_result(self.start, self.start, checks)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["checks"]["dashboard"], "NOT_RECORDED")

    def test_failed_check_fails(self):
        checks = dict(self.all_pass)
        checks["tests"] = "FAIL"
        result = build_result(self.start, self.start, checks)
        self.assertEqual(result["status"], "FAIL")

    def test_skipped_check_is_incomplete(self):
        checks = dict(self.all_pass)
        checks["receipts"] = "SKIPPED"
        result = build_result(self.start, self.start, checks)
        self.assertEqual(result["status"], "INCOMPLETE")

    def test_unknown_check_is_incomplete(self):
        checks = dict(self.all_pass, phone_benchmark="PASS")
        result = build_result(self.start, self.start, checks)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["unknown_checks"], ["phone_benchmark"])

    def test_reversed_times_are_rejected(self):
        with self.assertRaises(ValueError):
            build_result(self.start, self.start.replace(hour=7), self.all_pass)


if __name__ == "__main__":
    unittest.main()
