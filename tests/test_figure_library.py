"""Offline scope, integrity and lookup checks. No user library or API required."""
import json
import sqlite3
from contextlib import closing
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
        shared = dict(self.sample, domain=[], general=True, family=["quantitative"])
        related = dict(self.sample, domain=["ai"], topic=["llm", "evaluation"])
        items = [shared, related]
        self.assertEqual(lib.lookup(items, domain="other"), [])
        self.assertEqual(lib.lookup(items, domain="ai"), [related])
        self.assertEqual(lib.lookup(items, topic="evaluation"), [related])
        self.assertEqual(lib.lookup(items, topic="llm", family="quantitative"), [])
        self.assertEqual(lib.lookup(items, general=True), [shared])
        self.assertEqual(lib.lookup(items, general=True, family="method"), [])

    def test_paper_id_does_not_match_other_papers_page_numbers(self):
        other = dict(self.sample, paper=["FIG06"], origins=[dict(member="FIG06_p015_img01.png")])
        self.assertEqual(lib.lookup([self.sample, other], "p01"), [self.sample])
        self.assertEqual(lib.lookup([self.sample, other], "p015"), [other])

    def test_reference_and_asset_libraries(self):
        icon = dict(self.sample, kind="asset", id="a-1", collection="icons")
        paper = dict(self.sample, kind="paper", id="p-1")
        rows = [icon, paper, self.sample]
        self.assertEqual(lib.lookup(rows), [paper, self.sample])
        self.assertEqual(lib.lookup(rows, kind="asset"), [icon])
        self.assertEqual(lib.lookup(rows, collection="icons"), [])
        self.assertEqual(lib.lookup(rows, kind="asset", collection="icons"), [icon])

    def test_flat_source_collections(self):
        for value in (None, "", ["A", "B"], "A/B", "A > B", "A、B", " A"):
            with self.assertRaises(ValueError):
                lib.validate_collection(value)
        lib.validate_classification(dict(collection="Corpus A", family="method"))
        a = dict(self.sample, collection="Corpus A")
        b = dict(self.sample, id="f-02", collection="Corpus B")
        self.assertEqual(lib.collection_counts([a, b]), {"Corpus A": 1, "Corpus B": 1})
        self.assertEqual(lib.lookup([a, b], collection="Corpus A"), [a])
        self.assertEqual(lib.lookup([a, b], collection="Corpus B", family="method"), [b])
        self.assertEqual(lib.lookup([a, b], collection="Corpus"), [])
        lib.check_receipt(lib.receipt(dict(schema=lib.SCHEMA, scope="shared", collection="Corpus A", hits=[])))

    def test_same_hash_cannot_enter_two_collections(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE items(sha TEXT PRIMARY KEY)")
            db.execute("INSERT INTO items VALUES('one')")
            self.assertEqual(lib.collection_map(db), {})
            lib.create_collections(db)
            lib.assign_collection(db, "one", "A")
            lib.assign_collection(db, "one", "A")
            with self.assertRaises(ValueError):
                lib.assign_collection(db, "one", "B")
            self.assertEqual(lib.collection_map(db), {"one": "A"})

    def test_distinct_research_and_figure_dimensions(self):
        lib.validate_classification(dict(domain="urban-resilience", family="mixed"))
        lib.validate_classification(dict(reuse="general", kind="figure", family="quantitative"))
        for domain in ["mixed", "stats", "统计图例", "universal"]:
            with self.assertRaises(ValueError):
                lib.validate_classification(dict(domain=domain))
        with self.assertRaises(ValueError):
            lib.validate_classification(dict(reuse="general", domain="ai"))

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
