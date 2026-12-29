"""Build or query a private, read-only Zotero snapshot. Never modifies Zotero."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
try:
    from . import figure_library as lib
except ImportError:
    import figure_library as lib


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def location(data, key, path, base=None):
    if not path or not re.fullmatch("[A-Za-z0-9]+", key):
        return None
    if path.startswith("storage:"):
        folder = data / "storage" / key
        p = folder / path[8:]
    elif path.startswith("attachments:"):
        if not base:
            return None
        folder = base
        p = folder / path[12:]
    else:
        folder = None
        p = Path(path)
    if not p.is_absolute() or ".." in p.parts or p.suffix.lower() != ".pdf":
        return None
    if folder and not p.is_relative_to(folder):
        return None
    if os.name == "nt":
        import ctypes
        if p.drive.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor)) != 3:
            return None
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(p))
        if attrs == -1 or attrs & (0x1000 | 0x40000 | 0x400000):
            return None
    try:
        p = p.resolve(strict=True)
        if folder and not p.is_relative_to(folder.resolve()):
            return None
        return p if p.is_file() else None
    except (OSError, RuntimeError):
        return None


def pdf_hash(path):
    try:
        with path.open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                return None
            stream.seek(0)
            h = hashlib.sha256()
            last = b""
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
                last = (last + chunk[-4096:])[-4096:]
            return h.hexdigest() if b"%%EOF" in last else None
    except OSError:
        return None


def read_sql(db):
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("BEGIN")
    folders = [dict(id=i, parent=p, name=n) for i,p,n in db.execute("""
        SELECT collectionID, parentCollectionID, collectionName FROM collections JOIN libraries USING(libraryID)
        WHERE type='user' AND collectionID NOT IN (SELECT collectionID FROM deletedCollections)
        ORDER BY collectionName""")]
    valid = {f["id"] for f in folders}
    rows = {}
    for i,k,t in db.execute("""
        SELECT itemID,key,typeName FROM items JOIN libraries USING(libraryID) JOIN itemTypes USING(itemTypeID)
        WHERE type='user' AND typeName NOT IN ('note','annotation')
        AND itemID NOT IN (SELECT itemID FROM deletedItems)"""):
        rows[i] = dict(key=k,type=t,folders=[],tags=[],authors=[],pdfs=[],attached=0)
    for i,f in db.execute("SELECT itemID,collectionID FROM collectionItems"):
        if i in rows and f in valid:
            rows[i]["folders"].append(f)
    for i,k,v in db.execute("""
        SELECT d.itemID, fieldName, value FROM itemData d JOIN fields USING(fieldID)
        JOIN itemDataValues USING(valueID) WHERE fieldName IN
        ('title','date','DOI','publicationTitle','proceedingsTitle','url')"""):
        if i in rows:
            rows[i][k] = clean(v)
    for i,a,b in db.execute("""
        SELECT itemID,firstName,lastName FROM itemCreators JOIN creators USING(creatorID) ORDER BY orderIndex"""):
        if i in rows:
            rows[i]["authors"].append(clean(f"{a or ''} {b or ''}"))
    for i,t in db.execute("SELECT itemID,name FROM itemTags JOIN tags USING(tagID)"):
        if i in rows:
            rows[i]["tags"].append(clean(t))
    pdf = list(db.execute("""SELECT itemID,parentItemID,path FROM itemAttachments
         WHERE contentType='application/pdf' OR lower(path) LIKE '%.pdf'"""))
    return folders,rows,pdf


def suspect_title(title, venue):
    """Flag a Markdown-formatted journal name in the title field, never rewrite it."""
    match = re.match(r"^\*([^*]+)\*", title)
    return bool(match and venue and lib.normalized(match[1]) == lib.normalized(venue))


def build(data, rules, base=None):
    database = data / "zotero.sqlite"
    if not database.is_file():
        raise ValueError("Select the active Zotero data directory")
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True,timeout=5)) as db:
        folders,rows,attachments = read_sql(db)
    files = defaultdict(list)
    for i,p,path in attachments:
        if i not in rows or (p is not None and p not in rows):
            continue
        if p is None:
            p = i
            rows[p]["type"] = "standalonePDF"
        files[p].append((rows[i]["key"],path))
    stats = Counter()
    items = []
    folder_names = {f["id"]:f["name"] for f in folders}
    parents = {f["id"]:f["parent"] for f in folders}
    def ancestry(ids):
        seen = set()
        for node in ids:
            while node in parents and node not in seen:
                seen.add(node)
                node = parents[node]
        return [folder_names[n] for n in seen]
    blocked = set()
    file_counts = Counter()
    for i,x in rows.items():
        if x["type"] == "attachment":
            continue
        x["missingTitle"] = not x.get("title")
        x["title"] = x.get("title") or "待补题名 · " + x["key"]
        x["doi"] = re.sub(r"^https?://(?:dx\.)?doi\.org/","",x.pop("DOI",""),flags=re.I)
        date = re.search(r"\b(?:1[5-9]|20)\d\d\b",x.pop("date",""))
        x["year"] = date[0] if date else ""
        x["venue"] = x.pop("publicationTitle","") or x.get("proceedingsTitle","")
        x.pop("proceedingsTitle",None)
        x["suspectTitle"] = suspect_title(x["title"], x["venue"])
        x["authors"] = ", ".join(x["authors"])
        source = x.pop("url","")+" "+x["doi"]
        fields = " ".join(ancestry(x["folders"])+[x["title"],source])
        try:
            lib.guard(rules,database,"",x["title"],source)
            if re.search(r"(?:scidiag[- ]?bench|figurebench|matplotbench|测试集|留出集|评测答案|ground.truth|holdout)",fields,re.I):
                raise ValueError("Excluded records")
        except ValueError:
            blocked.add(i)
            continue
        x["attached"] = len(files[i])
        seen = set()
        x['unavailable'] = 0
        x['unverified'] = 0
        for key,raw in files[i]:
            p = location(data,key,raw,base)
            if not p:
                stats["unavailablePaths"]+=1
                x["unavailable"]+=1
                continue
            try:
                lib.guard(rules,p,"",x["title"],source)
                digest = pdf_hash(p)
                if not digest:
                    stats["unverifiedPDFs"]+=1
                    x["unverified"]+=1
                    continue
                lib.guard(rules,p,digest,x["title"],source)
            except ValueError:
                blocked.add(i)
                break
            file_counts[digest]+=1
            if digest in seen:
                stats["duplicateAttachments"]+=1
                continue
            seen.add(digest)
            x["pdfs"].append(p.as_uri())
        if i not in blocked:
            items.append(x)
    counts = Counter(x["doi"].casefold() for x in items if x["doi"] and re.fullmatch(r"10\.\d{4,9}/\S+",x["doi"]))
    for x in items:
        x["doiCopies"] = counts[x["doi"].casefold()]
        x["duplicateDOI"] = x["doiCopies"] > 1
    stats.update(duplicateDOIGroups=sum(n>1 for n in counts.values()),
                 duplicateDOIItems=sum(n for n in counts.values() if n>1),
                 uniquePDFs=len(file_counts),
                 records=sum(x["type"]!="standalonePDF" for x in items),
                 recordsWithPDF=sum(x["type"]!="standalonePDF" and bool(x["pdfs"]) for x in items))
    items.sort(key=lambda x:(x["missingTitle"],not x["pdfs"],-int(x["year"] or 0),x["title"]))
    stats.update(items=len(items),folders=len(folders),excluded=len(blocked),
                 suspectTitles=sum(x["suspectTitle"] for x in items),
                 localPDFs=sum(len(x["pdfs"]) for x in items),
                 withPDF=sum(bool(x["pdfs"]) for x in items),
                 missingTitle=sum(x["missingTitle"] for x in items),
                 standalone=sum(x["type"]=="standalonePDF" for x in items),
                 multipleFolders=sum(len(x["folders"])>1 for x in items),
                 unfiled=sum(not x["folders"] for x in items))
    return dict(generated=datetime.now().isoformat(sep=" ",timespec="seconds"),policy=lib.stamp(rules),
                folders=folders,items=items,counts=dict(stats))


def search(data,query="",folder="",pdf=False):
    selected = set()
    if folder:
        selected={f["id"] for f in data["folders"] if str(f["id"])==folder or f["name"]==folder}
        if len(selected)!=1:
            raise ValueError("Specify a unique folder name or folder ID")
        while True:
            before=len(selected)
            selected.update(f["id"] for f in data["folders"] if f["parent"] in selected)
            if len(selected)==before:
                break
    tokens = query.casefold().split()
    output=[]
    for x in data["items"]:
        if (pdf and not x["pdfs"]) or (folder and selected.isdisjoint(x["folders"])):
            continue
        hay = " ".join([x["title"],x["venue"],x["authors"],x["year"],x["doi"],*x["tags"]]).casefold()
        if all(t in hay for t in tokens):
            output.append(x)
    return output


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action",choices=["refresh","status","search","folders"])
    ap.add_argument("--data",type=Path,default=Path.home()/"Zotero")
    ap.add_argument("--base",type=Path,help="Optional linked attachment base directory")
    ap.add_argument("--query",default="")
    ap.add_argument("--folder",default="")
    ap.add_argument("--pdf",action="store_true")
    ap.add_argument("--limit",type=int,default=12)
    a=ap.parse_args()
    root=lib.home()
    out=root/"zotero-index.json"
    with closing(lib.connect(root)) as db:
        rules=lib.policy(root,db)
    if a.action=="refresh":
        data=build(a.data,rules,a.base)
        template=Path(__file__).resolve().parents[1]/"references/zotero.html"
        text=lib.load(template)
        if text.count("__ZOTERO__")!=1:
            raise ValueError("Invalid Zotero view template")
        payload=lib.encode(data)
        page=text.replace("__ZOTERO__",payload.replace("<",r"\u003c"))
        if out.exists() or (root/"zotero.html").exists():
            archive=root/"versions"/"zotero"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            archive.mkdir(parents=True,exist_ok=False)
            for old in (out,root/"zotero.html"):
                if old.exists():
                    (archive/old.name).write_bytes(old.read_bytes())
        out.write_text(payload,encoding="utf-8")
        (root/"zotero.html").write_text(page,encoding="utf-8")
    else:
        data=json.loads(lib.load(out))
        if data["policy"]!=lib.stamp(rules):
            raise ValueError("Refresh the local Zotero snapshot before searching")
    if a.action=="search":
        if not (a.query.strip() or a.folder or a.pdf) or not 1<=a.limit<=500:
            ap.error("Specify query, folder or pdf and a limit from 1 to 500")
        results=search(data,a.query,a.folder,a.pdf)
        print(lib.encode(dict(source="zotero-local",generated=data["generated"],matched=len(results),hits=results[:a.limit])))
    elif a.action=="folders":
        print(lib.encode(data["folders"]))
    else:
        print(lib.encode(dict(generated=data["generated"],**data["counts"])))


if __name__=="__main__":
    main()
