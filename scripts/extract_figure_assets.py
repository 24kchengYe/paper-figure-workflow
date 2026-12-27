"""Extract original figure assets from local papers without treating full pages as assets.

Priority order in the output is explicit:

1. ``arxiv_source`` contains figure files recovered from the paper's arXiv source
   bundle when ``--download-source`` is enabled.
2. ``pdf_embedded`` contains raster image objects extracted from the PDF itself.
3. ``page_crops`` is intentionally not created here. A crop is a later fallback
   after a human selects a candidate page and records a crop rectangle.

The script only creates new files. It never deletes or alters PDFs, source bundles,
or existing corpus files.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Iterable

import fitz
import requests

FIGURE_RE = re.compile(r"\b(?:figure|fig\.)\s*\d+[a-z]?", re.IGNORECASE)
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "svg", "pdf", "eps", "ps"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_relative_name(name: str) -> Path | None:
    """Return a safe relative path or None for a path traversal attempt."""
    clean = PurePosixPath(name.replace("\\", "/"))
    if clean.is_absolute() or ".." in clean.parts:
        return None
    return Path(*clean.parts)


def paper_id_and_arxiv_id(pdf_path: Path) -> tuple[str, str | None]:
    paper_id = pdf_path.stem.split("_")[0]
    match = re.search(r"_(\d{4}\.\d{4,5}(?:v\d+)?)$", pdf_path.stem)
    return paper_id, match.group(1) if match else None


def write_bytes_deduplicated(root: Path, data: bytes, suffix: str, stem: str) -> tuple[Path, str]:
    digest = sha256_bytes(data)
    ext = suffix.lower().lstrip(".") or "bin"
    path = root / f"{stem}_{digest[:12]}.{ext}"
    if not path.exists():
        path.write_bytes(data)
    return path, digest


def extract_pdf_embedded(pdf_path: Path, output_root: Path) -> list[dict]:
    paper_id, _ = paper_id_and_arxiv_id(pdf_path)
    output_dir = output_root / paper_id / "pdf_embedded"
    output_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    seen_xref: set[tuple[int, str]] = set()
    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            caption_text = page.get_text("text")
            is_caption_page = bool(FIGURE_RE.search(caption_text))
            for image_index, image_info in enumerate(page.get_images(full=True), start=1):
                xref = int(image_info[0])
                try:
                    image = document.extract_image(xref)
                except Exception:
                    continue
                if not image or not image.get("image"):
                    continue
                width = int(image.get("width", 0))
                height = int(image.get("height", 0))
                # Tiny logos, bullets, and font fragments are not useful figure assets.
                if width < 120 or height < 80:
                    continue
                ext = image.get("ext", "bin")
                data = image["image"]
                dedupe_key = (xref, sha256_bytes(data))
                if dedupe_key in seen_xref:
                    continue
                seen_xref.add(dedupe_key)
                path, digest = write_bytes_deduplicated(
                    output_dir,
                    data,
                    ext,
                    f"{paper_id}_p{page_index + 1:03d}_img{image_index:02d}",
                )
                entries.append(
                    {
                        "paper_id": paper_id,
                        "source_type": "pdf_embedded",
                        "source_pdf": str(pdf_path),
                        "pdf_page": page_index + 1,
                        "pdf_xref": xref,
                        "caption_page": is_caption_page,
                        "width": width,
                        "height": height,
                        "format": ext,
                        "path": str(path),
                        "sha256": digest,
                    }
                )
    return entries


def iter_source_members(data: bytes) -> Iterable[tuple[str, bytes]]:
    """Yield safe file members from tar, zip, or a single source file."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                rel = safe_relative_name(info.filename)
                if rel:
                    yield rel.as_posix(), archive.read(info)
        return
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
            for info in archive.getmembers():
                if not info.isfile():
                    continue
                rel = safe_relative_name(info.name)
                if not rel:
                    continue
                handle = archive.extractfile(info)
                if handle:
                    yield rel.as_posix(), handle.read()
        return
    except tarfile.TarError:
        # A source can occasionally be a single TeX file rather than an archive.
        yield "source.tex", data


def extract_arxiv_source(pdf_path: Path, output_root: Path, timeout: int = 60) -> list[dict]:
    paper_id, arxiv_id = paper_id_and_arxiv_id(pdf_path)
    if not arxiv_id:
        return []
    response = requests.get(f"https://export.arxiv.org/e-print/{arxiv_id}", timeout=timeout)
    response.raise_for_status()
    source_dir = output_root / paper_id / "arxiv_source"
    source_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    for member_name, member_data in iter_source_members(response.content):
        rel = Path(member_name)
        ext = rel.suffix.lower().lstrip(".")
        if ext not in IMAGE_EXTENSIONS:
            continue
        target = source_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = sha256_bytes(member_data)
        if not target.exists():
            target.write_bytes(member_data)
        entries.append(
            {
                "paper_id": paper_id,
                "source_type": "arxiv_source",
                "arxiv_id": arxiv_id,
                "path": str(target),
                "relative_source_path": member_name,
                "format": ext,
                "bytes": len(member_data),
                "sha256": digest,
            }
        )
    return entries


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--download-source", action="store_true", help="Download arXiv e-print source bundles")
    parser.add_argument("--max-papers", type=int, default=0, help="Process only the first N PDFs, 0 means all")
    args = parser.parse_args()

    pdf_paths = sorted(args.pdf_root.resolve().glob("*.pdf"))
    if args.max_papers:
        pdf_paths = pdf_paths[: args.max_papers]
    args.output.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    errors: list[dict] = []
    for pdf_path in pdf_paths:
        try:
            entries.extend(extract_pdf_embedded(pdf_path, args.output))
            if args.download_source:
                try:
                    entries.extend(extract_arxiv_source(pdf_path, args.output))
                except Exception as exc:
                    errors.append({"paper": pdf_path.name, "stage": "arxiv_source", "error": repr(exc)})
        except Exception as exc:
            errors.append({"paper": pdf_path.name, "stage": "pdf_embedded", "error": repr(exc)})
    manifest = {
        "pdf_root": str(args.pdf_root.resolve()),
        "output_root": str(args.output.resolve()),
        "paper_count": len(pdf_paths),
        "asset_count": len(entries),
        "errors": errors,
        "priority": ["arxiv_source", "pdf_embedded", "page_crop_fallback"],
        "entries": entries,
    }
    manifest_path = args.output / "original_figure_assets_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted {len(entries)} original candidates from {len(pdf_paths)} PDFs")
    print(f"Errors: {len(errors)}")
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
