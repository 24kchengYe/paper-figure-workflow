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
import math
import os
import random
import mimetypes
import re
import time
from pathlib import Path
from typing import Any

import httpx
from openai import APIConnectionError, APITimeoutError, OpenAI

if __package__:
    from .figure_routes import load_profile, profile_name
else:
    from figure_routes import load_profile, profile_name


SECRET_RE = re.compile(r"sk-[A-Za-z0-9_-]{12,}|data:image/\S+?;base64,[A-Za-z0-9+/=]+")


def legacy_profile(path: Path) -> tuple[str, str, str]:
    """Read one explicitly supplied legacy personal profile without exporting it."""
    fields = {}
    try:
        with path.open(encoding="utf-8-sig") as source:
            for line in source:
                field, sep, value = line.partition("=")
                field = field.strip()
                if sep and re.fullmatch(r"OPENAI_PERSONAL\d*_(?:API_KEY|BASE_URL)", field):
                    fields[field] = value.strip().strip('"').strip("'")
        prefixes = {field.split("_")[1] for field in fields}
        if len(prefixes) != 1:
            raise ValueError
        prefix = prefixes.pop()
        key = fields[f"OPENAI_{prefix}_API_KEY"]
        base = fields[f"OPENAI_{prefix}_BASE_URL"]
        url = httpx.URL(base)
        if (not key or url.scheme != "https" or not url.host or url.userinfo
                or url.query or url.fragment or "\\" in base or any(c.isspace() for c in key + base)):
            raise ValueError
        return profile_name(prefix), key, base.rstrip("/")
    except (OSError, KeyError, ValueError, httpx.InvalidURL):
        raise ValueError("Invalid or unreadable legacy profile.") from None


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
    """Allow an opt-in retry only for an explicit rate-limit rejection."""
    status = getattr(exc, "status_code", None)
    code = getattr(exc, "code", None)
    if status == 429 and code in ("rate_limit_exceeded", "rate_limited", "rate_limit_error"):
        return True, "rate_limit"
    if status == 402 or code in ("insufficient_quota", "billing_hard_limit_reached"):
        return False, "quota"
    if isinstance(exc, (APITimeoutError, httpx.TimeoutException)):
        return False, "timeout"
    if isinstance(exc, (APIConnectionError, httpx.HTTPError)):
        return False, "connection_error"
    if isinstance(status, int):
        return False, f"HTTP_{status}"
    if isinstance(exc, (ValueError, KeyError, IndexError, TypeError)):
        return False, "invalid_response"
    return False, "call_error"


def request_id(obj: Any) -> str | None:
    value = getattr(obj, "_request_id", None) or getattr(obj, "request_id", None)
    if isinstance(value, str) and re.fullmatch(r"req[-_][a-zA-Z0-9_-]{1,100}", value):
        return value
    return None


def call_once(client: OpenAI, model: str, prompt: str, images: list[Path], max_tokens: int, image_detail: str) -> tuple[str, Any]:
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
    return raw, response


def usage_dict(response: Any) -> dict[str, Any] | None:
    usage = getattr(response, "usage", None)
    if not hasattr(usage, "model_dump"):
        return None
    return {k: v for k, v in usage.model_dump().items()
            if k.endswith("_tokens") and isinstance(v, int)}


def validate_row(row: dict[str, Any]) -> None:
    required = {"mode", "task_id", "source_text_path"}
    missing = sorted(required - set(row))
    if row.get("mode") == "referenced":
        missing += sorted({"reference_image_path", "candidate_image_path"} - set(row))
    elif row.get("mode") == "pairwise":
        missing += sorted({"image_a_path", "image_b_path"} - set(row))
        if "candidate_input" in row and row["candidate_input"] not in ("a", "b"):
            raise ValueError("candidate_input must be a or b")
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
    presentation = {
        "presentation": "randomized",
        "seed": seed,
        "mapping": {"image_1": items[0][0], "image_2": items[1][0]},
    }
    if "candidate_input" in row:
        presentation["candidate_display"] = "A" if items[0][0] == row["candidate_input"] else "B"
    return [items[0][1], items[1][1]], presentation


def identity(row: dict) -> tuple[str, str, str]:
    return str(row.get("benchmark", "FigureBench")), str(row["task_id"]), str(row["mode"])


def prior_rows(output: Path, ledger: Path, batch: dict, resume: bool) -> dict[tuple, str]:
    """Skip all sent or unresolved IDs, even after an interrupted process."""
    seen = {}
    for path in (ledger, output):
        if not path.is_file() or not path.stat().st_size:
            continue
        if not resume:
            raise ValueError("Existing results or attempts require --resume or a new output.")
        with path.open(encoding="utf-8-sig") as records:
            for line in records:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if any(row.get(k, v) != v for k, v in batch.items()):
                        raise ValueError("Batch settings changed. Use a new output.")
                    seen[identity(row)] = "ledger_only" if path == ledger else row["status"]
                except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                    raise ValueError("Incomplete history. Reconcile before resuming.") from None
    return seen


