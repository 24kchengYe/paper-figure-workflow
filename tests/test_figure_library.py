"""Offline scope, integrity and lookup checks. No user library or API required."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import figure_library as lib


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.rules = dict(blocked_sha256=["a" * 64], blocked_titles=["blockedpaper"],
                          blocked_sources=["blocked-id"], excluded_roots=[])
        self.sample = dict(id="f-01", title="Layout", domain=["methods"], kind="figure",
                           paper=["P01"], family=["method"], tags=["图示"],
                           origins=[dict(paper_title="A new approach", caption="A flow chart")])

    def test_scope_before_search(self):
        for plan in [{}, {"scope": "benchmark"}, {"scope": "unknown"}]:
            with self.assertRaises(ValueError):
                lib.enforce(plan, Path("."))

    def test_hash_and_path_filters(self):
        lib.guard(self.rules, Path("normal"), "b" * 64)
        for values in [(Path("normal"), "a" * 64),
                       (Path("evaluation") / "image.png", "b" * 64),
                       (Path("normal"), "b" * 64, "Blocked Paper"),
                       (Path("normal"), "b" * 64, "", "source/blocked-id")]:
            with self.assertRaises(ValueError):
                lib.guard(self.rules, *values)

    def test_retrieval(self):
        rows = [self.sample]
        self.assertEqual(lib.lookup(rows, "new 图示", kind="figure"), rows)
        self.assertEqual(lib.lookup(rows, "FLOW", domain="methods"), rows)
        self.assertEqual(lib.lookup(rows, "flow", domain="other"), [])
        self.assertEqual(lib.lookup(rows, "missing"), [])
        self.assertEqual(lib.lookup(rows, family="quantitative"), [])
        self.assertEqual(lib.lookup([dict(self.sample, domain=["universal"])], domain="other")[0]["id"], "f-01")

    def test_empty_hits_are_valid_but_stale_receipts_are_not(self):
        receipt = lib.receipt(dict(scope="shared", schema=lib.SCHEMA, hits=[], query="missing"))
        self.assertEqual(lib.check_receipt(receipt)["hits"], [])
        receipt["query"] = "changed"
        with self.assertRaises(ValueError):
            lib.check_receipt(receipt)

    def test_no_shared_fallback_on_benchmark(self):
        with patch.object(lib, "home", side_effect=AssertionError("cross-scope lookup")), \
                patch.object(Path, "resolve", lambda p, **kw: p):
            for role in ["reference", "reserve", "test"]:
                data = json.dumps(dict(role=role, sha256="b" * 64)).encode()
                plan = dict(scope="benchmark", allowlist="frozen.jsonl", allowlist_sha256=lib.digest(data))
                with patch.object(Path, "read_bytes", return_value=data):
                    if role == "reference":
                        self.assertEqual(lib.enforce(plan, Path(".")), ("benchmark", {"b" * 64}))
                    else:
                        with self.assertRaises(ValueError):
                            lib.enforce(plan, Path("."))
                    with self.assertRaises(ValueError):
                        lib.enforce(dict(plan, allowlist_sha256="changed"), Path("."))


if __name__ == "__main__":
    unittest.main()
