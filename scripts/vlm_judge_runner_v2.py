"""Safe VLM judge runner for referenced scoring and blind pairwise audits.

The input is JSONL.  A referenced row requires ``mode=referenced``,
``task_id``, ``source_text_path``, ``reference_image_path`` and
``candidate_image_path``.  A pairwise row requires ``mode=pairwise``,
``task_id``, ``source_text_path``, ``image_a_path`` and ``image_b_path``.

The runner never writes API keys, image base64, or full prompts.  It records
SHA-256 hashes, image presentation order, response JSON, usage metadata and
retry history.  Pairwise presentation order is randomized from a recorded
seed, so the mapping can be audited without exposing method names to the VLM.

This file is deliberately a runner, rather than a benchmark implementation.
Official benchmark claims require using the benchmark's own split and scorer.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import mimetypes
import re
import time
from pathlib import Path
from typing import Any

from openai import APIConnectionError, APITimeoutError, OpenAI, RateLimitError


TRANSIENT_STATUS = {408, 409, 429, 500, 502, 503, 504}
SECRET_RE = re.compile(r"sk-[A-Za-z0-9_-]{12,}")


def load_env(path: Path) -> None:
    """Load only key/value pairs from a private env file into the process."""
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def image_data_url(path: Path) -> str:
    # The gateway accepts data URLs more reliably than local file URLs.
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def scrub(value: Any) -> Any:
    """Remove accidental secret-like strings from exception text/JSON."""
    if isinstance(value, str):
        return SECRET_RE.sub("[REDACTED]", value)
    if isinstance(value, list):
        return [scrub(x) for x in value]
    if isinstance(value, dict):
        return {str(k): scrub(v) for k, v in value.items()}
    return value


def parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I | re.S)
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("VLM response must be a JSON object")
    return value


def referenced_prompt(source: str) -> str:
    return (
        "You are a strict scientific-figure evaluator. The first image is the "
        "ground-truth/reference and the second is the candidate. Treat the source "
        "text as the authority for scientific meaning. Do not reward polish when "
        "content or topology is wrong. Score 0-10 for each submetric and return "
        "JSON only. Overall is the mean of the eight submetrics. Mark invented "
        "formulas, labels, numbers, or arrows as hard failures.\n\n"
        f"SOURCE TEXT:\n{source}\n\n"
        'Return exactly {"visual_design":{"aesthetic_quality":number,'
        '"visual_expressiveness":number,"professional_polish":number},'
        '"communication":{"clarity":number,"logical_flow":number},'
        '"content_fidelity":{"accuracy":number,"completeness":number,'
        '"appropriateness":number},"overall":number,'
        '"hard_failures":[string],"reason":string}'
    )


def pairwise_prompt(source: str) -> str:
    return (
        "You are a blind pairwise scientific-figure evaluator. Image A and image "
        "B are randomized and have no method names. Use the source text as the "
        "authority. Return JSON only. Compare aesthetic quality, clarity, "
        "information sophistication, accuracy, completeness, and appropriateness. "
        "Choose the better figure or tie.\n\n"
        f"SOURCE TEXT:\n{source}\n\n"
        'Return exactly {"winner":"A|B|tie","criteria":{'
        '"aesthetic_quality":"A|B|tie","clarity":"A|B|tie",'
        '"information_sophistication":"A|B|tie","accuracy":"A|B|tie",'
        '"completeness":"A|B|tie","appropriateness":"A|B|tie"},'
        '"hard_failures":{"A":[string],"B":[string]},"reason":string}'
    )


def matplotbench_prompt(source: str) -> str:
    return (
        "You are evaluating a scientific plot against its ground-truth plot using "
        "the MatPlotBench-style protocol. The first image is the ground truth and "
        "the second image is the candidate. Use the source instruction as the "
        "authority. Judge data values, chart type, axes, labels, legend, colors, "
        "layout and visible rendering. Return JSON only. Give one 0-100 score, "
        "where 100 is an indistinguishable faithful reproduction. Do not reward "
        "aesthetic polish when data or axes are wrong.\n\n"
        f"SOURCE INSTRUCTION:\n{source}\n\n"
        'Return exactly {"score_0_100":number,"hard_failures":[string],'
        '"reason":string}'
    )


def response_status(exc: Exception) -> tuple[bool, str]:
    if isinstance(exc, (RateLimitError, APITimeoutError, APIConnectionError)):
        return True, type(exc).__name__
    status = getattr(exc, "status_code", None)
    if status in TRANSIENT_STATUS:
        return True, f"HTTP_{status}"
    # Malformed JSON can be transient, but invalid requests should stop.
    if isinstance(exc, (json.JSONDecodeError, ValueError)):
        return True, type(exc).__name__
    return False, type(exc).__name__


def call_once(client: OpenAI, model: str, prompt: str, images: list[Path], max_tokens: int, image_detail: str) -> tuple[dict[str, Any], Any]:
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for image in images:
        image_url = {"url": image_data_url(image)}
        if image_detail != "auto":
            image_url["detail"] = image_detail
        content.append({"type": "image_url", "image_url": image_url})
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": content}],
        max_completion_tokens=max_tokens,
    )
    raw = response.choices[0].message.content or ""
    return parse_json(raw), response


def usage_dict(response: Any) -> dict[str, Any] | None:
    usage = getattr(response, "usage", None)
    return usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else None


def validate_row(row: dict[str, Any]) -> None:
    required = {"mode", "task_id", "source_text_path"}
    missing = sorted(required - set(row))
    if row.get("mode") == "referenced":
        missing += sorted({"reference_image_path", "candidate_image_path"} - set(row))
    elif row.get("mode") == "pairwise":
        missing += sorted({"image_a_path", "image_b_path"} - set(row))
    else:
        missing.append("mode=referenced|pairwise")
    if missing:
        raise ValueError(f"manifest row missing: {', '.join(missing)}")
    paths = [row["source_text_path"]]
    paths += [row[x] for x in ("reference_image_path", "candidate_image_path") if x in row]
    paths += [row[x] for x in ("image_a_path", "image_b_path") if x in row]
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            raise FileNotFoundError(str(path))


def presented_images(row: dict[str, Any], default_seed: int) -> tuple[list[Path], dict[str, Any]]:
    if row["mode"] == "referenced":
        return [Path(row["reference_image_path"]), Path(row["candidate_image_path"])], {
            "presentation": "reference_first",
            "seed": None,
            "mapping": {"reference": "image_1", "candidate": "image_2"},
        }
    seed = int(row.get("blind_seed", default_seed))
    rng = random.Random(seed)
    items = [("a", Path(row["image_a_path"])), ("b", Path(row["image_b_path"]))]
    rng.shuffle(items)
    return [items[0][1], items[1][1]], {
        "presentation": "randomized",
        "seed": seed,
        "mapping": {"image_1": items[0][0], "image_2": items[1][0]},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="JSONL manifest")
    parser.add_argument("--output", required=True, help="append-only JSONL output")
    parser.add_argument("--model", default="gpt-5.4")
    parser.add_argument("--env", default=r"D:\server-ops\secrets\openai-personal2.private.env")
    parser.add_argument("--max-items", type=int, default=0, help="0 means all rows")
    parser.add_argument("--max-calls", type=int, default=0, help="attempt budget, 0 means unlimited")
    parser.add_argument("--retries", type=int, default=2, help="retries after the first attempt")
    parser.add_argument("--max-completion-tokens", type=int, default=800)
    parser.add_argument("--image-detail", choices=("auto", "low", "high"), default="auto")
    parser.add_argument("--sleep", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20261227)
    parser.add_argument("--resume", action="store_true", help="skip task/mode rows already recorded as success")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    rows = [json.loads(x) for x in manifest_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if args.max_items > 0:
        rows = rows[: args.max_items]
    for row in rows:
        validate_row(row)
    if args.dry_run:
        print(json.dumps({"rows": len(rows), "dry_run": True, "model": args.model}, ensure_ascii=False))
        return

    load_env(Path(args.env))
    api_key = os.environ.get("OPENAI_PERSONAL2_API_KEY")
    base_url = os.environ.get("OPENAI_PERSONAL2_BASE_URL")
    if not api_key or not base_url:
        raise RuntimeError("OPENAI_PERSONAL2_API_KEY and OPENAI_PERSONAL2_BASE_URL are required")
    client = OpenAI(api_key=api_key, base_url=base_url, timeout=180, max_retries=0)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    completed: set[tuple[str, str]] = set()
    if args.resume and out_path.is_file():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            try:
                old = json.loads(line)
            except json.JSONDecodeError:
                continue
            if old.get("status") == "success":
                completed.add((str(old.get("task_id")), str(old.get("mode"))))
    call_count = 0

    with out_path.open("a", encoding="utf-8") as handle:
        for index, row in enumerate(rows):
            if args.max_calls and call_count >= args.max_calls:
                break
            if args.resume and (str(row.get("task_id")), str(row.get("mode"))) in completed:
                continue
            started = time.time()
            validate_row(row)
            source = Path(row["source_text_path"]).read_text(encoding="utf-8")
            images, presentation = presented_images(row, args.seed + index)
            benchmark = str(row.get("benchmark", "FigureBench"))
            if row["mode"] == "referenced" and benchmark.lower() == "matplotbench":
                prompt = matplotbench_prompt(source)
            elif row["mode"] == "referenced":
                prompt = referenced_prompt(source)
            else:
                prompt = pairwise_prompt(source)
            base = {
                "task_id": row["task_id"],
                "mode": row["mode"],
                "benchmark": benchmark,
                "model": args.model,
                "source_text_sha256": sha256_file(Path(row["source_text_path"])),
                "image_sha256": [sha256_file(path) for path in images],
                "prompt_sha256": sha256_text(prompt),
                "presentation": presentation,
                "manifest_index": index,
            }
            attempts: list[dict[str, Any]] = []
            result: dict[str, Any] | None = None
            for attempt_index in range(args.retries + 1):
                if args.max_calls and call_count >= args.max_calls:
                    break
                call_count += 1
                attempt_start = time.time()
                try:
                    result, response = call_once(client, args.model, prompt, images, args.max_completion_tokens, args.image_detail)
                    attempts.append({"attempt": attempt_index + 1, "status": "success", "elapsed_seconds": round(time.time() - attempt_start, 3), "usage": usage_dict(response)})
                    break
                except Exception as exc:  # retain a sanitized retry history for audit
                    transient, reason = response_status(exc)
                    attempts.append({"attempt": attempt_index + 1, "status": "failure", "retryable": transient, "error_type": reason, "error_message": scrub(str(exc))[:500], "elapsed_seconds": round(time.time() - attempt_start, 3)})
                    if not transient or attempt_index >= args.retries:
                        break
                    time.sleep(min(30.0, args.sleep * (2**attempt_index) + random.random() * 0.25))
            record = dict(base)
            record.update({"status": "success" if result is not None else "failure", "attempts": attempts, "elapsed_seconds": round(time.time() - started, 3)})
            if result is not None:
                record["result"] = scrub(result)
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            if args.sleep:
                time.sleep(args.sleep)

    print(json.dumps({"rows_requested": len(rows), "attempts_started": call_count,
                      "rows_skipped_on_resume": len(completed), "output": str(out_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
