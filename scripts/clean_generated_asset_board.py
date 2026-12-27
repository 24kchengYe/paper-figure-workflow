"""Split a generated transparent icon board into reusable single-icon PNGs.

The helper keeps the source board intact. It removes low-alpha glow pixels,
uses an explicit grid box list for a 4x3 board, and adds a small transparent
margin after tight cropping. The explicit boxes are intentional because long
icons such as evidence chains and trajectory strips can cross grid cells.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image

DEFAULT_LABELS = [
    "policy_model",
    "agent_robot",
    "environment_globe",
    "document",
    "document_ensemble",
    "verifier_shield",
    "rubric_judge",
    "evidence_chain",
    "trajectory_strip",
    "checklist",
    "evaluation_scorecard",
    "update_loop",
]

DEFAULT_BOXES = [
    (69, 63, 359, 319),
    (455, 34, 696, 329),
    (817, 56, 1088, 329),
    (1229, 58, 1445, 320),
    (79, 389, 341, 657),
    (452, 381, 695, 658),
    (776, 392, 1069, 651),
    (1109, 444, 1512, 574),
    (30, 814, 417, 887),
    (467, 706, 698, 988),
    (807, 722, 1094, 969),
    (1183, 713, 1456, 987),
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_board(source: Path, output: Path, threshold: int = 128, pad: int = 24, margin: int = 12) -> Path:
    image = Image.open(source).convert("RGBA")
    alpha = image.getchannel("A").point(lambda value: value if value >= threshold else 0)
    image.putalpha(alpha)
    output.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    for index, (label, box) in enumerate(zip(DEFAULT_LABELS, DEFAULT_BOXES), start=1):
        x0, y0, x1, y1 = box
        x0 = max(0, x0 - pad)
        y0 = max(0, y0 - pad)
        x1 = min(image.width, x1 + pad)
        y1 = min(image.height, y1 + pad)
        crop = image.crop((x0, y0, x1, y1))
        bbox = crop.getchannel("A").getbbox()
        if bbox:
            bx0, by0, bx1, by1 = bbox
            crop = crop.crop(
                (
                    max(0, bx0 - margin),
                    max(0, by0 - margin),
                    min(crop.width, bx1 + margin),
                    min(crop.height, by1 + margin),
                )
            )
        path = output / f"{index:02d}_{label}.png"
        crop.save(path, optimize=True)
        entries.append(
            {
                "id": f"G{index:02d}",
                "label": label,
                "path": str(path),
                "size": list(crop.size),
                "sha256": sha256(path),
                "source_board": str(source),
                "alpha_cleaning": f"set alpha<{threshold} to 0; tight crop with {margin}px transparent margin",
            }
        )
    manifest_path = output / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "version": "cleaned_v2",
                "source_board": str(source),
                "threshold": threshold,
                "entries": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=int, default=128)
    args = parser.parse_args()
    manifest = clean_board(args.source.resolve(), args.output.resolve(), threshold=args.threshold)
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
