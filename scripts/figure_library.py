"""Shared offline scientific figure catalogue. No network, model calls or recursive discovery."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from functools import lru_cache
import unicodedata
import sys

if __package__:
    from . import domain_catalog
else:
    import domain_catalog

CONFIG = Path.home() / ".config" / "paper-figure-workflow" / "library.json"
KINDS = ("paper", "figure", "asset")
TYPES = {".png", ".jpg", ".jpeg", ".webp", ".jpx", ".svg", ".pdf", ".eps", ".tif", ".tiff"}
LEVELS = {"arxiv_source", "original_source", "pdf_embedded", "tight_crop", "curated",
          "local_diagram", "transparent_icon", "pdf", "component", "code"}
SCHEMA = "paper-figure-library/1"


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def load(path):
    return path.read_text(encoding="utf-8-sig")


def write_once(path, data):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(encode(data) + "\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stamp(data):
    return digest(encode(data).encode())


def normalized(value):
    text = unicodedata.normalize("NFKD", value).casefold()
    return "".join(c for c in text if c.isalnum())


def home():
    raw = os.environ.get("PAPER_FIGURE_LIBRARY")
    if not raw and CONFIG.is_file():
        raw = json.loads(load(CONFIG))["root"]
    folder = Path(raw).expanduser() if raw else Path.home() / "paper-figure-library"
    if not folder.is_absolute():
        raise ValueError("Use an absolute library path")
    return folder.resolve()


def start(root):
    root.mkdir(parents=True, exist_ok=True)
    if (root / "catalog.sqlite").exists():
        raise ValueError("Existing library. Use status instead of reinitializing.")
    if not (root / "policy.json").exists():
        write_once(root / "policy.json", dict(excluded_roots=[], blocked_sha256=[],
                                              blocked_titles=[], blocked_sources=[]))
    with closing(sqlite3.connect(root / "catalog.sqlite")) as db:
        db.execute("PRAGMA journal_mode=PERSIST")
        db.execute("CREATE TABLE metadata (version TEXT, policy TEXT)")
        db.execute("INSERT INTO metadata VALUES (?,?)", (SCHEMA, digest((root / "policy.json").read_bytes())))
        db.execute("CREATE TABLE items (sha TEXT PRIMARY KEY, id TEXT UNIQUE, kind TEXT, path TEXT, bytes INTEGER)")
        db.execute("CREATE TABLE origins (sha TEXT REFERENCES items(sha), data TEXT, PRIMARY KEY(sha,data))")
        create_collections(db)
        db.commit()


def create_collections(db):
    db.execute("CREATE TABLE IF NOT EXISTS item_collections("
               "sha TEXT PRIMARY KEY REFERENCES items(sha), collection TEXT NOT NULL CHECK(trim(collection) <> ''))")


def collection_map(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='item_collections'").fetchone():
        return {}  # Old catalogues remain readable before assignment.
    return dict(db.execute("SELECT sha,collection FROM item_collections"))


def validate_collection(value):
    if not isinstance(value, str) or not value or value != value.strip() or any(
            ch in value for ch in "/\\>›→|,，、;；\n\r\t"):
        raise ValueError("Choose one flat source collection for the file")
    return value


def assign_collection(db, sha, value):
    # One owner per file, including when a new provenance record is added.
    value = validate_collection(value)
    db.execute("INSERT OR IGNORE INTO item_collections(sha,collection) VALUES(?,?)", (sha, value))
    owner = db.execute("SELECT collection FROM item_collections WHERE sha=?", (sha,)).fetchone()[0]
    if owner != value:
        raise ValueError(f"Already filed in {owner!r}. Use that collection when adding provenance.")


def connect(root, edit=False):
    uri = (root / "catalog.sqlite").as_uri() + ("?mode=rw" if edit else "?mode=ro")
    db = sqlite3.connect(uri, uri=True, timeout=90)
    if edit:
        db.execute("PRAGMA journal_mode=PERSIST")
        db.execute("PRAGMA foreign_keys=ON")
    return db


def policy(root, db):
    raw = (root / "policy.json").read_bytes()
    if db.execute("SELECT * FROM metadata").fetchall() != [(SCHEMA, digest(raw))]:
        raise ValueError("Library policy changed. Check exclusions and build a new verified catalogue.")
    return json.loads(raw)


@lru_cache(maxsize=128)
def excluded(path):
    return Path(path).resolve()


def guard(rules, path, sha, title="", source=""):
    if sha in rules["blocked_sha256"] or normalized(title) in rules["blocked_titles"]:
        raise ValueError("Reserved or superseded material")
    if any(path.is_relative_to(excluded(d)) for d in rules["excluded_roots"]):
        raise ValueError("Outside the shared retrieval scope")
    if any(s in source for s in rules["blocked_sources"]):
        raise ValueError("Blocked source")
    if any(x.casefold() in {"evaluation", "reserve", "targets", "holdout", "ground_truth",
                             "experiments", "benchmarks", "candidate_pages"} for x in path.parts):
        raise ValueError("Do not ingest test, experimental or page folders")


def image_extension(header, fallback):
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if b"<svg" in header.lower() and fallback not in {".py", ".r", ".txt", ".json", ".pdf"}:
        return ".svg"
    return fallback


def validate_classification(entry):
    # Domain is the subject of the research. Reuse across subjects is independent.
    general = entry.get("reuse", "domain") == "general"
    subject = entry.get("domain") or ""
    if not isinstance(subject, str) or entry.get("reuse", "domain") not in {"domain", "general"}:
        raise ValueError("Use a domain string or reuse=general")
    if general:
        if subject or entry.get("topic") or entry.get("kind") == "paper":
            raise ValueError("General examples and components have no domain or research topic")
    elif (not subject.strip() and not entry.get("collection")) or subject.strip().casefold() in {
        "mixed", "stats", "quantitative", "method", "taxonomy", "spatial", "universal",
        "unclassified", "any", "统计图例", "混合图例", "跨领域通用", "统计图", "混合图", "框架图", "方法图"
    }:
        raise ValueError("Specify a research domain, or set reuse=general for reusable examples")
    topics = entry.get("topic", [])
    if isinstance(topics, str):
        topics = [topics]
    if not isinstance(topics, list) or not all(isinstance(t, str) and t.strip() for t in topics):
        raise ValueError("Use a topic string or a list of topics")


def register(root, db, rules, entry, base, *, staged=None):
    if any(entry.get(k) for k in ("private", "localOnly", "local_only", "isolated", "benchmark", "holdout")):
        raise ValueError("Do not register private or isolated material")
    if entry.get("scope") != "shared" or entry.get("level") not in LEVELS:
        raise ValueError("Require explicit shared scope and a supported extraction level")
    if not all(isinstance(entry.get(k), str) and entry[k].strip() for k in
               ["path", "title", "source", "kind", "sha256"]):
        raise ValueError("Record path, title, source, kind, sha256")
    collection = validate_collection(entry.get("collection"))
    validate_classification(entry)
    kind = entry["kind"]
    origin = (base / entry["path"]).resolve(strict=True)
    ext = origin.suffix.lower()
    if kind not in KINDS or ext not in (TYPES | ({".py", ".r", ".txt", ".json"} if kind == "asset" else set())):
        raise ValueError("Unsupported material")
    if kind == "paper" and (ext != ".pdf" or entry["level"] != "pdf"):
        raise ValueError("A paper must be a PDF")
    if kind != "paper" and entry["level"] == "pdf":
        raise ValueError("Do not register full papers as visuals")
    sha = entry["sha256"]
    guard(rules, origin, sha, entry.get("paper_title") or entry["title"], entry["source"])
    raw = origin.read_bytes()
    if not raw or digest(raw) != sha:
        raise ValueError(f"Expected different bytes for {origin.name}")
    if kind == "figure" and ext == ".pdf":
        import fitz
        with fitz.open(stream=raw, filetype="pdf") as doc:
            if not doc.is_pdf or doc.needs_pass or not doc.page_count:
                raise ValueError("Unreadable figure file")
            if doc.page_count > 1:
                if entry["level"] not in {"arxiv_source", "original_source"}:
                    raise ValueError("Supply a single original vector figure")
                entry = dict(entry, tags=sorted(set(entry.get("tags", [])) | {"多页源文件，仅筛选"}))
    if kind == "paper":
        import fitz
        with fitz.open(stream=raw, filetype="pdf") as doc:
            if not doc.is_pdf or doc.needs_pass or not doc.page_count:
                raise ValueError("Unreadable PDF")
            if normalized(entry["title"]) not in normalized(doc[0].get_text()):
                raise ValueError("Check paper title against the first page")
            for page in doc:
                _ = page.rect
            entry = dict(entry, pages=len(doc))
    ext = image_extension(raw[:1024], ext)
    known = db.execute("SELECT kind,path,id FROM items WHERE sha=?", (sha,)).fetchone()
    if known and known[0] != kind:
        raise ValueError("Identical bytes already registered in a different role")
    rel = known[1] if known else f"{kind}s/{sha[:2]}/{sha}{ext}"
    target = (root / rel).resolve()
    if not target.is_relative_to(root):
        raise ValueError("Invalid storage path")
    if not target.exists():
        if staged is not None:
            staged[rel] = raw
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(raw)
    if target.exists() and digest(target.read_bytes()) != sha:
        raise ValueError("Archive checksum mismatch")
    uid = known[2] if known else f"{kind[0]}-{sha[:20]}"
    db.execute("INSERT OR IGNORE INTO items VALUES(?,?,?,?,?)", (sha, uid, kind, rel, len(raw)))
    create_collections(db)
    assign_collection(db, sha, collection)
    metadata = {k: v for k, v in entry.items() if k not in ("path", "sha256", "kind", "scope", "collection")}
    metadata["origin"] = str(origin)
    db.execute("INSERT OR IGNORE INTO origins VALUES(?,?)", (sha, encode(metadata)))
    return uid


def catalog(root, db):
    owners = collection_map(db)
    groups = {}
    for sha, uid, kind, rel, size, data in db.execute(
            "SELECT sha,id,kind,path,bytes,data FROM items JOIN origins USING(sha) ORDER BY sha,data"):
        row = groups.setdefault(sha, dict(id=uid, kind=kind, path=rel, sha256=sha, size=size, origins=[]))
        row["collection"] = owners.get(sha, "未分配")
        row["origins"].append(json.loads(data))
    for row in groups.values():
        row["origins"].sort(key=lambda a: (-a.get("priority", 0), a["title"]))
        primary = row["origins"][0]
        row.update({k: primary[k] for k in ["title", "level", "source"]})
        row["general"] = any(a.get("reuse") == "general" for a in row["origins"])
        for field in ["domain", "topic", "paper", "family", "tags"]:
            values = set()
            for a in row["origins"]:
                x = a.get(field)
                if x:
                    values.update(x if isinstance(x, list) else [x])
            row[field] = sorted(values)
        row["priority"] = primary.get("priority", 0)
        thumb = "previews/" + row["sha256"] + ".jpg"
        if (root / thumb).is_file():
            row["preview"] = thumb
        if len(row["family"]) > 1 and "unclassified" in row["family"]:
            row["family"].remove("unclassified")
        if primary.get("level") == "curated" and "待筛" in row["tags"]:
            row["tags"].remove("待筛")
    return sorted(groups.values(), key=lambda a: (-a["priority"], a["paper"], a["title"], a["id"]))


def library_rows(rows, assets=False):
    return [r for r in rows if (r["kind"] == "asset") == assets]


def lookup(rows, query="", kind=None, domain=None, family=None, limit=15, *, topic=None, general=False, collection=None):
    rows = library_rows(rows, assets=(kind == "asset"))
    tokens = query.casefold().split()
    codes = {p.casefold() for row in rows for p in row["paper"] if re.fullmatch(r"[A-Za-z]+[0-9]+", p)}
    requested = codes.intersection(tokens)
    matches = []
    for row in rows:
        if requested and not requested.issubset({p.casefold() for p in row["paper"]}):
            continue
        if collection and row.get("collection") != collection:
            continue
        if kind and row["kind"] != kind:
            continue
        if general and not row.get("general"):
            continue
        if topic and topic not in row.get("topic", []):
            continue
        if domain and domain not in row["domain"]:
            continue
        if family and family not in row["family"] and "any" not in row["family"]:
            continue
        fields = [row["id"], row["title"], row.get("collection", ""), *row["paper"], *row["family"], *row["domain"], *row.get("topic", []), *row["tags"]]
        for origin in row["origins"]:
            fields += [str(origin.get(f, "")) for f in
                       ("paper_title", "title", "source", "caption", "member", "figure", "borrow", "page_hint")]
        fields += [str(row.get(k, "")) for k in ("role", "label", "field", "category")]
        haystack = " ".join(fields).casefold()
        if all(x in haystack for x in tokens):
            matches.append(row)
    return matches[:limit]


def search(root, query, kind=None, domain=None, family=None, limit=15, *, topic=None, general=False,
           collection=None, field=None):
    """Build a shared receipt. Ordinary CLI browsing goes through the local catalogue."""
    if general and (domain or topic):
        raise ValueError("Query general resources separately from research domains and topics")
    if not 1 <= limit <= 500:
        raise ValueError("Use a limit between 1 and 500")
    with closing(connect(root)) as db:
        rules = policy(root, db)
        rows = catalog(root, db)
    release = None
    if domain_catalog.available(root):
        release = domain_catalog.load(root, sys.modules[__name__])
        if release.stale:
            raise ValueError("Local and shared indexes differ. Validate the current release before issuing receipts.")
        rows = release.approved(rows, examples=general)
        if field:
            if field not in release.fields:
                raise ValueError("Unknown primary field. Use search --kind field")
            allowed = {f["hash"] for p in release.whole if p["field"] == field for f in p["files"]}
            allowed.update(f["hash"] for d in release.docs.values() if d["field"] == field for f in d["pdfs"])
            allowed.update(a["hash"] for a in release.assets if a.get("field") == field)
            rows = [r for r in rows if r["sha256"] in allowed]
        family = {v: k for k, v in domain_catalog.FAMILY.items()}.get(family, family)
    elif field:
        raise ValueError("--field requires a local domain catalogue")
    hits = []
    matched = lookup(rows, query, kind, domain, family, len(rows), topic=topic, general=general, collection=collection)
    for r in matched[:limit]:
        x = {k: v for k, v in r.items() if k not in {"origins", "size", "priority", "preview"}}
        file = (root / x["path"]).resolve(strict=True)
        if not file.is_relative_to(root / (r["kind"] + "s")):
            raise ValueError("File outside library")
        guard(rules, file, r["sha256"], r.get("title", ""), r.get("source", ""))
        if digest(file.read_bytes()) != r["sha256"]:
            raise ValueError("Approved file changed. Check its source before use.")
        x["path"] = str(file)
        for k in ("page", "figure", "member", "paper_title", "caption", "page_hint"):
            if r["origins"][0].get(k):
                x[k] = r["origins"][0][k]
        hits.append(x)
    extra = {"field": field, "index_sha256": release.digest} if release else {}
    return dict(schema=SCHEMA, scope="shared", policy=stamp(rules), query=query, kind=kind, **extra,
                collection=collection, domain=domain, topic=topic, general=general, family=family, limit=limit,
                library="assets" if kind == "asset" else "references",
                total=len(library_rows(rows, kind=="asset")), matched=len(matched), returned=len(hits), hits=hits)


def receipt(result):
    return dict(result, checksum=stamp(result))


def check_receipt(info):
    data = dict(info)
    if data.pop("checksum", None) != stamp(data) or data.get("schema") != SCHEMA:
        raise ValueError("Library search record changed")
    if data.get("scope") != "shared" or not isinstance(data.get("hits"), list):
        raise ValueError("Invalid library search record")
    if not any(data.get(f) for f in ("query", "field", "collection", "domain", "topic", "general", "family", "kind")):
        raise ValueError("Provide a scoped library search")
    return data


def enforce(plan, base):
    """Bind the first review to a local lookup or an isolated benchmark allowlist."""
    mode = plan.get("scope")
    if mode == "benchmark":
        if not plan.get("allowlist") or not plan.get("allowlist_sha256"):
            raise ValueError("Specify a frozen benchmark allowlist and hash")
        path = (base / plan["allowlist"]).resolve(strict=True)
        raw = path.read_bytes()
        if digest(raw) != plan.get("allowlist_sha256"):
            raise ValueError("Benchmark allowlist changed")
        allowed = set()
        for line in raw.decode("utf-8-sig").splitlines():
            row = json.loads(line)
            if row.get("role") != "reference" or "case" in row or not re.fullmatch("[a-f0-9]{64}", row.get("sha256", "")):
                raise ValueError("Only allowlisted references are permitted")
            allowed.add(row["sha256"])
        return mode, allowed
    if mode != "shared" or not plan.get("library_search") or not plan.get("library_gaps"):
        raise ValueError("Search the shared library first. Record scope, library_search and library_gaps")
    record = json.loads(load(base / plan["library_search"]))
    result = check_receipt(record)
    if plan.get("search_checksum") != record["checksum"]:
        raise ValueError("Use the search checksum for this direction")
    root = home()
    with closing(connect(root)) as db:
        rules = policy(root, db)
        if result["policy"] != stamp(rules):
            raise ValueError("Wrong library policy")
        for hit in result["hits"]:
            if not db.execute("SELECT 1 FROM items WHERE sha=? AND id=?", (hit["sha256"], hit["id"])).fetchone():
                raise ValueError("Library hit unavailable")
        if domain_catalog.available(root):
            release = domain_catalog.load(root, sys.modules[__name__])
            rows = catalog(root, db)
            if release.stale:
                raise ValueError("The shared catalogue is out of date")
            rules = release.restrictions(rows)
            rules["field_catalogue"] = True
            if "field_plan" in plan:
                rules["field_proposal"] = domain_catalog.review_field(release, plan, allow_registered=True)
            if any(hit["sha256"] in rules["blocked_sha256"] for hit in result["hits"]):
                raise ValueError("Search again. The receipt includes a private or superseded item.")
    return mode, rules


def collection_counts(rows):
    counts = {}
    for row in rows:
        owner = row["collection"]
        counts[owner] = counts.get(owner, 0) + 1
    return counts


def summary(rows):
    return {k: sum(x["kind"] == k for x in rows) for k in KINDS}


def check(root, rows, rules):
    for row in rows:
        path = (root / row["path"]).resolve(strict=True)
        if not path.is_relative_to(root / (row["kind"] + "s")) or digest(path.read_bytes()) != row["sha256"]:
            raise ValueError(f"Missing or changed object {row['id']}")
        for a in row["origins"]:
            guard(rules, Path(a["origin"]), row["sha256"], a.get("paper_title") or a["title"], a["source"])


def paper_previews(root, rows):
    """Create browser thumbnails for new vector files without changing their source."""
    for row in rows:
        if "preview" in row or not row["path"].endswith(".pdf"):
            continue
        import fitz
        name = "previews/" + row["sha256"] + ".jpg"
        with fitz.open(root / row["path"]) as pdf:
            page = pdf[0]
            scale = min(5, 840 / max(page.rect.width, page.rect.height))
            data = page.get_pixmap(matrix=fitz.Matrix(scale, scale)).tobytes("jpeg")
        (root / "previews").mkdir(exist_ok=True)
        with (root / name).open("xb") as out:
            out.write(data)
        row["preview"] = name


def export(root, rows, *, staged=None):
    template = Path(__file__).resolve().parents[1] / "references" / "library.html"
    public = []
    for row in rows:
        entry = dict(row)
        entry["origins"] = [{k: v for k, v in a.items() if k != "origin"} for a in row["origins"]]
        public.append(entry)
    notes = '<a href="library-notes.html">归档说明 ↗</a>' if (root / "library-notes.html").is_file() else ""
    # Keep a separately opted-in domain browser intact when refreshing the approved catalogue.
    has_domains = all((root / fn).is_file() for fn in ("library.html", "search_library.py", "reference-catalog.html", "runs/domain_v1/catalog.js"))
    ref_page = "reference-catalog.html" if has_domains else "index.html"
    scoped = domain_catalog.available(root)
    if scoped:
        ref_page = "approved-references.html"
    asset_page = "approved-assets.html" if scoped else "assets.html"
    for assets, file in [(False, ref_page), (True, asset_page)]:
        data = encode(library_rows(public, assets)).replace("<", r"\u003c")
        extra = ""
        if assets and (root / "asset-sources.html").is_file():
            extra = '<a href="asset-sources.html">素材来源 ↗</a>'
        if not assets and (root / "examples.html").is_file():
            extra = '<a href="examples.html">构图示例 ↗</a>'
        zotero = '<a href="zotero.html">Zotero 文献</a>' if (root / "zotero.html").is_file() else ""
        page = (load(template).replace("__NOTES__", notes).replace("__EXTRA__", extra)
                .replace("__ZOTERO_LINK__", zotero).replace("__MODE__", "assets" if assets else "references")
                .replace("__NAME__", "素材库" if assets else "参考库").replace("__CATALOG__", data))
        if scoped:
            page = page.replace("assets.html", asset_page)
        if has_domains or scoped:
            page = page.replace('href="index.html">参考库', f'href="{ref_page}">参考库')
            page = page.replace('<div class="switch">', '<div class="switch"><a href="library.html">领域总览</a>', 1)
        if staged is not None:
            staged[file] = page.encode("utf-8")
        else:
            (root / file).write_text(page, encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, help="Override catalogue location for this command only")
    cmds = ap.add_subparsers(dest="action", required=True)
    cmds.add_parser("init")
    cmds.add_parser("status")
    cmds.add_parser("audit")
    cmds.add_parser("export")
    cmds.add_parser("resume", help="Finish a committed domain update from its verified local snapshot")
    add = cmds.add_parser("add")
    add.add_argument("--manifest", type=Path, required=True)
    add.add_argument("--field-approval", type=Path, help="First-review record for a new field or group")
    review = cmds.add_parser("review-field", help="Validate a proposed placement without modifying the catalogue")
    review.add_argument("--plan", type=Path, required=True)
    find = cmds.add_parser("search")
    find.add_argument("--query", default="")
    find.add_argument("--kind", choices=(*KINDS, "field"), help="Local default: whole figures")
    find.add_argument("--scope", choices=("local", "shared"), help="Local leads or approved shared records")
    find.add_argument("--approved-only", action="store_true", help="Use approved shared files and issue a receipt")
    domain_catalog.add_options(find)
    find.add_argument("--collection", help="Exact source collection name from status")
    find.add_argument("--domain", help="Optional subject metadata filter")
    find.add_argument("--topic", help="Optional topic keyword filter")
    find.add_argument("--general", action="store_true", help="Only cross-domain figures and assets")
    find.add_argument("--family")
    find.add_argument("--limit", type=int, default=15)
    find.add_argument("--save", type=Path)
    args = ap.parse_args(argv)
    try:
        root = args.root.resolve() if args.root else home()
        if args.action == "init":
            if domain_catalog.available(root):
                raise ValueError("Do not initialize over an existing field catalogue")
            start(root)
        if args.action == "review-field":
            plan = json.loads(load(args.plan))
            if not isinstance(plan, dict) or plan.get("scope") != "shared":
                raise ValueError("Only ordinary shared tasks can review fields")
            release = domain_catalog.load(root, sys.modules[__name__])
            print(encode(domain_catalog.review_field(release, plan)))
            return
        if args.action == "search":
            configured = domain_catalog.available(root)
            shared = args.scope == "shared" or args.approved_only or any(
                (args.domain, args.topic, args.general, args.collection))
            if args.metadata_only and (shared or not configured):
                raise ValueError("--metadata-only requires a local catalogue and cannot issue a shared receipt")
            if args.scope == "local" and shared:
                raise ValueError("Local field search cannot use shared source filters")
            if configured and not shared:
                release = domain_catalog.load(root, sys.modules[__name__])
                data = release.search(args)
            else:
                if args.kind == "field" or args.state or args.series or args.pdf or args.scope == "local":
                    raise ValueError("Field lists, --state, --series and --pdf require the local domain catalogue")
                data = receipt(search(root, args.query, args.kind, args.domain, args.family, args.limit,
                                      topic=args.topic, general=args.general, collection=args.collection,
                                      field=args.field))
                if args.save:
                    check_receipt(data)
            if args.save:
                write_once(args.save, data)
            print(encode(data))
            return
        synced = False
        update = None
        if args.action in ("add", "resume") and domain_catalog.available(root):
            if __package__:
                from . import domain_update
            else:
                import domain_update
            update = domain_update.apply(root, sys.modules[__name__], getattr(args, "manifest", None),
                                         getattr(args, "field_approval", None))
            synced = True
        elif args.action == "add" and args.field_approval:
            raise ValueError("Field approval requires a configured field catalogue")
        elif args.action == "resume":
            raise ValueError("No domain catalogue to resume")
        with closing(connect(root, args.action == "add" and not synced)) as db:
            rules = policy(root, db)
            if args.action == "add" and not synced:
                entries = json.loads(load(args.manifest))
                if not isinstance(entries, list) or not entries:
                    raise ValueError("Supply a nonempty array")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    for item in entries:
                        register(root, db, rules, item, args.manifest.parent)
            rows = catalog(root, db)
            if args.action == "audit":
                if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("SQLite integrity error")
                check(root, rows, rules)
            extra, approved = {}, rows
            if domain_catalog.available(root):
                release = domain_catalog.load(root, sys.modules[__name__])
                approved = release.approved(rows)
                extra.update(local=release.status(), approved=summary(approved))
            if synced:
                extra["publication"] = update
            if args.action in {"export", "add"} and not synced:
                if domain_catalog.available(root) and release.stale:
                    raise ValueError("Resolve the stale catalogue before exporting shared files")
                if not domain_catalog.available(root):
                    paper_previews(root, approved)
                export(root, approved)
            print(encode(dict(root=str(root), counts=summary(rows), action=args.action,
                              references=collection_counts(library_rows(approved)),
                              assets=collection_counts(library_rows(approved, True)), **extra)))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
