"""Check exact model IDs on explicitly authorized profiles using GET /models only.

The catalog cannot confirm image editing, multimodal support or API credit.
Use a recent provider billing snapshot for optional FIGURE_<NAME>_CREDIT_USD.
A candidate list never triggers inference or failover.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx


def profile_name(name: str) -> str:
    """Use one canonical ID for duplicate checks and billing metadata."""
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,31}", name):
        raise ValueError("invalid_profile")
    name = name.lower()
    return "personal" if name == "personal1" else name


def _personal_fields(name: str, fields: tuple[str, str]) -> dict[str, str]:
    root = os.environ.get("FIGURE_PROFILE_DIR")
    if not root and os.name == "nt":
        root = r"D:\server-ops\secrets"
    if not root or not Path(root).is_absolute():
        raise ValueError("profile_directory_unavailable")
    path = Path(root) / f"openai-{name}.private.env"
    result = {}
    try:
        with path.open(encoding="utf-8-sig") as source:
            for line in source:
                field, sep, value = line.partition("=")
                field = field.strip()
                if sep and field in fields:
                    result[field] = value.strip().strip('"').strip("'")
    except (OSError, UnicodeError):
        raise ValueError("profile_unavailable") from None
    return result


def load_profile(name: str) -> tuple[str, str]:
    """Resolve a complete key and HTTPS base from a single named source."""
    name = profile_name(name)
    personal = re.fullmatch(r"personal(?:[1-9][0-9]*)?", name)
    prefix = ("OPENAI_" if personal else "FIGURE_") + name.upper()
    fields = (f"{prefix}_API_KEY", f"{prefix}_BASE_URL")
    source = os.environ
    if personal and not any(f in source for f in fields):
        source = _personal_fields(name, fields)
    key, base = (source.get(f, "").strip() for f in fields)
    if not key or not base:
        raise ValueError("incomplete_profile")
    try:
        url = urlsplit(base)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.query or url.fragment or "\\" in base or url.port == 0
                or any(c.isspace() for c in base + key)):
            raise ValueError
    except ValueError:
        raise ValueError("invalid_profile_settings") from None
    return key, base.rstrip("/")


def _credit(name: str) -> float | None:
    raw = os.environ.get(f"FIGURE_{name.upper()}_CREDIT_USD")
    if raw is None:
        return None
    amount = float(raw)
    if not math.isfinite(amount):
        raise ValueError
    return amount


def _catalog(name: str, models: list[str], timeout: float) -> dict:
    row = {"profile": name, "operation": "models.list", "listed_models": []}
    try:
        key, base = load_profile(name)
    except ValueError as exc:
        return dict(row, status=str(exc))
    started = time.monotonic()
    try:
        response = httpx.get(
            base + "/models", headers={"Authorization": f"Bearer {key}"},
            timeout=timeout, follow_redirects=False,
            trust_env=name not in {"mindcraft", "sub2api", "ablai"},
        )
        code = row["http_status"] = response.status_code
        if code != 200:
            row["status"] = {401: "authentication", 402: "quota", 403: "forbidden",
                             408: "timeout", 429: "rate_limit_or_quota"}.get(code, "http_error")
        else:
            data = response.json()["data"]
            if not isinstance(data, list) or not all(
                isinstance(item, dict) and isinstance(item.get("id"), str) for item in data
            ):
                raise ValueError
            ids = {item["id"] for item in data}
            row["listed_models"] = [model for model in models if model in ids]
            row["status"] = "ok" if row["listed_models"] else "not_listed"
    except httpx.TimeoutException:
        row["status"] = "timeout"
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ImportError):
        row["status"] = "connection_error"
    except (ValueError, TypeError, KeyError):
        row["status"] = "invalid_response"
    row["latency_ms"] = round(1000 * (time.monotonic() - started))
    return row


def preflight(profiles: list[str], models: list[str], timeout: float = 15.0) -> dict:
    """Probe each requested profile once. Rank exact matches per model."""
    names = list(dict.fromkeys(profile_name(p) for p in profiles))
    models = list(dict.fromkeys(models))
    if not names or not models or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Provide profiles, models and a positive finite timeout.")
    results, credit = [], {}
    for name in names:
        try:
            amount = _credit(name)
        except ValueError:
            results.append({"profile": name, "status": "invalid_credit", "listed_models": []})
            continue
        row = _catalog(name, models, timeout)
        if amount is None:
            row["credit"] = "unknown"
        elif amount > 0:
            row["credit"] = "funded"
        else:
            row["credit"] = "exhausted"
        results.append(row)
        credit[name] = amount
    candidates = {}
    for model in models:
        matching = [row["profile"] for row in results
                    if model in row["listed_models"] and row["credit"] != "exhausted"]
        # Stable ordering preserves the caller's priority for equal or unknown credit.
        candidates[model] = sorted(matching, key=lambda p: credit[p] or 0, reverse=True)
    return {"results": results, "candidates": candidates}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", required=True, nargs="+", help="Authorized profile names")
    parser.add_argument("--model", required=True, action="append", help="Exact ID, repeatable")
    parser.add_argument("--timeout", type=float, default=15.0, help="Seconds per HTTP timeout")
    args = parser.parse_args()
    try:
        report = preflight(args.profiles, args.model, args.timeout)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    return 0 if all(report["candidates"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