def append_event(handle: Any, record: dict) -> None:
    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    handle.flush()
    os.fsync(handle.fileno())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="JSONL manifest")
    parser.add_argument("--output", help="append-only JSONL output")
    parser.add_argument("--model", default="gpt-5.4")
    auth = parser.add_mutually_exclusive_group()
    auth.add_argument("--profile", help="One authorized route from figure_routes.py")
    auth.add_argument("--env", help="Explicit legacy private env file with one personal key/base pair")
    parser.add_argument("--max-items", type=int, default=0, help="0 means all rows")
    parser.add_argument("--max-calls", type=int, default=0, help="attempt budget, 0 means unlimited")
    parser.add_argument("--retries", type=int, default=0, help="opt-in retries for confirmed rate-limit rejections")
    parser.add_argument("--max-completion-tokens", type=int, default=800)
    parser.add_argument("--image-detail", choices=("auto", "low", "high"), default="auto")
    parser.add_argument("--sleep", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=20261227)
    parser.add_argument("--resume", action="store_true", help="skip all attempted rows, including unresolved calls")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if (min(args.max_items, args.max_calls, args.retries, args.sleep) < 0
            or not math.isfinite(args.sleep) or args.max_completion_tokens < 1):
        parser.error("Budgets must be nonnegative and completion tokens must be positive.")
    manifest_path = Path(args.manifest)
    rows = [json.loads(x) for x in manifest_path.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    if args.max_items:
        rows = rows[:args.max_items]
    for row in rows:
        validate_row(row)
    if len({identity(row) for row in rows}) != len(rows):
        parser.error("Duplicate benchmark/task_id/mode in manifest.")
    if args.dry_run:
        print(json.dumps({"rows": len(rows), "dry_run": True, "model": args.model}))
        return

    if not args.output or not (args.profile or args.env):
        parser.error("A live run requires --output and one of --profile or --env.")
    out_path = Path(args.output)
    ledger = Path(str(out_path) + ".attempts.jsonl")
    try:
        if args.env:
            profile, api_key, base_url = legacy_profile(Path(args.env))
        else:
            profile = profile_name(args.profile)
            api_key, base_url = load_profile(profile)
        batch = {"profile": profile, "model": args.model, "manifest_sha256": sha256_file(manifest_path),
                 "image_detail": args.image_detail, "max_completion_tokens": args.max_completion_tokens,
                 "seed": args.seed}
        seen = prior_rows(out_path, ledger, batch, args.resume)
    except ValueError as exc:
        parser.error(str(exc))
    pending = [(i, row) for i, row in enumerate(rows) if identity(row) not in seen]
    unresolved = sum(identity(row) in seen and seen[identity(row)] != "success" for row in rows)
    call_count = 0

    def report() -> None:
        print(json.dumps({"rows_requested": len(rows), "attempts_started": call_count,
                          "profile": profile, "rows_skipped_on_resume": len(rows) - len(pending),
                          "rows_to_reconcile": unresolved, "output": str(out_path)}, ensure_ascii=False))
        if unresolved:
            raise SystemExit(1)

    if not pending:
        return report()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    direct = profile in {"sub2api", "mindcraft", "ablai"}
    with (httpx.Client(trust_env=not direct, follow_redirects=False) as transport,
          out_path.open("a", encoding="utf-8") as handle,
          ledger.open("a", encoding="utf-8") as events):
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=180, max_retries=0, http_client=transport)
        for index, row in pending:
            if args.max_calls and call_count >= args.max_calls:
                break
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
                **batch,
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
                event = {**base, "attempt": attempt_index + 1, "started_at": attempt_start}
                append_event(events, {**event, "status": "started"})
                receipt = {"attempt": attempt_index + 1, "started_at": attempt_start}
                response = None
                try:
                    raw, response = call_once(client, args.model, prompt, images, args.max_completion_tokens, args.image_detail)
                    parsed = parse_json(raw)
                    receipt.update(status="success", usage=usage_dict(response), request_id=request_id(response))
                    result = parsed
                except Exception as exc:
                    retryable, reason = response_status(exc)
                    receipt.update(status="failure", retryable=retryable, error_type=reason,
                                   request_id=request_id(response) or request_id(exc))
                receipt["elapsed_seconds"] = round(time.time() - attempt_start, 3)
                attempts.append(receipt)
                append_event(events, {**event, **receipt})
                if (result is not None or not receipt["retryable"] or attempt_index >= args.retries
                        or (args.max_calls and call_count >= args.max_calls)):
                    break
                time.sleep(min(30.0, max(1.0, args.sleep) * (2**attempt_index) + random.random() * 0.25))
            record = dict(base)
            record.update(status="success" if result is not None else "failure", attempts=attempts,
                          elapsed_seconds=round(time.time() - started, 3))
            if result is not None:
                record["result"] = scrub(result)
            append_event(handle, record)
            if result is None:
                unresolved += 1
                break
            if args.sleep:
                time.sleep(args.sleep)

    report()


if __name__ == "__main__":
    main()
