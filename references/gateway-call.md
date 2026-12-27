# Multiple authorized API routes

A missing generic `OPENAI_API_KEY` says nothing about named gateways. Start with the user's route scope. On a host with `ai-api-gateway`, read its SKILL.md and `references/gateway/model-routing.md` before private operations. Run these commands from the skill directory. Use Python 3.10+, httpx, openai and Pillow.

## 1. Check every eligible profile

For this personal setup, the three independent profile names are `personal` (also called `personal1`), `personal2` and `personal3`. When personal fallback is authorized, check all three. A request to use or diagnose a specific profile limits the check to that profile. Other providers, shared accounts and admin keys require their own authorization. Never copy a key from a message.

```powershell
python scripts/figure_routes.py --profiles personal personal2 personal3 --model gpt-image-2.6-sunburst --model gpt-image-2 --model gpt-5.4
```

This only issues GET /models. Use the requested exact model ID. The command reports each profile separately and exits nonzero if **any requested model** has no candidates. Inspect the list for the model of interest. Treat a successful catalog response as discovery only. Verify the particular operation, permitted content, data destination, reference count, size and output format separately. A missing listing may need a provider-specific capability check.

- Personal profiles load a complete pair of `OPENAI_<PROFILE>_API_KEY` and `OPENAI_<PROFILE>_BASE_URL` from the process or one protected `openai-<profile>.private.env` in the private profile directory. The first profile uses `OPENAI_PERSONAL_*`. Use `FIGURE_PROFILE_DIR` to override the local Windows directory. The loader rejects partial process pairs. Each endpoint must use HTTPS.
- Named custom profiles explicitly use `FIGURE_<NAME>_API_KEY` and `FIGURE_<NAME>_BASE_URL`. Keep these settings outside the repository. Do not emit keys, environment dumps, endpoint URLs, authorization headers, signed URLs, base64 or raw errors.
- Compare current **API** credit from the provider's own billing source only when authorized and available. Client subscriptions are separate. Optionally supply recent, comparable USD amounts via private `FIGURE_<NAME>_CREDIT_USD` values. The helper ranks positive balances highest first, preserves caller order for ties and unknowns, and skips known zero balances. Unknown credit stays unknown. Do not infer funds from model listings or double-count keys sharing a pool. Put healthier, lower-cost routes first among otherwise equal profiles.

## 2. Freeze one image request

First exclude any routes that cannot handle the actual operation or the allowed data. Replace the example filenames with the prepared local files. Include repeated `--image` arguments in the exact manifest order for edits. Omit all of them for text-to-image generation. Model changes require a separate decision. The same model, prompt and images are kept across eligible attempts.

```powershell
python scripts/generate_figure.py --profiles personal personal2 personal3 --model gpt-image-2.6-sunburst --prompt prompt.txt --image structure.png --image style.png --image assets.png --output draft_v01.png
```

By default this validates local inputs and checks catalogs without sending the prompt or images. For an authorized paid run append `--execute` to the same command. Use a fresh PNG path. Preserve the prompt, references and roles separately. A sibling `.attempts.jsonl` records hashes, ordered inputs, model, operation, attempts and outcome. The runner expects an inline PNG and disables SDK retries.

- Advance once per eligible profile after a clear authentication rejection, depleted quota, explicit rate limit or unsupported model/operation. Stop on first success. A user who wants a comparison can authorize separate runs.
- Stop on content restrictions, permission uncertainty, bad input, timeout, connection loss, server errors or ambiguous responses. Do not use another account to bypass restrictions. Inspect the provider receipt and billing before considering a resubmission. If a provider uses URL delivery, use its authorized retrieval method for the existing result. Do not resubmit for a different response format.
- If none works, report each sanitized outcome. Preserve the prompt and ordered inputs. Use an approved alternate renderer only within the user's scope. Keep any SVG/HTML companion separate from the audited generated main figure.

## 3. Choose a judge

Use [the VLM runner](VLM_JUDGE_RUNNER.md) with `--dry-run` first, then choose an eligible `--profile` for the frozen batch. Preserve judge comparability across repeats. If a different route is needed, start a labeled batch after reconciling prior attempts. Never silently switch judge or model within a batch.

## 4. Keep benchmark tasks independent

For text-only or code-generation benchmarks, reserve ground truth for scoring. Exclude the target, its derivatives and answer-bearing labels from the generation prompt, retrieval database and asset board. Record any condition that intentionally supplies a target as reference-assisted. Keep official targets and local proxy renders separate and show both next to each draft when they differ.
