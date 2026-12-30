"""Publish reviewed shared additions to an installed field catalogue, entirely offline.

SQLite serializes writers. Its commit includes a pointer to durable staged bytes.
Readers stop on an incomplete publication. Resume consumes the same verified bytes.
"""
from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
from uuid import uuid4

if __package__:
    from . import domain_catalog as domain
else:
    import domain_catalog as domain


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stamp(content):
    return hashlib.sha256(content).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def text(row, key):
    val = row.get(key)
    require(isinstance(val, str) and val.strip() and val == val.strip(), f"Supply {key}")
    return val


def private(row):
    return (any(row.get(k) for k in ("isolated", "localOnly", "local_only", "private", "benchmark", "holdout"))
            or row.get("upload_allowed") is False or str(row.get("origin", "")).casefold() == "zotero"
            or row.get("role") in ("evaluation", "target", "test", "benchmark", "holdout")
            or row.get("split") in ("evaluation", "test", "benchmark", "holdout")
            or row.get("scope") in ("benchmark", "local", "private")
            or row.get("reviewed") is False)


def number(value):
    return re.sub(r"^(figure|fig|图)", "", re.sub(r"[\s.：:]+", "", str(value).casefold()))


def browser_data(lib, browser):
    script = lib.load(browser).strip()
    match = re.fullmatch(r"window\.LIB\s*=\s*(.+?);?", script, re.S)
    require(match, "Expected a standalone window.LIB assignment")
    return json.loads(match.group(1))


def field_decision(cat, approval_path):
    if approval_path is None:
        return None
    record = json.loads(cat.lib.load(approval_path))
    require(isinstance(record, dict) and record.get("decision") == "approved",
            "Wait for explicit approval of the proposed field or group")
    text(record, "confirmation")
    plan = json.loads(cat.lib.load(approval_path.parent / text(record, "plan")))
    result = domain.review_field(cat, plan, allow_registered=True)
    require(result["requires_field_approval"] and result["field_plan_id"] == record.get("field_plan_id"),
            "Field approval does not match this catalogue and proposal")
    return dict(result, confirmation_hash=cat.lib.stamp(record))


