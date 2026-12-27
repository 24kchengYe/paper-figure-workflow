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

## 2. Use the reviewed packet

For a new figure, follow [the two user reviews](preparation.md). The first decision authorizes the direction. The second covers the actual images and prompt. The assistant records the replies and handles the IDs. Use `scripts/prepare_figure.py` for both offline preparation steps. For live requests use only `scripts/generate_figure.py --packet ordered_inputs.json --approved-review REVIEW_ID --output draft_v01.png --execute` with a confirmed ID, authorized scope and a fresh output name. Without `--execute` the runner only validates the packet and checks catalogs. The old loose `--prompt` and `--image` command no longer submits requests.

The runner takes profiles and exact model, quality and size from the confirmed direction. Ordered images use the edit operation. Local-only files never become image attachments. With all materials kept local, the model receives only the approved prompt. The request keeps the same prompt and bytes across eligible attempts. Preserve the sibling `.attempts.jsonl` for input hashes, timing, route and status. Expect one inline PNG. Use the authorized API for the main figure and retain it as the default output.

- Advance once per eligible profile after a clear authentication rejection, depleted quota, explicit rate limit or unsupported model/operation. Stop on first success. A user who wants a comparison can authorize separate runs.
- Stop on content restrictions, permission uncertainty, bad input, timeout, connection loss, server errors or ambiguous responses. Do not use another account to bypass restrictions. Inspect the provider receipt and billing before considering a resubmission. If a provider uses URL delivery, use its authorized retrieval method for the existing result. Do not resubmit for a different response format.
- If none works, report each sanitized outcome. Preserve the prompt and ordered inputs. Report the blocker and wait for an explicit change of renderer. Never silently fall back to built-in image generation. Keep any SVG/HTML companion separate from the audited generated main figure.

## 3. Choose a judge

Use [the VLM runner](VLM_JUDGE_RUNNER.md) with `--dry-run` first, then choose an eligible `--profile` for the frozen batch. Preserve judge comparability across repeats. If a different route is needed, start a labeled batch after reconciling prior attempts. Never silently switch judge or model within a batch.

## 4. Keep benchmark tasks independent

For text-only or code-generation benchmarks, reserve ground truth for scoring. Exclude the target, its derivatives and answer-bearing labels from the generation prompt, retrieval database and asset board. Record any condition that intentionally supplies a target as reference-assisted. Keep official targets and local proxy renders separate and show both next to each draft when they differ.
