# VLM judge and blind-pairwise runner

`vlm_judge_runner_v2.py` is a reproducible audit runner for a small or medium
number of scientific figures. It is aligned with the FigureBench-style
referenced rubric and its blind pairwise comparison criteria. It is not a
replacement for an official benchmark scorer.

## Safety and cost controls

- The private gateway env file is read locally. Keys are never printed or
  written to JSONL.
- Images are sent as `data:image/png;base64` only in the request. JSONL stores
  SHA-256 hashes, never base64.
- The default is one request at a time. Use `--max-items`, `--max-calls`,
  `--max-completion-tokens`, and `--retries` to set a hard pilot budget.
- Run `--dry-run` first, then one smoke row. Expand only after checking the
  JSONL schema and response validity.
- Retry is limited to rate limits, timeouts, connection errors, HTTP 408/409/
  429/5xx, and malformed JSON. Invalid request errors stop immediately.
- A rerun can use `--resume` to skip rows that already have a successful
  `task_id`/`mode` record in the output JSONL.
- `--image-detail low` is available for a cheap screening pass. Use the
  default `auto` or `high` for the final scientific audit because small labels
  and arrow topology can disappear at low detail.

## Manifest JSONL

Referenced scoring sends the ground truth first and the candidate second.
Set `benchmark` to `FigureBench` for the eight-submetric 0--10 rubric. Set it to
`MatPlotBench` for the 0--100 plot-reproduction score used by that benchmark.

```json
{"mode":"referenced","benchmark":"FigureBench","task_id":"FB20_r1","source_text_path":"inputs/FB20.txt","reference_image_path":"refs/FB20.png","candidate_image_path":"drafts/FB20_r1.png"}
```

Blind pairwise scoring randomizes the two images from `blind_seed`. The VLM
sees only A and B. The output records the seed and the private image mapping
for auditability.

```json
{"mode":"pairwise","benchmark":"FigureBench","task_id":"FB20_pair01","source_text_path":"inputs/FB20.txt","image_a_path":"drafts/method_a.png","image_b_path":"drafts/method_b.png","blind_seed":101}
```

## Run

```powershell
python experiments/tools/vlm_judge_runner_v2.py `
  --manifest experiments/vlm_manifest.jsonl `
  --output experiments/vlm_judge/referenced.jsonl `
  --model gpt-5.4 --max-items 1 --max-calls 1 --retries 0 --sleep 0
```

For a budget check without calling the gateway:

```powershell
python experiments/tools/vlm_judge_runner_v2.py `
  --manifest experiments/vlm_manifest.jsonl `
  --output experiments/vlm_judge/dry_run.jsonl --dry-run
```

## JSONL result fields

Each line contains `task_id`, `mode`, `model`, source/image/prompt hashes,
`presentation` (`reference_first` or randomized `seed` and mapping),
`attempts`, sanitized error text when needed, API `usage`, and the strict JSON
`result`. FigureBench referenced results contain the eight submetrics, an
overall mean, hard failures and a reason. MatPlotBench referenced results
contain `score_0_100`, hard failures and a reason. Pairwise results contain the
winner, six criterion-level winners, hard failures for A/B and a reason.

Use `summarize_vlm_jsonl.py` for a scale-separated readout:

```powershell
python experiments/tools/summarize_vlm_jsonl.py `
  --inputs experiments/vlm_judge/referenced.jsonl experiments/vlm_judge/pairwise.jsonl `
  --output experiments/vlm_judge/summary.json
```