def validate(cat, rows, entries, base, decision=None):
    requested = {e.get("field") for e in entries if isinstance(e, dict) and isinstance(e.get("field"), str)}
    if decision:
        require(requested == {decision["field"]}, "Keep the approved field in its own batch")
    allowed = cat.approved(rows)
    rules = cat.restrictions(rows)
    shared_hashes = {r["sha256"] for r in allowed}
    seen = set()
    for entry in entries:
        require(isinstance(entry, dict) and not private(entry) and entry.get("scope") == "shared",
                "Only reviewed, shareable material is eligible")
        key = text(entry, "sha256")
        require(re.fullmatch(r"[0-9a-f]{64}", key) and key not in rules["blocked_sha256"],
                "Private, unapproved or superseded file")
        require(key not in seen, "Duplicate hash in this manifest. Keep one entry per file.")
        seen.add(key)
        src = (base / text(entry, "path")).resolve(strict=True)
        require("zotero" not in {s.casefold() for s in src.parts}, "Use the independent public source")
        field = text(entry, "field")
        # A material-only label does not create a research field.
        current = cat.fields.get(field)
        if not current or (current.get("asset_only") and entry.get("kind") != "asset") or (
                current.get("asset_only") and decision):
            require(decision and field == decision["field"],
                    "New field requires review-field and --field-approval before add")
            group, desc = decision["field_group"], decision["field_description"]
            current = cat.fields[field] = dict(field=field, field_group=group, field_description=desc)
            cat.data.setdefault("groups", {}).setdefault(group, []).append(field)
            cat.data.setdefault("defs", {})[field] = desc
        for k in ("field_group", "field_description"):
            if k in entry:
                require(text(entry, k) == current.get(k), "Field metadata conflicts with the reviewed placement")
        require(isinstance(entry.get("tags", []), list)
                and all(isinstance(t, str) for t in entry.get("tags", [])), "Use an array of text tags")
        kind = text(entry, "kind")
        if kind == "figure":
            require(entry.get("reviewed") is True and entry.get("state", domain.WHOLE) == domain.WHOLE
                    and not entry.get("canonical") and not entry.get("duplicateOf")
                    and entry.get("level") in ("original_source", "arxiv_source", "pdf_embedded", "tight_crop", "curated"),
                    "A complete reviewed figure is required")
            require(type(entry.get("page")) is int and entry["page"] > 0, "Use a positive page number")
            require(number(text(entry, "figure")) and text(entry, "caption"), "Supply the verified caption and number")
            require(text(entry, "category") in set(domain.FAMILY.values()) | set(cat.data["summary"].get("availableTypes", {}))
                    | {"实景图", "示意图", "关系图", "其他图"}, "Specify the primary figure type in Chinese")
            if src.suffix.casefold() == ".pdf":
                import fitz
                with fitz.open(src) as doc:
                    require(doc.page_count == 1, "A complete reference must be a single figure")
        if kind == "asset":
            require(entry.get("level") in ("transparent_icon", "component", "code"), "Specify a component level")
            require(text(entry, "group") in ("生成素材", "外部素材", "代码素材"), "Specify the asset group")
            require(re.search(r"[\u3400-\u9fff]", text(entry, "family")) and text(entry, "role"),
                    "Specify the asset's figure type and purpose")
        if kind in ("figure", "paper"):
            paper = text(entry, "paper")
            doc = cat.docs.get(paper)
            if doc:
                require(not private(doc) and doc["field"] == field, "Paper is private or belongs to a different field")
            if kind == "paper":
                title = cat.lib.normalized(text(entry, "title"))
                require(not doc or cat.lib.normalized(doc["title"]) == title, "Paper ID or title mismatch")
                require(not doc or not doc["pdfs"] or key in {p["hash"] for p in doc["pdfs"]},
                        "A different PDF is already linked. Review the version first.")
                for existing in cat.docs.values():
                    same_doi = entry.get("doi") and domain.normalize(entry["doi"]) == domain.normalize(existing.get("doi", ""))
                    if cat.lib.normalized(existing["title"]) == title or same_doi:
                        require(existing["id"] == paper and not private(existing),
                                "Use the existing eligible paper ID. Do not re-register private papers.")
        if key in shared_hashes:
            known = next(r for r in allowed if r["sha256"] == key)
            require(known["kind"] == kind and known["collection"] == entry.get("collection"),
                    "Existing file has a different kind or provenance")
    return rules


