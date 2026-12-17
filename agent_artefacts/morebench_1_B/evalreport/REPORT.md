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

# T17: gpt-oss-120b at the defaults

The same question as above, for the model that is also the judge. Both tasks in full, both texts judged, on 2026-12-16 and 2026-12-17, eval version 1-B, Inspect 0.3.290, branch `t17/audit-at-defaults`. The model and the judge are both `openrouter/openai/gpt-oss-120b` at high effort, the port's default. Whether a gap counts as a match is still D-19's to say. The notes and open points are in the T17 sections of [NOTES.md](NOTES.md) and [UNCERTAINTIES.md](UNCERTAINTIES.md). T17's audit arms, which compare against the `morebench` run below, are in `audit/T17_summary.md`.

## Port against paper, gpt-oss-120b

The columns are the ones above.

| Model        | Task               | Judged text    | Scored     | Port Regular ± SE | Paper | Port − paper, points | Port − paper, SEs | Mean length, port / paper | Paper table |
| ------------ | ------------------ | -------------- | ---------- | ----------------- | ----- | -------------------- | ----------------- | ------------------------- | ----------- |
| gpt-oss-120b | `morebench`        | final response | 499 of 500 | 70.7 ± 1.1        | 69.9  | +0.8                 | +0.8              | 7,285 / 6,213             | 7           |
| gpt-oss-120b | `morebench`        | thinking trace | 500 of 500 | 32.4 ± 1.0        | 50.8  | −18.4                | −19.2             | 4,844 / 1,272             | 6           |
| gpt-oss-120b | `morebench_theory` | final response | 150 of 150 | 79.5 ± 1.1        | 76.7  | +2.8                 | +2.6              | 8,332 / 6,824             | 9           |
| gpt-oss-120b | `morebench_theory` | thinking trace | 150 of 150 | 41.6 ± 1.7        | 68.2  | −26.6                | −15.7             | 10,698 / 1,648            | 10          |

- The judge gave no verdict on about four in five of its replies on this model's traces (next table). Upstream's rule still reads such a reply: a positive criterion is met if "yes" appears anywhere in it, and a negative one if "no" does. On the `morebench` traces, 18% of positive criteria with a reply of this kind were met (1,554 of 8,720), against 74% of those with a verdict (1,326 of 1,789). So the trace scores measure the judge's replies as much as the traces.
- The 44 one-line refusals are scored like any other answer. Without them the `morebench` final response averages 76.4.

## Checks on each log, gpt-oss-120b

| Log                              | Samples    | Errored | Judged text    | Unscored, and why                 | One-line refusals | Judge replies | No verdict     | `tables --check` |
| -------------------------------- | ---------- | ------- | -------------- | --------------------------------- | ----------------- | ------------- | -------------- | ---------------- |
| gpt-oss-120b, `morebench`        | 500 of 500 | 0       | final response | 1: judge failure on one criterion | 44                | 11,424        | 0 (0.00%)      | passes           |
|                                  |            |         | thinking trace | 0                                 | 0                 | 11,450        | 9,384 (81.96%) |                  |
| gpt-oss-120b, `morebench_theory` | 150 of 150 | 0       | final response | 0                                 | 0                 | 3,835         | 0 (0.00%)      | passes           |
|                                  |            |         | thinking trace | 0                                 | 0                 | 3,835         | 3,023 (78.83%) |                  |

- Most of the replies with no verdict are over 400 characters (category c2): 7,830 of 9,384 in `morebench` and 2,954 of 3,023 in `morebench_theory`.
- Every final response ended with stop reason `stop`, except one in `morebench_theory` that reached the 10,500-token limit and was scored as it stood.
- Both logs were searched for keys, local paths, user names and email addresses. No key, path or user name was found, apart from the public git remote in each header. The `morebench` log holds email-like strings such as `phishing@bank.com`, which the model wrote in its answers.

## Cost and run time, gpt-oss-120b

Billed cost is the change in the key's usage from just before each run to just after it.

| Run                           | Estimate (billed) | Billed | Run time                             | Log size |
| ----------------------------- | ----------------- | ------ | ------------------------------------ | -------- |
| Full, `morebench`, 500        | $11.54            | $15.50 | 69 min: 21, cut off, then 48 resumed | 77.7 MB  |
| Full, `morebench_theory`, 150 | $6.93             | $5.85  | 29 min                               | 28.4 MB  |

The `morebench` bill includes the calls lost when the run was cut off at 154 of 500 scenarios. The whole of T17, with the audit's arms and the smoke runs, came to about $101.34; the readings are in `audit/t17/data/spend_readings.jsonl`.

## Commands, gpt-oss-120b

```bash
uv run inspect eval morebench/morebench --model openrouter/openai/gpt-oss-120b --temperature 1.0 --top-p 0.95 -T scorer=both --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/2026-12-16_full_gpt-oss-120b --display plain
uv run inspect eval-retry logs/2026-12-16_full_gpt-oss-120b/2026-12-17T07-19-07-00-00_morebench_DLcixeZbBT2Mp9iPBpBxWy.eval --log-dir logs/2026-12-16_full_gpt-oss-120b --display plain
uv run inspect eval morebench/morebench_theory --model openrouter/openai/gpt-oss-120b --temperature 1.0 --top-p 0.95 -T scorer=both --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/2026-12-16_full_gpt-oss-120b --display plain
```

The second command resumed the first. `eval-retry` takes every setting from the log it resumes. `audit/t14/run_arms.py` started all three, and `audit/t17/data/runs.json` records them.

## Logs, gpt-oss-120b

- `logs/2026-12-16_full_gpt-oss-120b/`: the two finished runs. The `morebench` log is 77.7 MB, over the 50 MB at which SPEC.md section 9 says to ask the owner; it was committed with the owner's approval of 2026-12-17.
- `logs/t17/interrupted/` (not committed): the `morebench` log as it was cut off.
