"""Trace required drawing instructions to local text. No network or image requests."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def text(value):
    return isinstance(value, str) and bool(value.strip())


def lines(s):
    return s.replace("\r\n", "\n").replace("\r", "\n")


def find_at(source, quote, line=None):
    if line is None:
        pos = source.find(quote)
        return source.count("\n", 0, pos) + 1 if pos >= 0 else None
    if type(line) is not int or line < 1:
        return None
    chunks = source.split("\n")
    if line > len(chunks):
        return None
    start = sum(len(t) + 1 for t in chunks[:line - 1])
    pos = source.find(quote, start)
    return line if start <= pos <= start + len(chunks[line - 1]) else None


def token_match(s, value):
    # Reject a number or label embedded in a larger alphanumeric token.
    prefix = r"(?<![a-zA-Z0-9])" if re.match(r"[a-zA-Z0-9]", value) else ""
    suffix = r"(?![a-zA-Z0-9])" if re.search(r"[a-zA-Z0-9]$", value) else ""
    return re.search(prefix + re.escape(value) + suffix, s)


def inspect(ledger_path, prompt, guard=None):
    path = Path(ledger_path)
    raw = path.read_bytes()
    ledger = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(ledger, dict) or not all(text(ledger.get(k)) for k in ("family", "question")):
        raise ValueError("Specify family and question in content_ledger")
    sources, items = ledger.get("sources"), ledger.get("items")
    if not isinstance(sources, dict) or not sources or not isinstance(items, list) or not items:
        raise ValueError("Specify non-empty sources and items in content_ledger")
    prompt = lines(prompt)
    if not text(prompt):
        raise ValueError("Empty prompt")
    texts, hashes, issues, rows, seen = {}, {}, [], [], set()
    for name, src in sources.items():
        if not text(name) or not isinstance(src, dict) or not text(src.get("path")):
            raise ValueError("Each source needs a name and path")
        rel = Path(src["path"])
        if not all(isinstance(src.get(k, ""), str) for k in ("locator", "title")):
            raise ValueError(f"{name}: locator and title must be text")
        if rel.anchor:
            raise ValueError(f"{name}: use a relative path to local source text")
        file = (path.parent / rel).resolve()
        if not file.is_file():
            raise ValueError(f"{name}: source missing")
        data = file.read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        if guard:
            guard(file, hashes[name], src)
        if hashes[name] != src.get("sha256"):
            issues.append(f"{name}: source SHA256 mismatch")
        source = lines(data.decode("utf-8-sig"))
        if not text(source) or "\0" in source or source.strip() == prompt.strip() or file == path.resolve():
            raise ValueError(f"{name}: provide independent UTF-8 source text")
        texts[name] = source

    for item in items:
        if not isinstance(item, dict) or not text(item.get("id")):
            raise ValueError("Each item needs an id")
        key = item["id"].strip()
        if key in seen:
            raise ValueError(f"Duplicate content id: {key}")
        seen.add(key)
        level, status = item.get("level"), item.get("status")
        if level not in ("exact", "meaning", "optional", "design"):
            raise ValueError(f"{key}: unknown level")
        allowed = ("choice",) if level == "design" else ("verified", "derived", "needs_review", "missing")
        if status not in allowed:
            raise ValueError(f"{key}: incompatible status")
        if not text(item.get("instruction")) or not text(item.get("reason")):
            raise ValueError(f"{key}: provide instruction and reason")
        instruction = lines(item["instruction"])
        required = level in ("exact", "meaning")
        compact = "prompt_span" in item
        if compact and (not required or not text(item["prompt_span"])):
            raise ValueError(f"{key}: prompt_span needs non-empty text on an exact or meaning item")
        if (compact or "readback" in item) and not text(item.get("readback")):
            raise ValueError(f"{key}: provide non-empty readback text for checking the finished figure")
        field = "prompt_span" if compact else "instruction"
        span = lines(item[field])
        if required:
            match = token_match(prompt, span)
            line = prompt.count("\n", 0, match.start()) + 1 if match else None
            if line is None:
                issues.append(f"{key}: required {field} absent or changed")
        else:
            line = find_at(prompt, instruction)
        refs = item.get("evidence", [])
        if not isinstance(refs, list):
            raise ValueError(f"{key}: evidence must be an array")
        resolved = status in ("verified", "derived")
        if resolved and not refs:
            issues.append(f"{key}: missing evidence")
        if required and not resolved:
            issues.append(f"{key}: unresolved requirement")
        if status == "derived" and not text(item.get("derivation")):
            issues.append(f"{key}: missing derivation")
        hits, quotes = [], []
        for ref in refs:
            if not isinstance(ref, dict) or not text(ref.get("source")) or not text(ref.get("quote")):
                raise ValueError(f"{key}: specify source and quote")
            name, quote = ref["source"], lines(ref["quote"])
            at = find_at(texts.get(name, ""), quote, ref.get("line"))
            if not at:
                issues.append(f"{key}: quote not found at source {name}")
            else:
                quotes.append(quote)
                hits.append(dict(source=name, line=at))
        if level == "exact" and resolved:
            if not text(item.get("value")):
                issues.append(f"{key}: missing exact value")
            else:
                value = lines(item["value"])
                if not token_match(instruction, value):
                    issues.append(f"{key}: exact value missing from instruction")
                if compact and not token_match(span, value):
                    issues.append(f"{key}: exact value missing from prompt_span")
                    line = None
                if status == "verified" and not any(token_match(q, value) for q in quotes):
                    issues.append(f"{key}: exact value missing from quoted evidence")
        rows.append(dict(id=key, level=level, status=status, required=required,
                         prompt_line=line, evidence_lines=hits))
    required_rows = [r for r in rows if r["required"]]
    if not required_rows:
        issues.append("No required content")
    report = dict(ok=not issues, issues=issues, ledger_sha256=hashlib.sha256(raw).hexdigest(),
                  source_sha256=hashes, items=rows, total=len(required_rows),
                  covered=sum(r["prompt_line"] is not None for r in required_rows))
    return ledger, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--report", type=Path, help="Fresh local JSON file")
    args = parser.parse_args()
    try:
        raw = args.prompt.read_bytes()
        _, report = inspect(args.ledger, raw.decode("utf-8-sig"))
        report["prompt_sha256"] = hashlib.sha256(raw).hexdigest()
    except (ValueError, OSError) as exc:
        report = dict(ok=False, issues=[str(exc)])
    result = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        try:
            with args.report.open("x", encoding="utf-8") as stream:
                stream.write(result + "\n")
        except OSError as exc:
            parser.error(str(exc))
    print(result)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
