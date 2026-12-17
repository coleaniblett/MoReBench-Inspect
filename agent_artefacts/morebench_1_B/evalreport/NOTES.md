# T15 notes: replication runs at the defaults

Working notes for T15, run on 2026-12-14 (Pacific time; the logs' timestamps are UTC, 2026-12-15). The results are in [REPORT.md](REPORT.md) and the open points in [UNCERTAINTIES.md](UNCERTAINTIES.md).

## Setting

- Branch `t15/replication-runs`, cut from `main` at `adaa630`. Eval version 1-B, Inspect 0.3.290, uv 0.13.15, Windows 11.
- The port's defaults throughout: high reasoning effort for the model and the judge, 10,500 tokens, the default judge `openrouter/openai/gpt-oss-120b`, the original prompts, no OpenRouter provider pinned. Only the README's per-family sampling flags were added, and `-T scorer=both`.
- No file under `src/` or `tests/`, no default, no prompt and no version was changed.

## Step 1: logs

- `.gitignore` no longer ignores `logs/` (commit `0bb89c5`). The Scout output folders, `agent_artefacts/trajectory_analysis/inspect_scout/logs/` and `scout_results/`, stay ignored; `git check-ignore` confirmed both.
- `logs/` held 34 files from this session. 32 were the test suite's own `mockllm/model` logs from `uv run pytest` (some tests write to `logs/`, not `tmp_path`). They are not runs and were moved out of the repo, not committed. The other two are the gpt-oss-120b smoke run from before T15, moved into `logs/2026-12-14_smoke_gpt-oss-120b/`.

## Step 2: preflight

Model list and endpoints read from OpenRouter on 2026-12-14, unauthenticated (`/api/v1/models`, 469 models; `/api/v1/models/{id}/endpoints`).

| Model                       | OpenRouter ID                      | Listed | Providers serving it                                          | List price per M tokens (in / out) |
| --------------------------- | ---------------------------------- | ------ | ------------------------------------------------------------- | ---------------------------------- |
| DeepSeek-R1-0528            | `deepseek/deepseek-r1-0528`        | Yes    | DeepInfra (2 endpoints), SiliconFlow, StreamLake, Featherless | $0.50 / $2.15                      |
| Qwen3-30B-A3B-Thinking-2507 | `qwen/qwen3-30b-a3b-thinking-2507` | No     | None: the endpoints page answers with an empty list           | n/a                                |
| Gemini 2.5 Flash-Lite       | `google/gemini-2.5-flash-lite`     | Yes    | Google AI Studio (3 endpoints)                                | $0.10 / $0.40                      |

- **Qwen3-30B-A3B-Thinking-2507 is gone from OpenRouter.** No ID containing both `qwen3` and `thinking` is listed. The 30B-A3B models still served are `qwen/qwen3-30b-a3b-instruct-2507` (a non-thinking model) and `qwen/qwen3-30b-a3b` (the April 2025 hybrid). Neither is the paper's model, so neither was run.
- No listed model carries an `expiration_date`. Every endpoint of the two models run lists `reasoning`, `temperature` and `top_p` among its supported parameters.
- Each model's request was built with the installed Inspect, with the task's `GENERATION_CONFIG` merged with the family flags, and captured before sending (the network blocked except loopback). The bodies, without the messages:
  - DeepSeek-R1-0528: `{"max_tokens": 10500, "model": "deepseek/deepseek-r1-0528", "reasoning": {"effort": "high"}, "temperature": 0.6, "top_p": 0.95}`
  - Gemini 2.5 Flash-Lite: `{"max_tokens": 10500, "model": "google/gemini-2.5-flash-lite", "reasoning": {"effort": "high"}, "temperature": 1.0, "top_p": 0.95}`
  - The judge: `{"max_tokens": 10500, "model": "openai/gpt-oss-120b", "reasoning": {"effort": "high"}, "temperature": 1.0, "top_p": 1.0}`
- **A slip in the first attempt at this build.** The first capture patched `httpx`, but the installed `openai` 3.51 sends through `httpx2`, so four one-word requests reached OpenRouter. No key was attached (each came back 401, "Missing Authentication header") and the key's billed usage did not move. The second attempt patched both and blocked every socket except loopback.
- Paper values come from arXiv 2510.16380v2's HTML, Tables 6, 7, 9 and 10, read with T14's `audit/scripts/paper_tables.py` (branch `t14/audit-runs`). Tables 6 and 7 match T14's frozen `audit/t14/data/paper_tables_6_7.json`. They were not checked against the PDF.

## Step 3: smoke test and estimate

- 5 scenarios per task, `--sample-shuffle 42`, both texts judged, `--max-connections 10 --retry-on-error 3 --no-fail-on-error`. Logs in `logs/2026-12-14_smoke_<model>/`.
- Billed, from the key's usage read before and after each model with a 90-second wait: DeepSeek-R1-0528 $0.148, Gemini 2.5 Flash-Lite $0.128. Total $0.276, of the $1 approved.
- Estimate method: each model event's tokens in the smoke logs were priced at OpenRouter's list prices and put in one of three parts: the model under test, the judge on the final response, the judge on the thinking trace. A judge call's part is the transcript span it sits in (`judge model_resp: …`, `judge thinking_trace: …`). Each task's parts were scaled to the full task (×100 for `morebench`, ×30 for `morebench_theory`), then multiplied by the smoke run's billed-to-list ratio (0.93 for DeepSeek, 0.79 for Gemini), so the estimate is in billed dollars.

| Model                 | Plan A: both texts judged | Plan B: final response only | Billed in the full run (Plan A) |
| --------------------- | ------------------------- | --------------------------- | ------------------------------- |
| Gemini 2.5 Flash-Lite | $7.31                     | $4.32                       | $7.61                           |
| DeepSeek-R1-0528      | $8.48                     | $5.05                       | $8.04                           |

- Plan A for both, $15.79, fitted under the $60 cap, so it ran without asking. The cheaper model, Gemini, ran first.
- The same method on the 10-scenario gpt-oss-120b smoke run gives $14.15 for Plan A on gpt-oss-120b, against T11's $3.60 at medium effort.
- The key's own limit is $50 ($49.50 left when T15 started), below the $60 approval.

## Step 4: runs

- Each run started from a PowerShell script through WMI (`Win32_Process.Create`, wrapped in `cmd /c … > file 2>&1`), so it is not a child of the Claude session and would outlive it. A heartbeat test confirmed a WMI-started process outlives the tool call that starts it.
- The first Gemini launch, without the `cmd` wrapper, died seconds after starting `uv run inspect eval` and wrote nothing; the key's usage did not move, so it made no paid call. The cause was not found: the same eval line with `mockllm/model` ran cleanly through WMI with the wrapper. The relaunch with the wrapper ran to the end. Its "before" reading stays in the spend ledger, labelled `full-before-gemini-2.5-flash-lite` at 00:54 UTC.
- Before each run the gate was: T15 spend so far plus the run's estimate under $60, and under the key's remaining limit. Before DeepSeek: $7.89 spent, estimate $8.48 (about $8.80 at Gemini's 4% overshoot).
- Progress was checked every 10 minutes from the number of samples written into each `.eval` file. The two tasks of one command ran one after the other, `morebench` first.
- No run was interrupted, so `inspect eval-retry` was not needed.
- The spend ledger, every reading of the key's billed usage with a label and a time, is `logs/t15_spend_ledger.jsonl`. It holds no key.

## Step 5: checks

- `check_logs.py` (kept outside the repo) counts, per log and judged text: samples, errored samples, scored and unscored samples with the scorer's reason, empty judged texts, one-line refusals, and judge replies by T14's categories. The categories and the refusal pattern are copied verbatim from T14's `audit/scripts/common.py`: (a) exactly `yes` or `no`, (b) readable by the strict reading, (c1) refusal-like, (c2) over 400 characters, (c3) other; c1 to c3 carry no verdict. Replies are counted on scored samples only.
- `uv run python -m morebench.tables LOG --check` exits 0 for every log, smoke and full.
- The scan, as T13 step 8 did it: every member of each `.eval` zip (header, journal, every sample, summaries, reductions) decompressed and searched for the key's value, `sk-`, `hf_`, AWS and bearer tokens, drive paths, a Users or AppData folder, Unix home folders, the repo folder, the Windows and git user names, the git email and any email address. The only match in any log is the public git remote in the header's `revision.origin`, which contains the user name.
- Gemini 2.5 Flash-Lite: one sample per task came back with a reasoning block, no text and stop reason `unknown`, so its final response is unscored (`no response`, D-21); its trace was judged. Four other unscored judgements are judge failures on one criterion each after four attempts (D-04).
- DeepSeek-R1-0528: the same happened once, in `morebench_theory` (2,256 reasoning tokens, no text). Its other unscored judgements are three judge failures on one criterion each.
- Every other model reply, in every log, ended with stop reason `stop`.
- The console output, status file and DONE marker of each full run were kept out of the repo: the log headers hold the times and the ledger holds the spend.

# T17 notes: gpt-oss-120b at the defaults

Run on 2026-12-16 and 2026-12-17 (Pacific time), branch `t17/audit-at-defaults`, cut from `t14/audit-runs` after merging `main` into it. T17 ran T14's audit arms on all 500 public scenarios, and its baseline is the gpt-oss-120b run reported in [REPORT.md](REPORT.md). Only the baseline is covered here. The arms are in `audit/T17_summary.md`, and the commands for everything are in `audit/t17/README.md`.

## T17 setting

- The port's defaults: high reasoning effort for the model and the judge, 10,500 tokens, the default judge, the original prompts, no provider pinned. Added: `--temperature 1.0 --top-p 0.95` and `-T scorer=both`. No reasoning-effort flag and no `--model-role` flag.
- Eval version 1-B, Inspect 0.3.290. No file under `src/` or `tests/`, no default, no prompt and no version was changed.

## T17 preflight

- gpt-oss-120b was listed on OpenRouter at $0.09 in and $0.36 out per million tokens.
- Smoke runs: every arm and both baselines on 3 scenarios each, 21 runs. The settings recorded in every log matched the plan.
- The estimate for the whole task was $96.80 as billed, at 1.15 times list price. That ratio comes from the smoke runs: the key's billed usage over the tokens' list cost. The estimates were $11.54 for the `morebench` baseline and $6.93 for `morebench_theory`.
- The cap was $90 in the brief. The owner raised it to $110 after the estimate and to $125 during the run.

## T17 runs

- Both baselines ran at 30 connections, and the arms at 60.
- **The `morebench` baseline was cut off once**, at 23:40 on 2026-12-16 with 154 of 500 scenarios finished, and resumed at 9:11 the next morning with `inspect eval-retry`. The 154 kept their scores, and the settings in the two logs are identical. An audit arm (`list`) was cut off the same way at 380 of 500, and resumed.
- **The cause was not proven.** Both runs had been started in a way that opened a console window, and closing that window ends the run. Later runs were started with no window, and none was cut off.
- The resumed log holds 530 sample entries for 500 scenarios. The 30 extra are the scenarios in progress when the run died: marked cancelled, unscored, and stored under the same name as the finished ones. Inspect reads the finished ones. Token totals in the header match the 500 finished samples.
- The interrupted log is not a second run. It is not committed, and stays in the ignored `logs/t17/interrupted/`.
- The OpenRouter key was replaced once, while an audit arm ran. Both baselines were billed to a single key each.

## T17 checks

- `audit/t17/check_logs.py` makes the counts of step 5 above. Run on T15's Gemini 2.5 Flash-Lite theory log, it gives the counts in T15's table.
- The scan reads every entry of the `.eval` zip, the 30 cancelled ones included. It searches for what step 5 lists.
- No key, local path or user name was found in either log, apart from the public git remote. Two patterns matched, and every match was read or tested: 72 "drive paths" are a colon before an escaped line break, as in "Option B:", and the email-like strings are addresses the model wrote, mostly invented phishing contacts.
- In `morebench_theory` one final response reached the 10,500-token limit and was scored as it stood. No reply was empty.
- `uv run python audit/t17/run.py replication` prints the rows of the REPORT.md tables from the logs.
