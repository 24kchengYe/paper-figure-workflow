# VLM scoring and blind pairwise review

Use the runner for FigureBench-style or MatPlotBench-style audits. Official
benchmark claims require the benchmark's own split, protocol and scorer.
Run the commands from the skill directory with Python 3.10+ and the
`openai` and `httpx` packages installed. Relative paths in the manifest are
resolved from the current working directory.

## Freeze the JSONL manifest

Give each row a unique combination of `benchmark`, `task_id` and `mode`.
Referenced rows present the reference first. Set `benchmark` to `FigureBench`
for the eight-submetric 0–10 rubric or `MatPlotBench` for 0–100 scoring.

```json
{"mode":"referenced","benchmark":"FigureBench","task_id":"FB20_r1","source_text_path":"inputs/FB20.txt","reference_image_path":"refs/FB20.png","candidate_image_path":"drafts/FB20.png"}
```

Pairwise rows randomize the two files using `blind_seed`. If the comparison
has a designated candidate, set `candidate_input` to `a` or `b` for the
corresponding **input** path. Omit it for an unassigned comparison. The
runner records the resulting display order locally. The judge sees only
the source and the randomized A/B images.

```json
{"mode":"pairwise","benchmark":"FigureBench","task_id":"FB20_pair","source_text_path":"inputs/FB20.txt","image_a_path":"drafts/FB20.png","image_b_path":"refs/FB20.png","candidate_input":"a","blind_seed":101}
```

## Validate and select one route

The dry run validates required fields, file presence and row identity
without reading credentials, contacting a provider or creating outputs.

```powershell
python scripts/vlm_judge_runner_v2.py --manifest vlm_manifest.jsonl --dry-run
```

Follow [the gateway guide](gateway-call.md) to check only the routes
authorized for this workload. For a named route, supply that name alone.
This example compares three routes with a read-only catalog request per
profile. A listed model still needs a compatible image-input operation
and usable API credit.

```powershell
python scripts/figure_routes.py --profiles personal personal2 personal3 --model gpt-5.4
```

Choose one profile after review. A live pilot sends the source text and
images to the chosen provider and can incur charges. For example, when
`personal` is the selected route, run one row with a one-attempt limit.

```powershell
python scripts/vlm_judge_runner_v2.py `
  --manifest vlm_manifest.jsonl --output judge_v1.jsonl `
  --profile personal --model gpt-5.4 --max-items 1 --max-calls 1 --retries 0
```

An explicit legacy `--env` file containing one personal key/base pair is
also supported in place of `--profile`. The runner uses a single route
throughout each batch. Keep private configuration outside the project.
Use a new output for a different route, model or manifest.

## Budget and recovery

- `--max-items` limits the prefix of the manifest. `--max-calls` limits
  attempts in this invocation, including retries. Zero means unlimited for
  these two flags. Set `--max-completion-tokens` and `--image-detail` at
  the start and preserve them on resume.
- The SDK has automatic retries disabled. `--retries` defaults to zero
  and applies only to explicit rate-limit rejections. A timeout, quota
  error, connection failure, malformed reply or ambiguous HTTP status
  stops the run. Reconcile the provider receipt and billing before another
  submission. The CLI exits with code 1 for unresolved rows.
- Keep `judge_v1.jsonl` together with `judge_v1.jsonl.attempts.jsonl`.
  The sidecar records intent before dispatch and a receipt after the call.
  It contains hashes, route, model, timestamps, request ID when available,
  status and token counts. The main file also contains the judge's JSON
  result. Logs omit request payloads, credentials and exception bodies.
- Run only one process per output. After checking the pilot, use
  `--resume` with the same manifest and output and a revised call budget.
  It skips all previously attempted IDs, including failures or interrupted
  requests. Check the sidecar against the provider for outstanding calls.
  For an approved retry, freeze the affected rows separately and use a new
  output. Preserve the original history.

## Summarize results

Pass the **result files** to the summarizer. Choose a new output path each
time. Including the corresponding referenced rows can help recover roles
from older blind comparisons.

```powershell
python scripts/summarize_vlm_jsonl.py --inputs judge_v1.jsonl --output judge_v1_summary.json
```

Referenced scores stay on separate scales. Pairwise A/B wins describe
display order. `any_hard_failure_rate` counts comparisons with at least
one reported failure on either side. Two empty failure lists contribute
zero. The legacy `hard_failure_rate` field reports that same proportion.

`candidate_hard_failure_rate` uses only comparisons where A/B failure
lists and the candidate role are known. Roles come from the recorded
`candidate_display` or an unambiguous match to a reference-first result
with the same benchmark, source hash and two image hashes. Conflicting or
unknown roles are excluded. Each rate has a corresponding `_count`
numerator and `_n` denominator. A zero denominator yields `null`.
