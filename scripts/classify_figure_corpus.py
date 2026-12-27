"""Tag a figure-corpus manifest by diagram type for screening.

Tags are rule-based triage. They are not evidence that a page is a usable figure.
The output keeps manual_type and manual_notes empty so a reviewer can correct the
triage without losing the original manifest.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

RULES = {
    "framework": [r"overview", r"framework", r"architecture", r"system", r"pipeline", r"workflow"],
    "method_pipeline": [r"method", r"training", r"algorithm", r"procedure", r"process"],
    "trajectory_process": [r"trajectory", r"rollout", r"step", r"transition", r"state", r"action", r"environment"],
    "rubric_evaluation": [r"rubric", r"criteria", r"judge", r"reward", r"credit", r"evidence", r"checklist", r"evaluation"],
    "comparison_ablation": [r"comparison", r"baseline", r"ablation", r"versus", r"\bvs\b", r"benchmark"],
    "quantitative_statistics": [r"accuracy", r"performance", r"result", r"plot", r"bar chart", r"line chart", r"auc", r"\b\d+%"],
    "matrix_scorecard": [r"matrix", r"heatmap", r"scorecard", r"table", r"confusion", r"grid"],
    "qualitative_examples": [r"example", r"case study", r"dialogue", r"sample", r"demonstration"],
}


def tag_text(text: str) -> list[str]:
    lowered = text.lower()
    tags = [name for name, patterns in RULES.items() if any(re.search(pattern, lowered) for pattern in patterns)]
    return tags or ["unknown_review"]


def contact_sheet(entries: list[dict], output: Path, title: str) -> None:
    if not entries:
        return
    thumb_w, thumb_h, label_h = 360, 250, 34
    columns = 4
    rows = (len(entries) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_w, rows * (thumb_h + label_h)), "white")
    draw = ImageDraw.Draw(sheet)
    for index, item in enumerate(entries):
        image = Image.open(item["rendered_page"]).convert("RGB")
        image.thumbnail((thumb_w - 16, thumb_h - 16))
        x = (index % columns) * thumb_w + (thumb_w - image.width) // 2
        y = (index // columns) * (thumb_h + label_h) + (thumb_h - image.height) // 2
        sheet.paste(image, (x, y))
        label = f'{item["paper_id"]} · p.{item["pdf_page"]}'
        draw.text(((index % columns) * thumb_w + 8, (index // columns) * (thumb_h + label_h) + thumb_h + 6), label, fill="#123B66")
    sheet.save(output, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.manifest.read_text(encoding="utf-8"))
    entries = payload.get("entries", [])
    groups: dict[str, list[dict]] = defaultdict(list)
    for item in entries:
        text = " ".join([item.get("snippet", ""), " ".join(item.get("matched_terms", []))])
        tags = tag_text(text)
        item["auto_tags"] = tags
        item["manual_type"] = ""
        item["manual_notes"] = ""
        item["screen_status"] = "needs_manual_review"
        for tag in tags:
            groups[tag].append(item)

    args.output.mkdir(parents=True, exist_ok=True)
    typed_manifest = args.output / "figure_corpus_typed_manifest.json"
    typed_manifest.write_text(json.dumps({**payload, "classification": "rule-based triage", "entries": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Figure type index", "", "This index is rule-based triage. Confirm each page against the actual figure and caption before using it as a reference.", ""]
    for tag in sorted(groups):
        bucket = groups[tag]
        lines += [f"## {tag} · {len(bucket)} candidates", "", "| paper | PDF page | source page | manual type | notes |", "|---|---:|---|---|---|"]
        for item in bucket:
            lines.append(f'| {item["paper_id"]} | {item["pdf_page"]} | `{item["rendered_page"]}` |  |  |')
        lines.append("")
        contact_sheet(bucket, args.output / f"{tag}_contact_sheet.png", tag)
    (args.output / "figure_type_index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Tagged {len(entries)} pages into {len(groups)} provisional categories")
    print(typed_manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
