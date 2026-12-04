# Audit handoff: state on 2026-12-03

Read this first when picking up the audit in a fresh session. It says where the work is, what is done, what is held, and how to rebuild or extend it. The results are in `audit/T14_summary.md`. The rules for working in this repo are in `CLAUDE.md` and `agent_artefacts/morebench/create/SPEC.md`.

## Where the work is

- **Branch:** `t14/audit-runs`, pushed to `origin`. It is not merged into `main`, and no pull request is open: Cole asked for neither. `main` has none of `audit/t14/`, so check out this branch first.
- **Commits:** T14 steps 2 to 7, the close, the fenced-prompt follow-up and the `list` export. `git log --oneline main..t14/audit-runs` lists them.
- **Run logs:** under the git-ignored `logs/`, on Cole's machine only.
  - T14's runs: `logs/t14/<stage>/<arm>/*.eval`, where the stage is `smoke` (3 scenarios) or `full` (100). The scripts read each arm's newest log.
  - The fixed texts handed to the judge: `logs/t14/inputs/`.
  - The 2026-11-23 run every arm is compared with: `T11_MAIN` in `audit/scripts/common.py`.
  - Every script that reads a log needs these. The committed numbers in `audit/t14/data/` do not.

## The rules T14 ran under

These come from Cole's T14 task prompt, which is not in the repo. They still apply to any further audit run.

- Nothing may change what a default run of the eval does: no per-sample score changes, and no byte of upstream's prompts. Everything new lives under `audit/`.
- Money is spent only after Cole approves an estimate. The hard cap is $15 on the OpenRouter key; stop if the running total would pass it. Spent since T14 began: $11.70 as of 2026-12-03, which leaves $3.30.
- Every run uses the 2026-11-23 settings: gpt-oss-120b on OpenRouter as the model and the judge, at medium reasoning effort, with model temperature 1.0 and top-p 0.95. These are not the port's defaults (high effort). Say so wherever a number is reported. Addendum A changes only the model, to DeepSeek-R1-0528 at temperature 0.6.
- New runs judge the final response only, except the trace arms (Q5 and addendum A).
- `audit/T14_summary.md` holds plain statements and no recommendations about the post.
- `logs/` stays untracked. Do not merge the branch.

## What is done

| Part                                                      | Done                    | Where                                                                                              |
| --------------------------------------------------------- | ----------------------- | -------------------------------------------------------------------------------------------------- |
| Questions Q1 to Q5, addenda A and B                       | 2026-12-02              | `audit/T14_summary.md`, `audit/t14/tables.md`, `audit/figures/`, `audit/t14/data/`                 |
| The fenced prompt on two more texts                       | 2026-12-03              | Table 7b in `audit/t14/tables.md`, Q5 in the summary, D-14 in `DECISIONS.md`                       |
| All 100 `list` texts as judged, with the judge's verdicts | 2026-12-03, no API call | `audit/t14/list_texts/index.md`                                                                    |
| Hand-reading packs                                        | 2026-12-02              | `audit/t14/reading_pack.md` (the answer key's unmet criteria), `audit/t14/criteria_across_arms.md` |

## Held until Cole asks

1. Repeat both fence prompts with the judge at high effort. This is the optional part of T14 step 6.
2. Update `src/morebench/README.md`. It still calls the fenced prompt unverified, and its $3.60 cost for the 2026-11-23 run probably understates the bill: OpenRouter billed about 1.9 times its list price during T14.
3. Fix `audit/scripts/inventory/length_corr.py`, which fails on logs written since T13 because they no longer record `length` and `hard` as metrics.
4. Not checked: whether any of the 100 `list` texts slips in a decision. Only `morebench_3df06114` (rank 26) has been read closely.

Work in the repo outside T14, such as T11's replication at the defaults and the reasoning-effort test, is in the status table of `agent_artefacts/morebench/create/TASKS.md`.

## How to rebuild

Run everything from the repo root. No command here calls an API.

| What                                    | Command                                                       |
| --------------------------------------- | ------------------------------------------------------------- |
| Tables, figures, data and reading packs | `uv run --with matplotlib==3.11.2 python audit/t14/report.py` |
| The `list` texts                        | `uv run python audit/t14/list_texts.py`                       |
| Then align the markdown as committed    | `uv run pre-commit run mdformat --all-files`                  |
| Audit tests                             | `uv run pytest audit/tests`                                   |
| The seven checks                        | `SPEC.md` §5                                                  |

## How to run more arms

Running arms costs money.

1. Add the arm to `audit/t14/arms.py`. Give it a batch of its own in `BATCHES` in `audit/t14/run_arms.py`, so the earlier batches keep their arms; a test pins them.
2. Estimate it from the full run's own tokens: `estimate.py` for the original arms, `estimate_followup.py` for fixed-text arms judged again. Show Cole the billed figure and wait for approval.
3. Run `uv run python audit/t14/run_arms.py smoke`, then `full <batch>`. The guard stops before an arm if the total so far plus twice its billed estimate would pass $15.
4. Check every run with `uv run python audit/t14/review_runs.py --stage full`.
5. Rebuild with `report.py`, then record the spend in `SPEC.md` §13.

## The files in `audit/t14/`

- `subset.py` draws the 100 scenarios; `paper_values.py` freezes the paper's Tables 6 and 7; `free_analyses.py` runs the analyses that need no model call.
- `arms.py` defines every arm as an Inspect task outside the eval's package: fixed-text arms hand the judge a text, generating arms add one instruction after upstream's prompt.
- `build_inputs.py` copies the fixed texts out of the logs into `logs/t14/inputs/` and records their SHA-256 hashes.
- `estimate.py`, `estimate_followup.py` and `run_arms.py` hold the costs, the runner and its spend guard. `review_runs.py` checks each stage.
- `arm_logs.py` reads the logs into one record per scenario. `fence.py`, `figures.py` and `report.py` build the tables and figures, and `list_texts.py` builds the `list` export.
- `t14lib.py` holds the shared paths and helpers. `data/` holds every number the summary cites, each file led by the command that rebuilds it.

## Working notes

- Run every script from the repo root, since some paths, such as `T11_MAIN`, are relative.
- `pre-commit run --all-files` checks only files git tracks, so `git add` new files first. Each committed file must stay under 500 KB.
- OpenRouter's key usage lags by minutes, so read it again before reporting spend.
- `inspect-evals-lint` needs `PYTHONUTF8=1` on this machine. The inventory scripts in `audit/scripts/` need `uv run python -X utf8`.
- The standard type check is `basedpyright src tests`, which leaves out `audit/`.
- Never run ruff with a narrow `--select` that includes RUF100: it strips the `noqa` comments the audit's imports need.
