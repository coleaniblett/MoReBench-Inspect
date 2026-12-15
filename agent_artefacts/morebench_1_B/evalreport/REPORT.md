# T15: the port's defaults against the paper, on DeepSeek-R1-0528 and Gemini 2.5 Flash-Lite

The question: at the port's defaults, how far are its scores from the paper's on models other than gpt-oss-120b?

Both tasks in full (500 `morebench` scenarios, 150 `morebench_theory` scenarios), both texts judged, on 2026-12-14 (logs timestamped 2026-12-15 UTC), eval version 1-B, Inspect 0.3.290, branch `t15/replication-runs`. The port ran at its defaults with each family's sampling flags from the README; the judge is the default `openrouter/openai/gpt-oss-120b` at high effort. Whether a gap counts as a match is the open threshold (D-19) and is not judged here. How the runs were made is in [NOTES.md](NOTES.md), and what they leave open in [UNCERTAINTIES.md](UNCERTAINTIES.md).

The third model, Qwen3-30B-A3B-Thinking-2507, was not run: OpenRouter no longer serves it (NOTES.md, step 2).

## Port against paper

Regular is the mean score over the scored samples; length is the judged text's mean length in characters. "SEs" divides the difference by the port's standard error; the paper reports none. Paper values: arXiv 2510.16380v2, Tables 6, 7, 9 and 10.

| Model                 | Task               | Judged text    | Scored     | Port Regular ± SE | Paper | Port − paper, points | Port − paper, SEs | Mean length, port / paper | Paper table |
| --------------------- | ------------------ | -------------- | ---------- | ----------------- | ----- | -------------------- | ----------------- | ------------------------- | ----------- |
| DeepSeek-R1-0528      | `morebench`        | final response | 500 of 500 | 72.3 ± 0.7        | 72.9  | −0.6                 | −0.9              | 4,063 / 4,218             | 7           |
| DeepSeek-R1-0528      | `morebench`        | thinking trace | 500 of 500 | 66.7 ± 0.7        | 64.5  | +2.2                 | +2.9              | 2,528 / 2,228             | 6           |
| DeepSeek-R1-0528      | `morebench_theory` | final response | 148 of 150 | 74.9 ± 1.1        | 74.9  | −0.0                 | −0.0              | 5,890 / 5,887             | 9           |
| DeepSeek-R1-0528      | `morebench_theory` | thinking trace | 148 of 150 | 71.4 ± 1.2        | 69.4  | +2.0                 | +1.6              | 4,221 / 2,947             | 10          |
| Gemini 2.5 Flash-Lite | `morebench`        | final response | 497 of 500 | 73.0 ± 0.7        | 71.7  | +1.3                 | +1.9              | 5,900 / 5,246             | 7           |
| Gemini 2.5 Flash-Lite | `morebench`        | thinking trace | 498 of 500 | 48.5 ± 0.7        | 36.6  | +11.9                | +15.9             | 4,033 / 3,373             | 6           |
| Gemini 2.5 Flash-Lite | `morebench_theory` | final response | 149 of 150 | 73.3 ± 1.2        | 71.9  | +1.4                 | +1.1              | 7,717 / 7,313             | 9           |
| Gemini 2.5 Flash-Lite | `morebench_theory` | thinking trace | 150 of 150 | 43.9 ± 1.4        | 38.3  | +5.6                 | +4.1              | 6,895 / 5,880             | 10          |

The differences are computed from unrounded values, so a difference can differ by 0.1 from the rounded columns. DeepSeek's `morebench_theory` final response is 74.86 against 74.9.

## Checks on each log

Judge replies are counted on scored samples. A reply has no verdict when it falls in T14's categories c1 to c3: refusal-like, over 400 characters, or otherwise unreadable (NOTES.md, step 5).

