"""Build a local figure-reference corpus from a directory of research PDFs.

The script only creates new files. It extracts candidate pages whose text contains
Figure/Fig. captions, optionally includes Table pages, renders low-resolution page
images, and writes a manifest and contact sheet for human screening.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import fitz
from PIL import Image, ImageDraw

FIGURE_RE = re.compile(r"\b(?:figure|fig\.?)\s*\d+[a-z]?", re.IGNORECASE)
TABLE_RE = re.compile(r"\btable\s*\d+[a-z]?", re.IGNORECASE)


def clean_snippet(text: str, limit: int = 260) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_contact_sheet(entries: list[dict], output: Path, columns: int = 4) -> None:
    if not entries:
        return
    thumb_w, thumb_h = 360, 250
    label_h = 34
    rows = (len(entries) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_w, rows * (thumb_h + label_h)), "white")
    draw = ImageDraw.Draw(sheet)
    for index, item in enumerate(entries):
        image = Image.open(item["rendered_page"]).convert("RGB")
        image.thumbnail((thumb_w - 16, thumb_h - 16))
        x = (index % columns) * thumb_w + (thumb_w - image.width) // 2
        y = (index // columns) * (thumb_h + label_h) + (thumb_h - image.height) // 2
        sheet.paste(image, (x, y))
        label = f'{item["paper_id"]} · p.{item["pdf_page"]} · {item["candidate_type"]}'
        draw.text(((index % columns) * thumb_w + 8, (index // columns) * (thumb_h + label_h) + thumb_h + 6), label, fill="#123B66")
    sheet.save(output, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-pages-per-pdf", type=int, default=3)
    parser.add_argument("--dpi", type=int, default=110)
    parser.add_argument("--contact-sheet", type=int, default=80)
    parser.add_argument("--include-tables", action="store_true", help="Also index pages with Table captions")
    args = parser.parse_args()

    pdf_root = args.pdf_root.resolve()
    output = args.output.resolve()
    pages_dir = output / "candidate_pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    entries: list[dict] = []
    pdf_paths = sorted(pdf_root.glob("*.pdf"))
    for pdf_path in pdf_paths:
        paper_id = pdf_path.stem.split("_")[0]
        selected = 0
        with fitz.open(pdf_path) as document:
            for page_index, page in enumerate(document):
                text = page.get_text("text")
                figure_matches = sorted(set(m.group(0) for m in FIGURE_RE.finditer(text)))
                table_matches = sorted(set(m.group(0) for m in TABLE_RE.finditer(text))) if args.include_tables else []
                matches = figure_matches + table_matches
                if not matches or selected >= args.max_pages_per_pdf:
                    continue
                candidate_type = "figure" if figure_matches else "table"
                rendered_name = f"{paper_id}_p{page_index + 1:03d}_{candidate_type}.png"
                rendered_path = pages_dir / rendered_name
                scale = args.dpi / 72
                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                pixmap.save(rendered_path)
                entries.append(
                    {
                        "paper_id": paper_id,
                        "candidate_type": candidate_type,
                        "source_pdf": str(pdf_path),
                        "pdf_page": page_index + 1,
                        "matched_terms": matches,
                        "snippet": clean_snippet(text),
                        "rendered_page": str(rendered_path),
                        "sha256": sha256(rendered_path),
                        "width": pixmap.width,
                        "height": pixmap.height,
                    }
                )
                selected += 1

    manifest = {
        "pdf_root": str(pdf_root),
        "candidate_count": len(entries),
        "max_pages_per_pdf": args.max_pages_per_pdf,
        "dpi": args.dpi,
        "include_tables": args.include_tables,
        "entries": entries,
    }
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "figure_corpus_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if entries:
        make_contact_sheet(entries[: args.contact_sheet], output / "figure_corpus_contact_sheet.png")
    print(f"Indexed {len(entries)} candidate pages from {len(pdf_paths)} PDFs")
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
