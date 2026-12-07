import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from check import check, parse, snapshot_id

BASE = Path(__file__).resolve().parent


class CaptureCheck(unittest.TestCase):
    def setUp(self):
        self.data = parse((BASE / "demo.json").read_text(encoding="utf-8"))

    def test_default_distribution_and_claim_support(self):
        report = check(self.data)
        self.assertEqual(report["counts"], {"matched": 2, "stale": 1, "missing": 1, "mismatch": 1})
        self.assertFalse(report["claim_support_assessed"])
        self.assertEqual(report["packets"][-1]["status"], "matched")

    def test_digest_deterministic_across_section_order(self):
        self.assertEqual(snapshot_id({"a": "two", "b": "café"}), snapshot_id({"b": "café", "a": "two"}))
        self.assertNotEqual(snapshot_id({"b": "café"}), snapshot_id({"b": "café"}))

    def test_tamper_rejected(self):
        self.data["captures"]["museum-guide"]["sections"]["hours"] += " extra"
        with self.assertRaisesRegex(ValueError, "digest does not match"):
            check(self.data)

    def test_stale_even_when_quote_survives(self):
        self.data["packets"][1]["citation"]["quote"] = "Last entry is 16:30."
        self.assertEqual(check(self.data)["packets"][1]["status"], "stale")

    def test_absent_section_or_source(self):
        for key, value in [("section", "ghost-section"), ("source", "ghost-source")]:
            data = copy.deepcopy(self.data)
            data["packets"][0]["citation"][key] = value
            self.assertEqual(check(data)["packets"][0]["status"], "missing")

    def test_whitespace_and_case_not_normalized(self):
        for quote in ["the North Gallery", "The  North Gallery"]:
            self.data["packets"][0]["citation"]["quote"] = quote
            self.assertEqual(check(self.data)["packets"][0]["status"], "mismatch")

    def test_blank_quote_rejected(self):
        self.data["packets"][0]["citation"]["quote"] = "   "
        with self.assertRaisesRegex(ValueError, "nonblank"):
            check(self.data)

    def test_duplicate_packet_and_duplicate_keys(self):
        self.data["packets"].append(self.data["packets"][0])
        with self.assertRaisesRegex(ValueError, "duplicate packet"):
            check(self.data)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            parse('{"nested":{"id":1,"id":2}}')

    def test_clean_run(self):
        self.data["packets"] = self.data["packets"][:1]
        self.assertEqual(check(self.data)["decision"], "MATCHED")

    def test_demo_cli(self):
        result = subprocess.run([sys.executable, str(BASE / "check.py"), str(BASE / "demo.json")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), check(self.data))
        self.assertFalse(result.stderr)

    def test_missing_file_cli(self):
        result = subprocess.run([sys.executable, str(BASE / "check.py"), str(BASE / "no-file.json")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("input error", result.stderr)
        self.assertFalse(result.stdout)
