"""Offline regression checks for content selection and transfer."""
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_content import inspect


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.source = b"Use equation\r\nx_i^2 <= y\r\n"
        self.item = dict(id="eq", level="exact", status="verified", reason="Bound", value="x_i^2 <= y",
                         evidence=[dict(source="S", line=2, quote="x_i^2 <= y")],
                         instruction="Display x_i^2 <= y below the node.")
        self.ledger = dict(family="model", question="What is constrained?", items=[self.item],
                           sources=dict(S=dict(path="task.txt", sha256=hashlib.sha256(self.source).hexdigest())))
        self.prompt = "Title\r\n" + self.item["instruction"]

    def check(self):
        files = {"task.txt": self.source, "ledger.json": json.dumps(self.ledger).encode()}
        with patch.object(Path, "is_file", return_value=True), \
                patch.object(Path, "read_bytes", lambda p: files[p.name]):
            return inspect(Path("ledger.json"), self.prompt)[1]

    def test_trace_lines(self):
        report = self.check()
        self.assertTrue(report["ok"])
        self.assertEqual(report["items"][0]["prompt_line"], 2)
        self.assertEqual(report["items"][0]["evidence_lines"], [dict(source="S", line=2)])
        self.assertNotIn("x_i", json.dumps(report))

    def test_inequality_and_superscript_must_survive(self):
        for symbol in ("<", "^", "_"):
            self.prompt = self.item["instruction"].replace(symbol, "")
            self.assertFalse(self.check()["ok"])
            self.assertEqual(self.check()["covered"], 0)

    def test_quote_must_match_at_declared_line(self):
        self.item["evidence"][0]["line"] = 1
        self.assertFalse(self.check()["ok"])

    def test_verified_value_must_match_quote(self):
        self.item["value"] = "x_i"
        self.item["evidence"][0].update(quote="Use equation", line=1)
        self.assertFalse(self.check()["ok"])

    def test_derived_number_not_a_substring(self):
        self.item.update(status="derived", value="35%", derivation="35 / 100")
        self.prompt = self.item["instruction"] = "Display 135%."
        self.assertFalse(self.check()["ok"])
        self.prompt = self.item["instruction"] = "Display 35%."
        self.assertTrue(self.check()["ok"])
        self.item.pop("derivation")
        self.assertFalse(self.check()["ok"])

    def test_missing_optional_and_required(self):
        other = dict(id="loss", level="optional", status="missing",
                     reason="Formula unavailable", instruction="Omit the formula.")
        self.ledger["items"].append(other)
        self.assertTrue(self.check()["ok"])
        self.assertEqual(self.check()["total"], 1)
        other.update(level="meaning", status="needs_review")
        self.prompt += " Omit the formula."
        self.assertFalse(self.check()["ok"])

    def test_no_mandatory_claims(self):
        self.item.update(level="design", status="choice")
        self.assertFalse(self.check()["ok"])

    def test_no_partial_token(self):
        self.item.update(level="meaning", instruction="Use shared axes")
        self.prompt = "ReUse shared axes"
        self.assertFalse(self.check()["ok"])

    def test_duplicate_id(self):
        self.ledger["items"].append(self.item.copy())
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.check()

    def test_prompt_not_its_own_source(self):
        self.prompt = self.source.decode()
        with self.assertRaisesRegex(ValueError, "independent"):
            self.check()


if __name__ == "__main__":
    unittest.main()
