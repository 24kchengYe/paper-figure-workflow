"""Offline field, document, figure and asset queries for the local browser."""
from __future__ import annotations

from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote, urlsplit

VERSION = "domain_v5"
INDEX = Path("runs") / VERSION / "library.json"
BINDING = INDEX.parent / "search" / "binding.json"
FAMILY = {"method": "方法图", "taxonomy": "分类图", "quantitative": "统计图",
          "spatial": "空间分布图", "mixed": "综合图"}
STATES = ("whole", "checked", "matched", "reviewed", "offline", "candidate", "example")
WHOLE = "核对整图"


def binding_path(root):
    for ver in (VERSION, "domain_v4"):
        folder = root / "runs" / ver
        proof = folder / "search" / "binding.json"
        if proof.is_file() or (folder / "library.json").is_file():
            return proof
    return root / BINDING


def available(root):
    path = binding_path(root)
    return path.is_file() or (path.parents[1] / "library.json").is_file()


def files(root, lib):
    proof_path = binding_path(root)
    proof = json.loads(lib.load(proof_path))
    folder = proof_path.parents[1]
    source = root / proof.get("source", str((folder / "library.json").relative_to(root))).replace(chr(92), "/")
    if source.resolve() != (folder / "library.json").resolve() or not source.resolve().is_relative_to(root):
        raise ValueError("Unexpected domain index location")
    return proof_path, source, source.with_name("catalog.js"), proof


