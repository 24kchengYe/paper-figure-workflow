"""Check authorized routes, then optionally request one PNG. No inference without --execute."""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

import httpx
from openai import OpenAI
from PIL import Image

if __package__:
    from .figure_routes import load_profile, preflight
else:
    from figure_routes import load_profile, preflight


def rejection(error):
    """Only clear route-local rejections can advance to another approved route."""
    http = getattr(error, "status_code", None)
    code = getattr(error, "code", None)
    if code in ("content_policy_violation", "moderation_blocked", "safety_violation"):
        return None
    if http == 401:
        return "authentication"
    if http == 402 or (http in (400, 403, 429) and code in
                       ("insufficient_quota", "billing_hard_limit_reached")):
        return "quota"
    if http == 429 and code in ("rate_limit_exceeded", "rate_limit_error"):
        return "rate_limit"
    if http in (400, 404, 405) and code in (
            "model_not_found", "unsupported_model", "unsupported_operation"):
        return "unsupported"
    return None


def first_success(names, send, record):
    for name in names:
        record(profile=name, status="started")
        start = monotonic()
        try:
            data = send(name)
        except Exception as error:
            reason = rejection(error)
            record(profile=name, status=reason or "stopped_check_request",
                   http=getattr(error, "status_code", None),
                   seconds=round(monotonic() - start, 2))
            if reason:
                continue
            return None
        record(profile=name, status="received", seconds=round(monotonic() - start, 2))
        return data
    return None


def request(name, params, inputs):
    key, base = load_profile(name)
    with ExitStack() as stack:
        transport = stack.enter_context(httpx.Client(
            follow_redirects=False, timeout=300,
            trust_env=name not in {"mindcraft", "sub2api", "ablai"}))
        client = stack.enter_context(OpenAI(
            api_key=key, base_url=base, max_retries=0, timeout=300, http_client=transport))
        if inputs:
            images = []
            for filename, frozen in inputs:
                stream = stack.enter_context(io.BytesIO(frozen))
                stream.name = filename
                images.append(stream)
            reply = client.images.edit(image=images, **params)
        else:
            reply = client.images.generate(**params)
        # A different response format may still be a billed success. Never resubmit it.
        if not reply.data or len(reply.data) != 1 or not reply.data[0].b64_json:
            raise ValueError("expected_one_inline_image")
        data = base64.b64decode(reply.data[0].b64_json, validate=True)
        with Image.open(io.BytesIO(data), formats=["PNG"]) as png:
            png.verify()
        return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", required=True, nargs="+", help="Only profiles approved for this payload")
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt", type=Path, required=True, help="UTF-8 file")
    ap.add_argument("--image", type=Path, action="append", default=[], help="Repeat in input order")
    ap.add_argument("--size", default="1536x1024")
    ap.add_argument("--quality", default="high")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--execute", action="store_true", help="Submit billable requests")
    args = ap.parse_args()
    out = args.output
    log = out.with_suffix(".attempts.jsonl")
    if out.suffix.lower() != ".png" or out.exists() or log.exists():
        ap.error("Use a fresh PNG path. Reconcile all earlier attempts first.")
    prompt = args.prompt.read_text(encoding="utf-8-sig")
    if not prompt.strip():
        ap.error("The prompt is empty.")
    inputs = [(path.name, path.read_bytes()) for path in args.image]
    for _, raw in inputs:
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as ref:
            ref.verify()
    refs = [digest(raw) for _, raw in inputs]
    params = dict(model=args.model, prompt=prompt, size=args.size,
                  quality=args.quality, output_format="png", n=1)
    operation = "images.edit" if refs else "images.generate"
    report = preflight(args.profiles, [args.model])
    names = report["candidates"][args.model]
    print(json.dumps(dict(operation=operation, execute=args.execute, **report)))
    if not names or not args.execute:
        return 0 if names else 1

    out.parent.mkdir(parents=True, exist_ok=True)
    with log.open("x", encoding="utf-8") as stream:
        def record(**fields):
            row = dict(utc=datetime.now(timezone.utc).isoformat(), model=args.model,
                       operation=operation, **fields)
            print(json.dumps(row), file=stream, flush=True)
            print(json.dumps(row))
        record(status="prepared", prompt_sha256=digest(prompt.encode()),
               ordered_image_sha256=refs, profiles=names, quality=args.quality, size=args.size)
        data = first_success(names, lambda name: request(name, params, inputs), record)
        if data is None:
            return 1
        with out.open("xb") as target:
            target.write(data)
        record(status="saved", output_sha256=digest(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