def merge(cat, items, rows, public):
    data = cat.data
    lookup = {r["sha256"]: r for r in rows}
    assets = {a["hash"]: a for a in data["objects"]}
    docs, affected, pic_rows, obj_rows = cat.docs, set(), [], []
    public_docs = {d["id"]: d for d in public["docs"]}
    pdf_owner = {p["hash"]: d["id"] for d in docs.values() for p in d["pdfs"]}
    figures = {f["hash"]: p for p in data["pics"] for f in p["files"]}
    positions = {(d, number(p.get("number", ""))) for p in cat.whole for d in p["docs"]}
    for e in sorted(items, key=lambda v: v["kind"] != "paper"):
        sha = e["sha256"]
        row = lookup[sha]
        tags, field, title = e.get("tags", []), e["field"], e["title"]
        if e["kind"] == "asset":
            if sha in assets:
                require(assets[sha].get("field") == field and not private(assets[sha]), "Incorrect asset field")
                continue
            asset = dict(id=row["id"], path=row["path"], hash=sha, field=field, name=title,
                         label=e.get("label", title), group=e["group"], role=e["role"], family=e["family"],
                         source=e["source"], tags=tags, general=e.get("reuse") == "general")
            data["objects"].append(asset)
            obj_rows.append(asset)
            continue
        pid = e["paper"]
        if e["kind"] == "paper":
            if sha in pdf_owner:
                require(pdf_owner[sha] == pid, "The same PDF already has a different paper ID")
                continue
            if pid not in docs:
                d = dict(id=pid, title=title, field=field, origin="共享库", pdfs=[], tags=tags, sub=pid, keys=[],
                         legacy=e["collection"], type="article", n=0, more=0, versions=0, direct=0, notes=[],
                         link=e["source"], doi=e.get("doi", ""), authors=e.get("authors", ""), year=str(e.get("year", "")))
                docs[pid] = d
                data["docs"].append(d)
                public["docs"].append(d)
                public_docs[pid] = d
            d = docs[pid]
            require(not d.get("pdfs") and pid in public_docs, "Check the existing paper and PDF first")
            d["pdfs"] = [dict(path=row["path"], hash=sha, pages=row["origins"][0]["pages"], why="馆藏原文", rank=5)]
            public_docs[pid]["pdfs"] = d["pdfs"]
            pdf_owner[sha] = pid
            continue
        d = docs.get(pid)
        require(d and not private(d) and d["field"] == field and d.get("pdfs") and pid in public_docs,
                "Supply the verified public paper and its primary field before registering a figure")
        pdf = d["pdfs"][0]
        require(pdf["hash"] in lookup and lookup[pdf["hash"]]["kind"] == "paper" and e["page"] <= pdf["pages"],
                "The cited page is outside the shared PDF")
        if e.get("paper_title"):
            require(cat.lib.normalized(e["paper_title"]) == cat.lib.normalized(d["title"]), "Wrong source paper")
        if sha in figures:
            old = figures[sha]
            require(old["state"] == domain.WHOLE and not private(old) and pid in old["docs"]
                    and number(old["number"]) == number(e["figure"]) and old["page"] == e["page"]
                    and old["category"] == e["category"], "Conflicting figure metadata")
            continue
        key = (pid, number(e["figure"]))
        require(key not in positions, "That paper and figure number already have a primary version")
        positions.add(key)
        p = dict(id=row["id"], name=title, field=field, docs=[pid], kind=e["category"], category=e["category"],
                 state=domain.WHOLE, bucket="逐张核对", level=e["level"], files=[dict(file=row["path"], hash=sha)],
                 preview=row.get("preview", row["path"]), page=e["page"], number=e["figure"], caption=e["caption"],
                 tags=tags, legacy=e["collection"], link=e["source"], sourceHash=pdf["hash"], pdf=pdf["path"])
        data["pics"].append(p)
        affected.add(pid)
        pic_rows.append(p)
    for pid in affected:
        count = sum(p["state"] == domain.WHOLE and pid in p["docs"] for p in data["pics"])
        docs[pid]["n"] = public_docs[pid]["n"] = count
    public["pics"].extend(pic_rows)
    public["objects"].extend(obj_rows)
    isolated = {d["id"] for d in docs.values() if d.get("isolated")}
    public["pics"] = [p for p in public["pics"] if not p.get("isolated") and not isolated.intersection(p["docs"])]
    public["objects"] = [a for a in public["objects"] if not a.get("isolated")]
    public["docs"] = [dict(id=d["id"], title=d["title"], origin=d.get("origin", ""),
                           field=d["field"], isolated=True, pdfs=[], n=0)
                      if d["id"] in isolated or d.get("isolated") else d for d in public["docs"]]
    active_fields = {item["field"] for item in data["summary"]["fields"]} | set(data.get("defs", {}))
    recount(data, {k: v for k, v in cat.fields.items() if k in active_fields})
    data["audit"] = dict(categories=data["summary"]["buckets"], byKind=data["summary"]["availableTypes"],
                         bySource=data["summary"]["checkedLevels"])
    for key in ("summary", "groups", "defs"):
        public[key] = data[key]