def pending(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='domain_publications'").fetchone():
        return db.execute("SELECT revision, checksum FROM domain_publications WHERE completed=0").fetchone()
    return None


def load(root, lib, *, source=None, binding=None):
    with closing(lib.connect(root)) as db:
        if pending(db):
            raise ValueError("Committed catalogue update pending. Run figure_library.py resume")
    if source is None or binding is None:
        _, source, browser, binding = files(root, lib)
        if binding.get("browser_sha256") and lib.digest(browser.read_bytes()) != binding["browser_sha256"]:
            raise ValueError("Browser index changed. Validate the local catalogue first.")
    raw = source.read_bytes()
    proof = binding
    if lib.digest(raw) != proof["index_sha256"]:
        raise ValueError("Domain index changed since validation. Verify the release before searching.")
    data = json.loads(raw.decode("utf-8-sig"))
    summary = data["summary"]
    with closing(lib.connect(root)) as db:
        rules = lib.policy(root, db)
        if lib.stamp(rules) != summary["policy"] or proof["policy"] != summary["policy"]:
            raise ValueError("Isolation policy changed. Rebuild the domain index.")
        stale = lib.stamp(lib.catalog(root, db)) != proof["catalog"]
    snap = root / "zotero-index.json"
    if summary.get("snapshot"):
        stale |= not snap.is_file() or json.loads(lib.load(snap))["generated"] != summary["snapshot"]
    return Catalogue(root, lib, data, rules, stale, proof["index_sha256"])


def normalize(value):
    return unicodedata.normalize("NFKC", str(value)).casefold()


def path_in(root, name):
    if name.startswith("file:"):
        parsed = urlsplit(name)
        local = unquote(parsed.path)
        if parsed.netloc or local.startswith("//") or "\\" in local:
            raise ValueError("Only local file URLs are allowed")
        if re.match(r"^/[a-zA-Z]:/", local):
            local = local[1:]
        f = Path(local)
        if not f.is_absolute() or f.suffix.lower() != ".pdf":
            raise ValueError("Only local absolute PDF links are allowed")
        return f.resolve(strict=True)
    rel = Path(name)
    if rel.anchor or ".." in rel.parts:
        raise ValueError("Expected a relative file within the catalogue")
    f = (root / rel).resolve(strict=True)
    if not f.is_relative_to(root):
        raise ValueError("Outside the catalogue")
    return f


def matches_state(pic, state):
    if state == "candidate":
        return pic["state"] == "候选"
    if state == "example":
        return pic["state"] in ("本地示意", "来源示例")
    if pic["state"] != WHOLE:
        return False
    return state == "whole" or pic["bucket"] == {
        "checked": "逐张核对", "matched": "模型匹配", "reviewed": "原文核验", "offline": "本机核验"
    }[state]


def doc_text(d):
    return [d.get(k, "") for k in ("title", "authors", "doi", "id", "tags", "year",
                                    "sub", "field", "legacy", "keys", "folders")]



def _name_key(value):
    return re.sub(r"[\s_\-]+", "", normalize(value))


def _require_name(label, value):
    if (not isinstance(value, str) or not value.strip() or value != value.strip()
            or re.search(r"[/\\>›→|,，、;；\n\r\t]", value) or not _name_key(value)
            or value.casefold() in {"__proto__", "prototype", "constructor"}):
        raise ValueError(f"Use a single {label} name")


def review_field(cat, plan, *, allow_registered=False):
    """Check the agent's semantic choice against the current catalogue, without writing."""
    if cat.stale:
        raise ValueError("Reconcile the stale field catalogue before deciding")
    if not isinstance(plan, dict) or plan.get("scope") != "shared" or not isinstance(plan.get("field_plan"), dict):
        raise ValueError("Supply a shared direction with field_plan")
    fp = plan["field_plan"]
    action, field, group = (fp.get(k) for k in ("action", "field", "field_group"))
    if action not in ("existing", "new_field", "new_group"):
        raise ValueError("Use existing, new_field or new_group. Renames, moves and merges require separate review.")
    _require_name("field", field)
    _require_name("field_group", group)
    if not isinstance(fp.get("reason"), str) or not fp["reason"].strip():
        raise ValueError("Explain the research question and why a tag is or is not enough")
    for name in ("searched_fields", "tags", "borrow_fields"):
        values = fp.get(name)
        if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError(f"Supply {name} as a list of strings")
        if name != "tags" and not set(values).issubset(cat.fields):
            raise ValueError(f"Use catalogue field names in {name}")
    if field in fp["borrow_fields"]:
        raise ValueError("Only list other fields in borrow_fields")
    groups, defs = cat.data.get("groups", {}), cat.data.get("defs", {})
    row = cat.fields.get(field, {})
    current = row.get("field_group")
    description = fp.get("field_description", "")
    if not isinstance(description, str):
        raise ValueError("Use a text field_description")
    if action == "existing":
        if not current or current != group or field not in fp["searched_fields"]:
            raise ValueError("Check the existing parent and search the primary field before reusing it")
        if description and description != defs.get(field):
            raise ValueError("Existing field definition differs. Review changes separately.")
    else:
        if not description.strip() or description != description.strip():
            raise ValueError("Specify the new field_description and scope")
        if current:
            if not (allow_registered and current == group and defs.get(field) == description):
                raise ValueError("Field already exists. Reuse it without renaming or moving it.")
        else:
            if cat.fields and not fp["searched_fields"]:
                raise ValueError("Compare the closest existing fields before creating one")
            if (action == "new_group") == (group in groups):
                raise ValueError("Choose new_field under an existing parent, or new_group for a new parent")
            for candidate in ([field, group] if action == "new_group" else [field]):
                taken = set(groups) | set(cat.fields)
                if candidate == field and row.get("asset_only"):
                    taken.discard(field)
                if any(_name_key(k) == _name_key(candidate) for k in taken) or _name_key(group) == _name_key(field):
                    raise ValueError("The name duplicates a field or group. Reuse the existing name.")
                if candidate in set(FAMILY.values()) | {"示意图", "关系图", "实景图", "框架图", "混合图例", "统计图例"}:
                    raise ValueError("Use a research subject, not a figure type")
    # Bind the original plan to this catalogue, not to changing counts or the image model.
    fingerprint = cat.lib.stamp(dict(root=str(cat.root.resolve()), field_plan=fp))
    return dict(field_plan_id=fingerprint, action=action, field_group=group, field=field,
                field_description=description or defs.get(field, ""), reason=fp["reason"],
                requires_field_approval=action != "existing", tags=fp["tags"],
                borrow_fields=fp["borrow_fields"],
                compared=[cat.fields[f] for f in fp["searched_fields"]])


class Catalogue:
    def __init__(self, root, lib, data, rules, stale, digest):
        self.root, self.lib, self.data, self.rules = root, lib, data, rules
        self.stale, self.digest = stale, digest
        self.version = data["summary"].get("release") or binding_path(root).parents[1].name
        self.docs = {d["id"]: d for d in data["docs"]}
        self.pics = [p for p in data["pics"] if not p.get("isolated")
                     and not any(self.docs[d].get("isolated") for d in p["docs"])]
        self.whole = [p for p in self.pics if matches_state(p, "whole")]
        self.assets = [a for a in data["objects"] if not a.get("isolated")]
        self.fields = {x["field"]: dict(x) for x in data["summary"]["fields"]}
        parents = {}
        for parent, names in data.get("groups", {}).items():
            for name in names:
                if name in parents and parents[name] != parent:
                    raise ValueError("A field has more than one parent. Resolve the hierarchy first.")
                parents[name] = parent
        totals = Counter(p["field"] for p in self.whole)
        assets = Counter(a.get("field") for a in self.assets)
        for field in list(self.fields) + [k for k in assets if k and k not in self.fields]:
            record = self.fields.setdefault(field, dict(field=field, docs=0, pdf=0, candidates=0))
            record.update(checked=totals[field], assets=assets[field], field_group=parents.get(field),
                          field_description=data.get("defs", {}).get(field, ""),
                          asset_only=field not in parents and not record.get("docs") and not totals[field])
        self.verified = {}

    def status(self):
        return dict(index=self.version, sha256=self.digest, snapshot=self.data["summary"]["snapshot"],
                    snapshot_stale=self.stale, figures=len(self.whole), papers=len(self.docs),
                    assets=len(self.assets), fields=list(self.fields.values()))

    def check(self, name, expected, doc=None):
        doc = doc or {}
        file = path_in(self.root, name)
        self.lib.guard(self.rules, file, expected, doc.get("title", ""), doc.get("doi", ""))
        if file not in self.verified:
            digest = hashlib.sha256()
            with file.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            self.verified[file] = digest.hexdigest()
        if self.verified[file] != expected:
            raise ValueError(f"File changed, rebuild the index: {file.name}")
        return str(file)

    def decorate(self, original, kind):
        row = dict(original)
        if kind == "asset":
            row["local_path"] = self.check(row["path"], row["hash"])
        elif kind == "paper":
            if row.get("isolated"):
                return {k: row[k] for k in ("id", "title", "authors", "year", "doi", "field", "isolated") if k in row}
            row["pdfs"] = [dict(p, local_path=self.check(p["path"], p["hash"], row))
                           for p in row["pdfs"]]
        elif kind == "figure":
            docs = [self.docs[i] for i in row["docs"]]
            src = row.get("sourceHash")
            doc = next((d for d in docs if src and any(p["hash"] == src for p in d["pdfs"])),
                       docs[0] if docs else {})
            row.pop("alternatives", None)
            row["local_paths"] = [self.check(f["file"], f["hash"], doc) for f in row["files"]]
            row.update(paper_title=doc.get("title"), doi=doc.get("doi"))
            pdf = next((p for p in doc.get("pdfs", []) if not src or p["hash"] == src), None)
            if pdf:
                row["local_pdf"] = self.check(pdf["path"], pdf["hash"], doc)
            if row.get("preview"):
                row["preview"] = (self.check(row["preview"], row["previewHash"]) if row.get("previewHash")
                                  else str(path_in(self.root, row["preview"])))
        return row

    def find(self, kind="figure", field=None, query="", family=None, series=None,
             state=None, pdf=False):
        if field and field not in self.fields:
            raise ValueError("Unknown field. Use --kind field --limit 100")
        if kind not in ("figure", "paper") and (series or pdf):
            raise ValueError("--series and --pdf apply to figures and papers")
        if (kind != "figure" and state) or (kind not in ("figure", "asset") and family):
            raise ValueError("--state applies to figures, --family applies to figures and assets")
        family = FAMILY.get(family, family)
        tokens = normalize(query).split()
        if not field and not series and query.strip() in self.fields:
            field, tokens = query.strip(), []

        def match(words):
            if not tokens:
                return True
            text = normalize(" ".join(map(str, words)))
            return all(re.search(r"(?<![a-z])gis(?![a-z])", text) if t == "gis" else t in text
                       for t in tokens)

        if kind == "field":
            return [r for k, r in self.fields.items() if (not field or k == field)
                    and match([k, r.get("field_group") or "", r.get("field_description", "")])]
        if kind == "asset":
            return [a for a in self.assets if (not field or field == a.get("field"))
                    and (not family or a.get("family") == family)
                    and match([a.get(k, "") for k in ("id", "name", "label", "field", "family", "role", "tags", "source", "group")])]
        if kind == "paper":
            return [d for d in self.docs.values() if (not field or field == d["field"])
                    and (not series or series == d.get("legacy", d["origin"]))
                    and (not pdf or d["pdfs"] and not d.get("isolated")) and match(doc_text(d))]
        if kind != "figure":
            raise ValueError("Use --kind figure, asset, paper or field")
        found = []
        for p in self.pics:
            if not matches_state(p, state or "whole"):
                continue
            if (field and p["field"] != field) or (family and p["category"] != family):
                continue
            docs = [self.docs[i] for i in p["docs"]]
            if series and p.get("legacy") != series and not any(
                    d.get("legacy", d["origin"]) == series for d in docs):
                continue
            if pdf and not any(d["pdfs"] for d in docs):
                continue
            if tokens and not match([p.get(k, "") for k in
                                     ("id", "name", "tags", "field", "kind", "category", "caption", "number", "level")]
                                    + [doc_text(d) for d in docs]):
                continue
            found.append(p)
        return found

    @staticmethod
    def metadata(row, kind):
        """Local leads only. Never resolve files or return paths for a preliminary lookup."""
        if kind == "field":
            return dict(row)
        keys = {
            "paper": ("id", "field", "title", "year", "doi", "isolated"),
            "figure": ("id", "field", "number", "name", "category", "caption", "docs"),
            "asset": ("id", "field", "name", "label", "group", "family", "role"),
        }[kind]
        return {key: row[key] for key in keys if key in row}

    def search(self, args):
        kind = args.kind or "figure"
        if not 1 <= args.limit <= 10000:
            raise ValueError("Local limit must be between 1 and 10000")
        found = self.find(kind, args.field, args.query, args.family, args.series, args.state, args.pdf)
        metadata_only = getattr(args, "metadata_only", False)
        describe = self.metadata if metadata_only else self.decorate
        hits = [describe(row, kind) for row in found[:args.limit]]
        return dict(scope="local", index=self.version, index_sha256=self.digest, local_only=True,
                    upload_allowed=False, benchmark_allowed=False, snapshot=self.data["summary"]["snapshot"],
                    snapshot_stale=self.stale, kind=kind, field=args.field, query=args.query, family=args.family,
                    series=args.series, state=(args.state or "whole") if kind == "figure" else None,
                    metadata_only=metadata_only, pdf=args.pdf, matched=len(found), returned=len(hits), hits=hits)

    def approved(self, rows, *, examples=False):
        """Narrow the old allowlist without copying local documents or captions into it."""
        eligible = self.whole
        if examples:
            eligible = eligible + [p for p in self.pics if matches_state(p, "example")]
        by_hash = {p["files"][0]["hash"]: p for p in eligible if len(p["files"]) == 1
                   and not p.get("localOnly") and not any(self.docs[d].get("localOnly") for d in p["docs"])}
        isolated = {pdf["hash"] for doc in self.docs.values()
                    if doc.get("isolated") or doc.get("localOnly") for pdf in doc["pdfs"]}
        isolated.update(f["hash"] for p in self.data["pics"] if p.get("isolated") or p.get("localOnly")
                        or any(self.docs[d].get("isolated") for d in p["docs"]) for f in p["files"])
        isolated.update(a["hash"] for a in self.data["objects"] if a.get("isolated") or a.get("localOnly"))
        isolated.update(self.data.get("excludedHashes", []))
        isolated.update(a["previewHash"] for a in self.data["objects"] if a.get("previewHash")
                        and a["previewHash"] != a["hash"])
        family_names = {v: k for k, v in FAMILY.items()}
        asset_map = {x["hash"]: x for x in self.assets if not x.get("localOnly")}
        paper_hashes = {p["hash"] for d in self.docs.values() if not d.get("isolated")
                        and not d.get("localOnly") for p in d.get("pdfs", [])}
        result = []
        for row in rows:
            key = row["sha256"]
            if key in isolated or any(o.get("localOnly") or o.get("isolated") or o.get("local_only")
                                      for o in row.get("origins", [])):
                continue
            if row["kind"] == "asset":
                obj = asset_map.get(key)
                if not obj:
                    continue
                row = dict(row, field=obj.get("field", ""), role=obj.get("role", ""), label=obj.get("label", ""))
                if obj.get("family"):
                    row["family"] = [family_names.get(obj["family"], obj["family"])]
            if row["kind"] == "paper" and key not in paper_hashes:
                continue
            if row["kind"] == "figure":
                p = by_hash.get(key)
                if not p:
                    continue
                # Old collection denotes provenance. The current field and number describe this figure.
                row = dict(row, field=p["field"], category=p["category"], state=p["state"],
                           figure=p.get("number", ""), page=p.get("page"), catalog_id=p["id"],
                           family=[family_names.get(p["category"], p["category"])])
                row["origins"] = [dict(o, figure=row["figure"], page=row["page"]) for o in row["origins"]]
            result.append(row)
        return result

    def restrictions(self, rows):
        """Reject private and superseded local files even if copied to a job under another name."""
        allowed = {r["sha256"] for r in self.approved(rows, examples=True)}
        denied = set(self.rules["blocked_sha256"])
        denied.update(self.data.get("excludedHashes", []))
        denied.update(x["previewHash"] for x in self.data["objects"] if x.get("previewHash")
                      and x["previewHash"] != x["hash"])
        for p in self.data["pics"]:
            denied.update(f["hash"] for f in p["files"] if f["hash"] not in allowed)
            if p.get("previewHash"):
                denied.add(p["previewHash"])
        denied.update(x["hash"] for d in self.docs.values() for x in d["pdfs"] if x["hash"] not in allowed)
        denied.update(x["hash"] for x in self.data["objects"] if x["hash"] not in allowed)
        denied.update(r["sha256"] for r in rows if r["sha256"] not in allowed)
        folders = list(self.rules["excluded_roots"])
        folders.extend(str(self.root / name) for name in ("runs", "previews"))
        return dict(self.rules, blocked_sha256=denied, excluded_roots=folders)


def add_options(parser):
    parser.add_argument("--field", help="Exact primary field as shown in library.html")
    parser.add_argument("--series", help="Original source series")
    parser.add_argument("--state", choices=STATES, help="Default whole. Candidate and example require explicit selection.")
    parser.add_argument("--metadata-only", action="store_true",
                        help="Local index lookup without opening papers, figures or assets")
    parser.add_argument("--pdf", action="store_true", help="Filter by local PDF records")
