# Private gateway call card

This workflow can call the user's already-authorized personal gateway when an image draft or VLM audit is requested. Do not wait for a generic `OPENAI_API_KEY` variable and do not ask the user to paste a key into chat.

## Fixed entry point

1. Read the private infrastructure reference `ai-api-gateway` and its `references/gateway/model-routing.md` before touching the gateway.
2. Load the protected local environment file `D:\server-ops\secrets\openai-personal2.private.env`. The expected fields are `OPENAI_PERSONAL2_API_KEY` and `OPENAI_PERSONAL2_BASE_URL`.
3. Check that both fields exist without printing their values.
4. Query the live model catalog through `GET <OPENAI_PERSONAL2_BASE_URL>/models` or `client.models.list()`. Select a model that supports the requested operation.
5. Record route, model, operation, status, and latency. Never record authorization headers, keys, or base64 image data.

## Minimal Python bootstrap

```python
from pathlib import Path
import os
from openai import OpenAI

env_path = Path(r"D:\server-ops\secrets\openai-personal2.private.env")
for raw in env_path.read_text(encoding="utf-8").splitlines():
    raw = raw.strip()
    if raw and not raw.startswith("#") and "=" in raw:
        key, value = raw.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

assert os.environ.get("OPENAI_PERSONAL2_API_KEY")
assert os.environ.get("OPENAI_PERSONAL2_BASE_URL")
client = OpenAI(
    api_key=os.environ["OPENAI_PERSONAL2_API_KEY"],
    base_url=os.environ["OPENAI_PERSONAL2_BASE_URL"],
    timeout=300,
    max_retries=0,
)
print([model.id for model in client.models.list().data])
```

The last line prints model names only. It must never print the key or the full environment.

## Image draft call

Use the image operation, not `chat.completions`, for image generation or editing. For this workflow the tested route is `gpt-image-2.6-sunburst` with `client.images.edit(...)`. Pass the ordered structural references, style reference, and generic asset board as file handles. Keep the prompt, ordered-input manifest, response status, latency, and output checksum.

```python
handles = [Path(path).open("rb") for path in ordered_reference_paths]
try:
    response = client.images.edit(
        model="gpt-image-2.6-sunburst",
        image=handles,
        prompt=prompt_text,
        size="1536x1024",
        quality="high",
        output_format="png",
    )
finally:
    for handle in handles:
        handle.close()
```

The response may contain `b64_json` or a URL depending on the gateway contract. Handle the returned shape explicitly and save the output locally. Do not paste the response into logs.

## VLM judge call

Use the shared runner after creating a frozen JSONL manifest. It loads the same protected environment and sends image data only inside the request. It supports FigureBench referenced scoring, MatPlotBench 0--100 scoring, and randomized blind pairwise review.

```powershell
python scripts/vlm_judge_runner_v2.py `
  --manifest path\to\vlm_manifest.jsonl `
  --output path\to\vlm_results.jsonl `
  --model gpt-5.4 `
  --max-calls 48 `
  --retries 1 `
  --image-detail auto
```

Run `--dry-run` first. Use `--resume` for an interrupted run. Keep FigureBench's 0--10 scale separate from MatPlotBench's 0--100 scale with `scripts/summarize_vlm_jsonl.py`.

## Failure handling

- Missing generic `OPENAI_API_KEY` is not proof that the private gateway is unavailable. Check the protected `OPENAI_PERSONAL2_*` fields and live `/models` response.
- Authentication errors, quota errors, timeouts, unsupported operations, and content errors are different failure classes. Record the sanitized class and stop retrying an exhausted route.
- A timeout does not prove that the server did not execute the request. Check the request record before retrying.
- If the gateway is unavailable, preserve the frozen prompt and ordered inputs and use the deterministic SVG/HTML/Python source as a separate fallback artifact.

## Secret boundary

Never put real keys in project `.env` files, prompts, Markdown, Git, JSONL, screenshots, or chat. The repository stores only this call card and redacted run records.