def recount(data, fields):
    s = data["summary"]
    pics = [p for p in data["pics"] if not p.get("isolated")]
    docs = data["docs"]
    assets = [a for a in data["objects"] if not a.get("isolated")]
    whole = [p for p in pics if p["state"] == domain.WHOLE and not p.get("isolated")]
    linked = {d for p in pics if not p.get("isolated") for d in p["docs"]}
    full = {d for p in whole for d in p["docs"]}

    def stats(field):
        def select(rows):
            return [x for x in rows if not field or x.get("field") == field]
        group, sub, complete = select(docs), select(pics), select(whole)
        accessible = [d for d in group if not d.get("isolated")]
        pdf = sum(bool(d.get("pdfs")) for d in accessible)
        old = fields.get(field, {}) if field else s.get("all", {})
        return dict(old, field=field or "合计", docs=len(group), pdf=pdf, isolated=len(group)-len(accessible),
                    missing=len(accessible)-pdf, checked=len(complete), examples=sum(p["bucket"] == "示例" for p in sub),
                    candidates=sum(p["state"] == "候选" for p in sub), withPics=sum(d["id"] in linked for d in group),
                    withChecked=sum(d["id"] in full for d in group), assets=len(select(assets)),
                    new=old.get("new", 0)+len(complete)-old.get("checked", 0))

    s.update(all=stats(None), fields=[stats(k) for k in fields], assets=len(assets), totalPics=len(data["pics"]),
             kinds=dict(Counter(p["category"] for p in pics)), availableTypes=dict(Counter(p["category"] for p in whole)),
             sources=dict(Counter(p["level"] for p in pics)), checkedLevels=dict(Counter(p["level"] for p in whole)),
             buckets=dict(Counter(p["bucket"] for p in pics)), assetFields=dict(Counter(a["field"] for a in assets)),
             files=sum(len(d["pdfs"]) for d in docs if not d.get("isolated")),
             byOrigin=dict(Counter(d["origin"] for d in docs if d.get("pdfs") and not d.get("isolated"))),
             unlinked=sum(1 for d in docs if d["pdfs"] and not d.get("isolated") and d["id"] not in linked))


def archive(root, folder, files, lib, rows, entries, decision):
    revision = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex
    run = folder / "updates" / revision
    run.mkdir(parents=True, exist_ok=False)
    records = []
    for i, (name, content) in enumerate(files.items()):
        path = (root / name).resolve()
        require(path.is_relative_to(root), "Unsafe publication path")
        old = path.read_bytes() if path.exists() else None
        if old == content:
            continue
        if old is not None:
            (run / f"{i}.before.gz").write_bytes(gzip.compress(old, compresslevel=2))
        (run / f"{i}.after.gz").write_bytes(gzip.compress(content, compresslevel=2))
        records.append(dict(name=name, id=i, before=None if old is None else stamp(old), after=stamp(content)))
    review = None if not decision else {k: decision[k] for k in (
        "field_plan_id", "action", "field_group", "field", "confirmation_hash")}
    plan = encode(dict(files=records, catalog=lib.stamp(rows), manifest=lib.stamp(entries), field_review=review))
    (run / "plan.json").write_bytes(plan)
    return revision, stamp(plan)


def replace(target, raw, folder):
    target.parent.mkdir(exist_ok=True, parents=True)
    pending = folder / (uuid4().hex + ".next")
    with pending.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(pending, target)


