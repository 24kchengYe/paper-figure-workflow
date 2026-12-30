"""Offline regression suite. Each invocation keeps a fresh on-disk fixture and all CLI records."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

sys.dont_write_bytecode = True
import fitz

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME / "scripts"))
import figure_library as lib
import domain_catalog as dc
import domain_update as du

OUT = Path(os.environ.get("FIGURE_TEST_OUTPUT", "figure-test-runs")).resolve() / uuid4().hex[:12]
OUT.mkdir(parents=True, exist_ok=False)
FIELD = "城市韧性"
CODE = "SYN101"


def save(path, value):
    assert path.resolve().is_relative_to(OUT)
    path.parent.mkdir(exist_ok=True, parents=True)
    raw = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False, indent=2).encode()
    with path.open("xb") as f:
        f.write(raw)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_manifest(root):
    source = root / "inputs"
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((45, 85), "Synthetic urban study")
        page.insert_text((45, 130), "Fig. 1. Water depth after the storm.")
        save(source / "paper.pdf", pdf.tobytes(no_new_id=True))
    for name, fill in (("asset", "#296279"), ("figure", "#295267")):
        save(source / (name + ".svg"),
             f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><circle cx="32" cy="32" r="15" fill="{fill}"/></svg>'.encode())
    entries = [
        dict(kind="paper", title="Synthetic urban study", level="pdf", paper=CODE),
        dict(kind="figure", title="Water depth after the storm", level="original_source", paper=CODE, category="空间分布图",
             family="spatial", page=1, figure="Fig. 1", reviewed=True, caption="Water depth after the storm."),
        dict(kind="asset", level="component", title="水深标尺", family="空间分布图", role="表示淹没深度",
             group="外部素材", label="水深符号")]
    for item in entries:
        k = item["kind"]
        name = "inputs/" + k + (".pdf" if k == "paper" else ".svg")
        item.update(path=name, sha256=lib.digest((root / name).read_bytes()), source="Synthetic test fixture",
                    scope="shared", field=FIELD, collection=FIELD, tags=["auditToken"],
                    field_group="城市", field_description="城市面临冲击时的恢复能力")
    save(root / "manifest.json", entries)
    return entries


class TestPublication(unittest.TestCase):
    def setUp(self):
        self.r = OUT / self._testMethodName
        self.r.mkdir()
        self.entries = make_manifest(self.r)
        self.m = self.r / "manifest.json"
        self.count = 0
        self.env = dict(os.environ, PAPER_FIGURE_LIBRARY=str(self.r))
        self.env_patch = patch.dict(os.environ, self.env)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.cli("init")

    def version(self, name="domain_v5", isolated=False, seed_public=False, empty=False):
        v = self.r / "runs" / name
        self.v = v
        with closing(lib.connect(self.r)) as db:
            policy = lib.stamp(lib.policy(self.r, db))
            catalog = lib.stamp(lib.catalog(self.r, db))
        s = dict(snapshot="", policy=policy, fields=[], release=name)
        data = dict(summary=s, groups={}, defs={}, docs=[], pics=[], objects=[])
        if not empty:
            s["fields"] = [dict(field=FIELD)]
            data["groups"] = {"城市": [FIELD]}
            data["defs"] = {FIELD: self.entries[0]["field_description"]}
        if seed_public:
            data["docs"] = [dict(id=CODE, title="Synthetic urban study", field=FIELD, origin="共享库",
                                 pdfs=[], tags=[], n=0)]
        display = du.encode(data)
        if isolated:
            data["objects"].append(dict(id="a-private", name="test", field=FIELD, path="private.svg",
                                        localOnly=True, hash=self.entries[2]["sha256"]))
        save(v / "library.json", data)
        if isolated:
            display = du.encode(data)
        save(v / "catalog.js", b"window.LIB=" + display + b";\n")
        save(v / "search/binding.json", dict(source=f"runs/{name}/library.json", policy=policy, catalog=catalog,
                                            index_sha256=du.stamp((v / "library.json").read_bytes()),
                                            browser_sha256=du.stamp((v / "catalog.js").read_bytes())))

    def cli(self, *args, error=False):
        self.assertTrue(self.r.resolve().is_relative_to(OUT))
        cmd = [sys.executable, "-B", "-X", "utf8", str(HOME / "scripts/figure_library.py"), "--root", str(self.r), *map(str, args)]
        p = subprocess.run(cmd, env=self.env, capture_output=True, cwd=self.r, encoding="utf-8")
        self.count += 1
        save(self.r / f"calls/{self.count:02d}.json", dict(argv=cmd, result=p.returncode, stdout=p.stdout, stderr=p.stderr))
        if error:
            self.assertEqual(p.returncode, 2, p.stdout)
            return p.stderr
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_fresh_legacy(self):
        added = self.cli("add", "--manifest", self.m)
        self.assertNotIn("local", added)
        self.assertEqual(self.cli("search", "--kind", "asset")["scope"], "shared")
        self.assertEqual(self.cli("search", "--kind", "figure")["matched"], 1)
        self.assertTrue((self.r / "index.html").is_file())

    def proposed(self, action="new_group", group="城市", field=FIELD, searched=None):
        return {"scope": "shared", "field_plan": dict(action=action, field_group=group, field=field,
                field_description=self.entries[0]["field_description"], reason="Test subject has its own outcomes",
                searched_fields=searched or [], tags=["洪水"], borrow_fields=[])}

    def approve(self, root, value, filename="review"):
        plan = self.r / (filename + ".json")
        save(plan, value)
        view = self.cli("--root", root, "review-field", "--plan", plan)
        record = self.r / (filename + "-approval.json")
        save(record, dict(plan=plan.name, field_plan_id=view["field_plan_id"], decision="approved",
                          confirmation="Test fixture only"))
        return record

    def test_fresh_domains(self):
        self.version(empty=True)
        approval = self.approve(self.r, self.proposed())
        added = self.cli("add", "--manifest", self.m, "--field-approval", approval)
        self.assertEqual(added["local"]["figures"], 1)
        self.assertFalse(added["local"]["snapshot_stale"])
        self.assertEqual(added["approved"], dict(paper=1, figure=1, asset=1))
        browser = du.browser_data(lib, self.v / "catalog.js")
        self.assertEqual([len(browser[k]) for k in ("objects", "pics", "docs")], [1, 1, 1])
        self.assertEqual(browser["summary"]["fields"][0]["checked"], 1)
        self.assertEqual(browser["summary"]["fields"][0]["assets"], 1)
        for kind in ("figure", "paper", "asset"):
            self.assertEqual(self.cli("search", "--query", FIELD, "--kind", kind)["matched"], 1)
            self.assertEqual(self.cli("search", "--field", FIELD, "--kind", kind)["matched"], 1)
            receipt = self.r / f"{kind}.json"
            hit = self.cli("search", "--approved-only", "--field", FIELD, "--kind", kind, "--save", receipt)
            self.assertEqual(hit["matched"], 1)
            self.assertEqual(hit["hits"][0]["sha256"], next(e["sha256"] for e in self.entries if e["kind"] == kind))
            self.assertEqual(lib.enforce(dict(scope="shared", library_search=receipt.name,
                                              search_checksum=hit["checksum"], library_gaps="test"), self.r)[0], "shared")
        self.assertEqual(self.cli("search", "--kind", "asset", "--query", "表示淹没深度 水深符号",
                                  "--family", "空间分布图")["matched"], 1)
        self.assertEqual(self.cli("search", "--state", "offline")["matched"], 0)
        self.assertEqual(self.cli("search", "--state", "candidate")["matched"], 0)
        repeated = self.cli("add", "--manifest", self.m)
        self.assertTrue(repeated["publication"]["unchanged"])
        self.assertEqual(repeated["counts"], added["counts"])
        self.assertEqual(self.cli("audit")["approved"], added["approved"])
        self.assertTrue(any((self.v / "search/updates").glob("*/*.before.gz")))

    def test_directory_and_existing(self):
        self.version()
        field = self.cli("search", "--kind", "field", "--query", "面临冲击")["hits"][0]
        self.assertEqual(field["field_group"], "城市")
        self.assertEqual(field["field_description"], self.entries[0]["field_description"])
        save(self.r / "reuse.json", self.proposed("existing", searched=[FIELD]))
        review = self.cli("review-field", "--plan", self.r / "reuse.json")
        self.assertFalse(review["requires_field_approval"])
        self.cli("add", "--manifest", self.m)
        self.assertEqual(len(self.cli("status")["local"]["fields"]), 1)
        for key in ["field_group", "field_description"]:
            f = self.r / (key + ".json")
            save(f, [dict(self.entries[2], **{key: "changed"})])
            self.assertIn("conflicts", self.cli("add", "--manifest", f, error=True))

    def test_metadata_only(self):
        self.version()
        self.cli("add", "--manifest", self.m)
        cat = dc.load(self.r, lib)
        with patch.object(dc, "path_in", side_effect=AssertionError("opened an attachment")):
            for kind in ("figure", "paper", "asset"):
                args = SimpleNamespace(kind=kind, query="", field=FIELD, limit=5,
                                       family=None, series=None, state=None, pdf=False,
                                       metadata_only=True)
                result = cat.search(args)
                self.assertEqual(result["matched"], 1)
                self.assertTrue(result["metadata_only"])
                self.assertFalse(result["upload_allowed"])
                hit = result["hits"][0]
                self.assertEqual(hit["field"], FIELD)
                self.assertFalse(set(hit) & {"local_paths", "files", "path", "local_pdf", "pdfs", "preview"})
        preview = self.cli("search", "--metadata-only", "--kind", "figure")
        self.assertEqual(preview["hits"][0]["id"], self.cli("search")["hits"][0]["id"])
        self.assertIn("receipt", self.cli("search", "--metadata-only", "--approved-only", error=True))

    def test_unapproved_new_parent(self):
        self.version(empty=True)
        before = self.cli("status")
        self.assertIn("--field-approval", self.cli("add", "--manifest", self.m, error=True))
        self.assertEqual(before, self.cli("status"))
        self.assertFalse((self.r / "papers").exists())
        view = self.approve(self.r, self.proposed())
        save(self.r / "denied.json", dict(load(view), decision="declined"))
        for reason, rec in [("explicit", "denied.json"), ("does not match", "cross.json")]:
            if rec == "cross.json":
                save(self.r / rec, dict(load(view), field_plan_id="0"*64))
            self.assertIn(reason, self.cli("add", "--manifest", self.m, "--field-approval", self.r / rec,
                                          error=True))
        self.assertEqual(before, self.cli("status"))

    def test_add_to_known_parent(self):
        self.version()
        name = "设施布局"
        value = self.proposed("new_field", "城市", name, [FIELD])
        value["field_plan"].update(field_description="设施的空间布置", borrow_fields=[FIELD])
        record = self.approve(self.r, value)
        add = self.r / "extend.json"
        new = dict(self.entries[2], field=name, field_description="设施的空间布置")
        save(add, [new])
        before = self.cli("status")
        self.assertIn("--field-approval", self.cli("add", "--manifest", add, error=True))
        save(self.r / "changed.json", [dict(new, field_group="建筑")])
        self.assertIn("conflicts", self.cli("add", "--manifest", self.r / "changed.json",
                                            "--field-approval", record, error=True))
        self.assertEqual(before, self.cli("status"))
        res = self.cli("add", "--manifest", add, "--field-approval", record)
        self.assertEqual(res["local"]["assets"], 1)
        self.assertEqual(self.cli("search", "--kind", "asset", "--field", name)["matched"], 1)
        self.assertEqual(self.cli("search", "--kind", "asset", "--field", FIELD)["matched"], 0)
        self.assertTrue(self.cli("add", "--manifest", add, "--field-approval", record)["publication"]["unchanged"])
        self.assertEqual(du.browser_data(lib, self.v / "catalog.js")["groups"], {"城市": [FIELD, name]})
        self.assertEqual(dc.review_field(dc.load(self.r, lib), value, allow_registered=True)["field_plan_id"],
                         load(record)["field_plan_id"])

    def test_invalid_placements(self):
        self.version()
        cat = dc.load(self.r, lib)
        for action, parent, topic in [
                ("new_field", "城市", "城市 韧性"), ("new_field", "城市", "统计图"),
                ("new_group", "城市", "设施布局"), ("new_field", "建筑", "保护"),
                ("existing", "建筑", FIELD), ("merge", "城市", FIELD)]:
            with self.assertRaises(ValueError):
                dc.review_field(cat, self.proposed(action, parent, topic, [FIELD]))
        with self.assertRaises(ValueError):
            dc.review_field(cat, self.proposed("new_field", "城市", "设施布局"))
        with self.assertRaises(ValueError):
            dc.review_field(cat, dict(self.proposed(), scope="benchmark"))

    def test_unreviewed(self):
        self.version()
        self.entries[1]["reviewed"] = False
        save(self.r / "reject.json", self.entries)
        self.assertIn("reviewed", self.cli("add", "--manifest", self.r / "reject.json", error=True))
        self.assertEqual(self.cli("status")["counts"]["paper"], 0)
        self.assertFalse((self.r / "papers").exists())

    def test_private_hash(self):
        self.version(isolated=True)
        self.assertIn("Private", self.cli("add", "--manifest", self.m, error=True))
        self.assertEqual(self.cli("status")["counts"]["asset"], 0)

    def test_isolation(self):
        self.version()
        for k in ("localOnly", "isolated", "benchmark"):
            name = self.r / (k + ".json")
            save(name, [dict(self.entries[2], **{k: True})])
            self.assertIn("shareable", self.cli("add", "--manifest", name, error=True))
        self.assertEqual(self.cli("status")["counts"]["asset"], 0)

    def test_corrupt_before_write(self):
        self.version()
        with (self.v / "library.json").open("ab") as stream:
            stream.write(b" ")
        self.assertIn("index changed", self.cli("add", "--manifest", self.m, error=True))
        with closing(lib.connect(self.r)) as db:
            self.assertEqual(lib.catalog(self.r, db), [])

    def test_resume(self):
        self.version()
        real = du.replace
        counter = []
        def interrupt(*args):
            counter.append(1)
            if len(counter) == 4:
                raise OSError("interrupted test")
            real(*args)
        with patch.object(du, "replace", interrupt):
            with self.assertRaisesRegex(ValueError, "committed"):
                du.apply(self.r, lib, self.m)
        self.assertIn("pending", self.cli("search", "--kind", "figure", error=True))
        self.assertIsNotNone(self.cli("resume")["publication"]["resumed"])
        self.assertEqual(self.cli("search", "--kind", "figure")["matched"], 1)
        self.assertTrue(self.cli("add", "--manifest", self.m)["publication"]["unchanged"])

    def test_same_hash_and_alternate_version(self):
        self.version()
        self.cli("add", "--manifest", self.m)
        extra = self.r / "inputs/alternate.svg"
        save(extra, (self.r / self.entries[1]["path"]).read_bytes() + b"\n")
        save(self.r / "alternate.json", [dict(self.entries[1], path="inputs/alternate.svg",
                                             sha256=du.stamp(extra.read_bytes()), figure="Figure 1")])
        self.assertIn("primary version", self.cli("add", "--manifest", self.r / "alternate.json", error=True))
        self.assertEqual(self.cli("search", "--field", FIELD)["matched"], 1)

    def test_public_missing_pdf(self):
        self.version(seed_public=True)
        resp = self.cli("add", "--manifest", self.m)
        self.assertEqual(resp["local"]["papers"], 1)
        self.assertEqual(resp["local"]["fields"][0]["pdf"], 1)
        self.assertEqual(self.cli("search", "--kind", "paper", "--pdf")["matched"], 1)

    def test_stale(self):
        self.version()
        with closing(lib.connect(self.r, True)) as db, db:
            lib.register(self.r, db, lib.policy(self.r, db), self.entries[2], self.r)
        self.assertTrue(self.cli("status")["local"]["snapshot_stale"])
        self.assertIn("changed", self.cli("add", "--manifest", self.m, error=True))
        self.assertIn("differ", self.cli("search", "--approved-only", "--kind", "paper", error=True))
        with closing(lib.connect(self.r)) as db:
            self.assertEqual(len(lib.catalog(self.r, db)), 1)

    def test_parallel_writers(self):
        self.version()
        # Two independent sessions register the same batch. A busy writer may request a retry.
        cmd = [sys.executable, "-B", "-X", "utf8", str(HOME / "scripts/figure_library.py"), "add", "--manifest", str(self.m)]
        procs = [subprocess.Popen(cmd, env=self.env, cwd=self.r, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8") for _ in range(2)]
        logs = []
        for p in procs:
            stdout, stderr = p.communicate(timeout=150)
            logs.append(dict(result=p.returncode, stdout=stdout, stderr=stderr))
        save(self.r / "parallel.json", logs)
        self.assertIn(0, [result["result"] for result in logs], logs)
        self.assertTrue(self.cli("add", "--manifest", self.m)["publication"]["unchanged"])
        self.assertEqual(self.cli("status")["counts"], dict(figure=1, paper=1, asset=1))

    def test_starter(self):
        # Copy the two real templates when available. A test-only shell can stand in for the UI.
        copy = self.r / "isolated-skill"
        for name in ("scripts/start_field_library.py", "scripts/domain_catalog.py", "scripts/domain_update.py",
                     "scripts/figure_library.py", "references/library.html", "references/field-library.html"):
            p = HOME / name
            shell = b'<script src="runs/domain_v5/catalog.js"></script>'
            save(copy / name, shell if name == "references/field-library.html" and not p.exists() else p.read_bytes())
        target = self.r / "new-library"
        policy = dict(excluded_roots=[], blocked_sha256=["f"*64], blocked_titles=[], blocked_sources=[])
        save(target / "policy.json", policy)
        command = [sys.executable, "-B", "-X", "utf8", str(copy / "scripts/start_field_library.py"), "--root"]
        def init(path, expected):
            p = subprocess.run([*command, str(path)], env=self.env, cwd=self.r, capture_output=True, encoding="utf8")
            self.assertEqual(p.returncode, expected, p.stderr)
            return p.stdout
        init(self.r, 2)
        init(target, 0)
        before = {x: du.stamp(x.read_bytes()) for x in target.rglob("*") if x.is_file()}
        init(target, 2)
        self.assertEqual(before, {x: du.stamp(x.read_bytes()) for x in target.rglob("*") if x.is_file()})
        self.assertEqual(load(target / "policy.json"), policy)
        self.assertFalse(dc.load(target, lib).stale)
        self.assertTrue((target / "assets.html").exists() and (target / "index.html").exists())
        approval = self.approve(target, self.proposed())
        du.apply(target, lib, self.m, approval)
        self.assertEqual(len(dc.load(target, lib).whole), 1)
        second = self.r / "no-policy"
        init(second, 0)
        self.assertFalse(dc.load(second, lib).stale)
        third = self.r / "wrong-policy"
        save(third / "policy.json", {"blocked_sha256": ["broken"]})
        init(third, 2)
        self.assertFalse((third / "catalog.sqlite").exists())

    def test_preview_and_excluded_hashes(self):
        self.version()
        source = load(self.v / "library.json")
        source["excludedHashes"] = [self.entries[0]["sha256"]]
        source["objects"] = [dict(id="local", field=FIELD, hash="f"*64, previewHash=self.entries[2]["sha256"],
                                  localOnly=True)]
        with closing(lib.connect(self.r)) as db:
            cat = dc.Catalogue(self.r, lib, source, lib.policy(self.r, db), False, "fixture")
        for e in (self.entries[0], self.entries[2]):
            with self.assertRaisesRegex(ValueError, "Private"):
                du.validate(cat, [], [e], self.r)

    def test_approved_intake(self):
        self.version()
        asset = self.entries[2]
        for folder in ("runs", "previews", "intake"):
            source = self.r / folder / "synthetic.svg"
            save(source, (self.r / asset["path"]).read_bytes())
            manifest = self.r / folder / "verified.json"
            save(manifest, [dict(asset, path=source.name)])
            if folder == "intake":
                self.assertEqual(self.cli("add", "--manifest", manifest)["approved"]["asset"], 1)
            else:
                self.assertIn("scope", self.cli("add", "--manifest", manifest, error=True))

    def test_v4_fallback(self):
        self.version("domain_v4")
        self.assertEqual(self.cli("add", "--manifest", self.m)["local"]["index"], "domain_v4")
        self.assertEqual(self.cli("search", "--field", FIELD)["matched"], 1)


if __name__ == "__main__":
    print("Retained test evidence", OUT, flush=True)
    unittest.main(verbosity=2)
