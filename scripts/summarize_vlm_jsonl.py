"""Summarize VLM judge JSONL without mixing FigureBench and MatPlotBench scales.

Usage:
  python summarize_vlm_jsonl.py --inputs referenced.jsonl pairwise.jsonl --output summary.json

The summary reports per-benchmark referenced means and displayed-order
pairwise win/tie rates. It deliberately does not pool the 0--10 FigureBench
rubric with MatPlotBench's 0--100 score.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


def rows(paths: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in paths:
        for line in Path(raw).read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                out.append(json.loads(line))
    return out


def candidate_side(row: dict, references: set[tuple[str, str, str]]) -> str | None:
    """Resolve a displayed label only from declared roles or matching hashes."""
    declared = row.get("presentation", {}).get("candidate_display")
    matches = {declared} if declared in ("A", "B") else set()
    source = row.get("source_text_sha256")
    images = row.get("image_sha256", [])
    if source and len(images) == 2:
        a, b = images
        if (source, a, b) in references:
            matches.add("B")
        if (source, b, a) in references:
            matches.add("A")
    return matches.pop() if len(matches) == 1 else None


def pairwise_failures(items: list[dict], referenced: list[dict]) -> dict:
    references = {
        (row["source_text_sha256"], *row["image_sha256"])
        for row in referenced
        if row.get("source_text_sha256") and len(row.get("image_sha256", [])) == 2
        and row.get("presentation", {}).get("presentation") == "reference_first"
    }
    any_side, candidate = [], []
    for row in items:
        failures = row.get("result", {}).get("hard_failures")
        if isinstance(failures, list):  # legacy unassigned failures
            any_side.append(bool(failures))
            continue
        if not isinstance(failures, dict) or not all(
            isinstance(failures.get(side), list) for side in ("A", "B")
        ):
            continue
        any_side.append(bool(failures["A"] or failures["B"]))
        side = candidate_side(row, references)
        if side:
            candidate.append(bool(failures[side]))
    stats = {}
    for label, values in (("any", any_side), ("candidate", candidate)):
        stats[f"{label}_hard_failure_n"] = len(values)
        stats[f"{label}_hard_failure_count"] = sum(values)
        stats[f"{label}_hard_failure_rate"] = round(mean(values), 4) if values else None
    stats["hard_failure_rate"] = stats["any_hard_failure_rate"]
    return stats


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    ref: dict[str, list[dict[str, Any]]] = defaultdict(list)
    pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if record.get("status") != "success" or not isinstance(record.get("result"), dict):
            continue
        if record.get("mode") not in ("referenced", "pairwise"):
            continue
        bucket = ref if record.get("mode") == "referenced" else pair
        bucket[str(record.get("benchmark", "FigureBench"))].append(record)

    summary: dict[str, Any] = {"records_read": len(records), "referenced": {}, "pairwise": {}}
    for benchmark, items in sorted(ref.items()):
        results = [x.get("result", {}) for x in items]
        if benchmark.lower() == "matplotbench":
            scores = [float(x["score_0_100"]) for x in results if "score_0_100" in x]
            summary["referenced"][benchmark] = {
                "n": len(scores),
                "score_0_100_mean": round(mean(scores), 4) if scores else None,
                "score_0_100_values": scores,
                "hard_failure_rate": round(sum(bool(x.get("hard_failures")) for x in results) / max(1, len(results)), 4),
            }
            continue
        values = []
        dimension_values: dict[str, list[float]] = defaultdict(list)
        for result in results:
            if "overall" in result:
                values.append(float(result["overall"]))
            for dimension in ("visual_design", "communication", "content_fidelity"):
                block = result.get(dimension, {})
                for key, value in block.items():
                    if isinstance(value, (int, float)):
                        dimension_values[f"{dimension}.{key}"].append(float(value))
        summary["referenced"][benchmark] = {
            "n": len(values),
            "overall_mean_0_10": round(mean(values), 4) if values else None,
            "submetric_means_0_10": {key: round(mean(vals), 4) for key, vals in sorted(dimension_values.items())},
            "hard_failure_rate": round(sum(bool(x.get("hard_failures")) for x in results) / max(1, len(results)), 4),
        }

    for benchmark, items in sorted(pair.items()):
        results = [x.get("result", {}) for x in items]
        counts = {label: sum(x.get("winner") == label for x in results) for label in ("A", "B", "tie")}
        n = len(results)
        summary["pairwise"][benchmark] = {
            "n": n,
            "displayed_winner_counts": counts,
            "displayed_win_rates": {key: round(value / max(1, n), 4) for key, value in counts.items()},
            **pairwise_failures(items, ref.get(benchmark, [])),
        }

    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    summary = summarize(rows(args.inputs))
    with Path(args.output).open("x", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