def resume(root, lib):
    with closing(lib.connect(root, True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        entry = domain.pending(db)
        if not entry:
            return None
        revision, seal = entry
        require(re.fullmatch(r"\d{8}T\d{6}-[a-f0-9]{32}", revision), "Invalid revision ID")
        folder = domain.binding_path(root).parent / "updates" / revision
        raw = (folder / "plan.json").read_bytes()
        require(stamp(raw) == seal, "Update plan changed. Inspect the archived revision")
        plan = json.loads(raw)
        lib.policy(root, db)
        for record in plan["files"]:
            target = (root / record["name"]).resolve()
            require(target.is_relative_to(root), "Unsafe update path")
            now = stamp(target.read_bytes()) if target.exists() else None
            if now == record["after"]:
                continue
            require(now == record["before"], f"Unexpected concurrent change: {target.name}")
            raw = gzip.decompress((folder / f"{record['id']}.after.gz").read_bytes())
            require(stamp(raw) == record["after"], "Corrupt release archive")
            replace(target, raw, folder)
            require(stamp(target.read_bytes()) == record["after"], "Published file verification failed")
        require(lib.stamp(lib.catalog(root, db)) == plan["catalog"], "Published file catalogue differs")
        db.execute("UPDATE domain_publications SET completed=1 WHERE revision=?", (revision,))
        return revision


def prepare(root, lib, db, entries, base, field_approval=None):
    cat = domain.load(root, lib)
    require(not cat.stale, "Shared catalogue or Zotero snapshot changed. Reconcile the previous release first")
    binding_path, index, browser, previous = domain.files(root, lib)
    public = browser_data(lib, browser)
    for key in ("pics", "objects"):
        expected = {o["id"] for o in cat.data[key] if not o.get("isolated")}
        visible = [o for o in public[key] if not o.get("isolated")]
        actual = {o["id"] for o in visible}
        require(actual == expected and len(actual) == len(visible),
                f"Browser and domain index disagree on {key}")
    rows = lib.catalog(root, db)
    require(lib.stamp(rows) == previous["catalog"], "Unverified database change")
    decision = field_decision(cat, field_approval)
    rules = validate(cat, rows, entries, base, decision)
    files = {}
    for entry in entries:
        lib.register(root, db, rules, entry, base, staged=files)
    rows = lib.catalog(root, db)
    for r in rows:
        if r["path"] in files and r["path"].endswith(".pdf") and "preview" not in r:
            import fitz
            with fitz.open(stream=files[r["path"]], filetype="pdf") as doc:
                page = doc[0]
                factor = min(5, 840 / max(page.rect.width, page.rect.height))
                name = "previews/" + r["sha256"] + ".jpg"
                files[name] = page.get_pixmap(matrix=fitz.Matrix(factor, factor)).tobytes("jpeg")
                r["preview"] = name
    merge(cat, entries, rows, public)
    cat.data['summary']['merged'] = datetime.now().astimezone().date().isoformat()
    if lib.stamp(rows) == previous["catalog"] and not files:
        return None
    next_cat = domain.Catalogue(root, lib, cat.data, cat.rules, False, "")
    approved = next_cat.approved(rows)
    require({e["sha256"] for e in entries} <= {r["sha256"] for r in approved},
            "Not all proposed files are eligible. Check the source and permissions")
    lib.export(root, approved, staged=files)
    data = encode(cat.data)
    script = b"window.LIB=" + encode(public).replace(b"<", b"\\u003c") + b";\n"
    proof = dict(previous, source=index.relative_to(root).as_posix(), index_sha256=stamp(data),
                 browser_sha256=stamp(script), catalog=lib.stamp(rows))
    files[index.relative_to(root).as_posix()] = data
    files[browser.relative_to(root).as_posix()] = script
    summary_path = index.with_name("summary.json")
    if summary_path.exists():
        files[summary_path.relative_to(root).as_posix()] = encode(cat.data["summary"])
    files[binding_path.relative_to(root).as_posix()] = encode(proof)
    require(stamp(index.read_bytes()) == previous["index_sha256"]
            and json.loads(lib.load(binding_path)) == previous
            and (not previous.get("browser_sha256") or stamp(browser.read_bytes()) == previous["browser_sha256"]),
            "Domain index changed while preparing release")
    revision, seal = archive(root, binding_path.parent, files, lib, rows, entries, decision)
    db.execute("CREATE TABLE IF NOT EXISTS domain_publications("
               "revision TEXT PRIMARY KEY, checksum TEXT NOT NULL, completed INTEGER NOT NULL)")
    db.execute("INSERT INTO domain_publications VALUES(?,?,0)", (revision, seal))
    return revision


def apply(root, lib, manifest, field_approval=None):
    # A committed update is finished before accepting more files. BEGIN IMMEDIATE
    # excludes other writers from validation through creation of the release plan.
    resumed = resume(root, lib)
    if manifest is None:
        return dict(resumed=resumed)
    entries = json.loads(lib.load(manifest))
    require(isinstance(entries, list) and entries, "Supply a nonempty manifest array")
    with closing(lib.connect(root, True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        require(not domain.pending(db), "Concurrent update is publishing. Retry this manifest")
        revision = prepare(root, lib, db, entries, manifest.parent, field_approval)
    if revision is not None:
        try:
            resume(root, lib)
        except (ValueError, OSError, lib.sqlite3.Error) as exc:
            raise ValueError(f"SQLite committed {revision}. Run figure_library.py resume. Detail: {exc}") from exc
    return dict(revision=revision, unchanged=revision is None, resumed=resumed)