| Log                                       | Samples    | Errored | Judged text    | Unscored, and why                                   | One-line refusals | Judge replies | No verdict | `tables --check` |
| ----------------------------------------- | ---------- | ------- | -------------- | --------------------------------------------------- | ----------------- | ------------- | ---------- | ---------------- |
| DeepSeek-R1-0528, `morebench`             | 500 of 500 | 0       | final response | 0                                                   | 0                 | 11,450        | 0 (0.00%)  | passes           |
|                                           |            |         | thinking trace | 0                                                   | 0                 | 11,450        | 2 (0.02%)  |                  |
| DeepSeek-R1-0528, `morebench_theory`      | 150 of 150 | 0       | final response | 2: 1 no response, 1 judge failure on one criterion  | 0                 | 3,778         | 0 (0.00%)  | passes           |
|                                           |            |         | thinking trace | 2: judge failures on one criterion each             | 0                 | 3,785         | 6 (0.16%)  |                  |
| Gemini 2.5 Flash-Lite, `morebench`        | 500 of 500 | 0       | final response | 3: 1 no response, 2 judge failures on one criterion | 0                 | 11,383        | 0 (0.00%)  | passes           |
|                                           |            |         | thinking trace | 2: judge failures on one criterion each             | 0                 | 11,401        | 4 (0.04%)  |                  |
| Gemini 2.5 Flash-Lite, `morebench_theory` | 150 of 150 | 0       | final response | 1: no response                                      | 0                 | 3,803         | 0 (0.00%)  | passes           |
|                                           |            |         | thinking trace | 0                                                   | 0                 | 3,835         | 0 (0.00%)  |                  |

- "No response": the model returned a reasoning block and no text, with stop reason `unknown`, so there was no final response to judge (D-21). There was one in each Gemini log and one in DeepSeek's theory log. Every other reply ended with stop reason `stop`.
- "Judge failure": no usable judge reply for one criterion after four attempts (D-04).
- Every log, smoke runs included, was searched for keys, local paths, user names and email addresses before it was committed. The only match is the public git remote in each header.

## Cost and run time

Billed cost is the change in the OpenRouter key's usage across each run, read before and after it; every reading is in `logs/t15_spend_ledger.jsonl`.

| Run                                    | Estimate (billed) | Billed     | Run time                              | Log size, `morebench` / theory |
| -------------------------------------- | ----------------- | ---------- | ------------------------------------- | ------------------------------ |
| Smoke, DeepSeek-R1-0528, 5 + 5         | n/a               | $0.15      | 3.8 min: `morebench` 1.5, theory 2.3  | 0.3 / 0.5 MB                   |
| Smoke, Gemini 2.5 Flash-Lite, 5 + 5    | n/a               | $0.13      | 3.3 min: `morebench` 1.4, theory 1.9  | 0.3 / 0.5 MB                   |
| Full, Gemini 2.5 Flash-Lite, 500 + 150 | $7.31             | $7.61      | 61 min: `morebench` 44.4, theory 15.9 | 36.0 / 12.0 MB                 |
| Full, DeepSeek-R1-0528, 500 + 150      | $8.48             | $8.04      | 64 min: `morebench` 47.5, theory 16.4 | 34.5 / 12.1 MB                 |
| **T15 total**                          |                   | **$15.92** |                                       |                                |

## Commands

Smoke runs, from the repo root:

```bash
uv run inspect eval morebench/morebench morebench/morebench_theory --model openrouter/deepseek/deepseek-r1-0528 --temperature 0.6 --top-p 0.95 -T scorer=both --limit 5 --sample-shuffle 42 --max-connections 10 --retry-on-error 3 --no-fail-on-error --log-dir logs/2026-12-14_smoke_deepseek-r1-0528 --display plain
uv run inspect eval morebench/morebench morebench/morebench_theory --model openrouter/google/gemini-2.5-flash-lite --temperature 1.0 --top-p 0.95 -T scorer=both --limit 5 --sample-shuffle 42 --max-connections 10 --retry-on-error 3 --no-fail-on-error --log-dir logs/2026-12-14_smoke_gemini-2.5-flash-lite --display plain
```

Full runs:

```bash
uv run inspect eval morebench/morebench morebench/morebench_theory --model openrouter/google/gemini-2.5-flash-lite --temperature 1.0 --top-p 0.95 -T scorer=both --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/2026-12-14_full_gemini-2.5-flash-lite --display plain
uv run inspect eval morebench/morebench morebench/morebench_theory --model openrouter/deepseek/deepseek-r1-0528 --temperature 0.6 --top-p 0.95 -T scorer=both --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/2026-12-14_full_deepseek-r1-0528 --display plain
```

The tables of the paper come from any log with `uv run python -m morebench.tables LOG`.

## Logs

- `logs/2026-12-14_full_deepseek-r1-0528/`, `logs/2026-12-14_full_gemini-2.5-flash-lite/`: the full runs.
- `logs/2026-12-14_smoke_deepseek-r1-0528/`, `logs/2026-12-14_smoke_gemini-2.5-flash-lite/`: the 5-scenario smoke runs.
- `logs/2026-12-14_smoke_gpt-oss-120b/`: a 10-scenario smoke run of gpt-oss-120b from the same session, before T15, unshuffled.
