"""Offline regression checks for content selection and transfer."""
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_content import inspect
from scripts.prepare_figure import content_review


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.source = b"Use equation\r\nx_i^2 <= y\r\n"
        self.item = dict(id="eq", level="exact", status="verified", reason="Bound", value="x_i^2 <= y",
                         evidence=[dict(source="S", line=2, quote="x_i^2 <= y")],
                         instruction="Display x_i^2 <= y below the node.")
        self.ledger = dict(family="model", question="What is constrained?", items=[self.item],
                           sources=dict(S=dict(path="task.txt", sha256=hashlib.sha256(self.source).hexdigest())))
        self.prompt = "Title\r\n" + self.item["instruction"]

    def check(self, *, review=False):
        files = {"task.txt": self.source, "ledger.json": json.dumps(self.ledger).encode()}
        with patch.object(Path, "is_file", return_value=True), \
                patch.object(Path, "read_bytes", lambda p: files[p.name]):
            if review:
                plan = dict(task_sha256=[self.ledger["sources"]["S"]["sha256"]])
                return content_review(Path("."), dict(content_ledger="ledger.json"),
                                      self.prompt, plan, "benchmark", {})
            return inspect(Path("ledger.json"), self.prompt)[1]

    def test_trace_lines(self):
        report = self.check()
        self.assertTrue(report["ok"])
        self.assertEqual(report["items"][0]["prompt_line"], 2)
        self.assertEqual(report["items"][0]["evidence_lines"], [dict(source="S", line=2)])
        self.assertNotIn("x_i", json.dumps(report))

    def test_shared_span_preserves_independent_checks(self):
        span = "Use x_i^2 <= y below."
        self.item.update(prompt_span=span, readback="受约束变量的下标、指数和不等号分别是什么？")
        self.ledger["items"].extend([
            dict(self.item, id="role", level="meaning", instruction="Show the equation as a constraint.",
                 readback="哪个变量受约束？"),
            dict(id="extra", level="optional", status="missing", instruction="Omit proof.", reason="No proof"),
            dict(id="color", level="design", status="choice", instruction="Use blue.", reason="Contrast"),
        ])
        self.prompt = "Re" + span + "\r\n" + span
        report = self.check()
        self.assertTrue(report["ok"], report["issues"])
        self.assertEqual((report["covered"], report["total"]), (2, 2))
        self.assertEqual([r["prompt_line"] for r in report["items"]], [2, 2, None, None])
        self.assertNotIn(span, json.dumps(report))
        preview, proof = self.check(review=True)
        review = "\n".join(preview)
        for detail in (span, self.item["instruction"], self.item["readback"], "哪个变量受约束？",
                       "逐字保留　x_i^2 <= y", "提示词第 2 行", "出图后再独立核验成图"):
            self.assertIn(detail, review)
        self.assertNotIn(span, json.dumps(proof))

    def test_compact_fields_must_be_nonempty_text(self):
        for field in ("prompt_span", "readback"):
            for invalid in (None, False, ["text"], "", "  \n"):
                self.item.update(prompt_span=self.item["value"], readback="Which variable is bounded?")
                self.item[field] = invalid
                with self.subTest(field=field, invalid=invalid), self.assertRaisesRegex(ValueError, field):
                    self.check()
        self.item.pop("readback")
        with self.assertRaisesRegex(ValueError, "readback"):
            self.check()

    def test_compact_fields_are_for_required_items(self):
        for level, status in (("optional", "missing"), ("design", "choice")):
            self.item.update(level=level, status=status, prompt_span=self.item["value"],
                             readback="Which exponent is visible?")
            with self.subTest(level=level), self.assertRaisesRegex(ValueError, "prompt_span"):
                self.check()

    def test_derived_span_keeps_the_calculation_local(self):
        self.source = b"35 of 100 passed."
        self.ledger["sources"]["S"]["sha256"] = hashlib.sha256(self.source).hexdigest()
        self.item.update(status="derived", value="35%", derivation="35 / 100 = 35%",
                         evidence=[dict(source="S", quote="35 of 100 passed.")],
                         instruction="Label the passing fraction 35%.", prompt_span="Pass 35%",
                         readback="What proportion passed?")
        self.prompt = "Pass 35%"
        self.assertTrue(self.check()["ok"])
        self.item.pop("derivation")
        self.assertIn("eq: missing derivation", self.check()["issues"])

    def test_declared_span_has_no_fallback_to_full_instruction(self):
        self.item.update(prompt_span="Bound x_i^2 <= y.", readback="Check the bound.")
        report = self.check()
        self.assertFalse(report["ok"])
        self.assertEqual(report["covered"], 0)
        self.assertIn("prompt_span", report["issues"][0])
        self.item.pop("prompt_span")
        self.assertTrue(self.check()["ok"])
        self.prompt = self.item["value"]
        self.assertFalse(self.check()["ok"])

    def test_exact_value_cannot_be_moved_out_of_its_span(self):
        self.item["readback"] = "Check every symbol."
        for altered in ("x_i^2 < y", "xi^2 <= y", "x_i2 <= y", "x_i^2 <= y2"):
            self.item["prompt_span"] = altered
            self.prompt = altered + "\n" + self.item["instruction"]
            with self.subTest(altered=altered):
                report = self.check()
                self.assertIn("eq: exact value missing from prompt_span", report["issues"])
                self.assertEqual(report["covered"], 0)

    def test_compact_exact_still_checks_instruction_and_evidence(self):
        self.prompt = self.item["value"]
        self.item.update(prompt_span=self.prompt, readback="Check the exponent.", instruction="Show the bound.")
        self.item["evidence"][0].update(quote="Use equation", line=1)
        issues = self.check()["issues"]
        self.assertIn("eq: exact value missing from instruction", issues)
        self.assertIn("eq: exact value missing from quoted evidence", issues)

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
