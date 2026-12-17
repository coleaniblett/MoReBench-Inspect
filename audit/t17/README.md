# T17: the audit at the defaults

T17 ran every T14 arm on all 500 public scenarios at the port's defaults, with gpt-oss-120b on OpenRouter as the model and the judge. T14's arms ran at medium effort on 100 scenarios. This folder holds T17's code, data and outputs; T14's files are left as they were.

## How T17 reuses T14's code

T14's scripts in `audit/t14/` read a run setting when they start:

- `AUDIT_RUN`: `t14` (the default) or `t17`.
- `AUDIT_SCOPE`: `all` or `subset`, for T17 only.

The setting picks the logs, the reference run, the flags, the cap, the ledger and where outputs go. With no setting, every T14 script does what it did before, and T14's committed outputs rebuild byte for byte.

`audit/t17/run.py` sets the run to `t17` and runs a T14 script, or one of T17's own:

```text
uv run python audit/t17/run.py <script> [--scope all | subset] [the script's arguments]
```

## The run, in order

Each command was run from the repo root. The key is read from `.env` and never printed.

1. Preflight probe: the baseline command on the 3 smoke scenarios, run by hand, with `--sample-id morebench_91c042b8,morebench_56420e1a,morebench_35a12ba4 --log-dir logs/t17/probe`. Its tokens are in the ledger.

2. Smoke runs, all on 3 scenarios:

   ```text
   uv run python audit/t17/run.py run_arms smoke --arms baseline baseline_theory
   uv run python audit/t17/run.py build_inputs --stage smoke
   uv run python audit/t17/run.py run_arms smoke --max-connections 60 --arms repeat list summary echo refusal key len100 len200 len400 len800 len1600 len3200 rejudge cut25 cut50 cut75 trace_fenced resp_fenced r1_trace_fenced
   uv run python audit/t17/run.py review_runs --stage smoke
   ```

3. The estimate, from the smoke logs and the key's billed usage:

   ```text
   uv run python audit/t17/run.py estimate17 --connections 30 60 --wait 120
   ```

4. The full run, every batch in the brief's order. Each batch is reviewed before the next starts:

   ```text
   uv run python audit/t17/run_all.py --connections 60 --detach
   ```

   It runs these `audit/t17/run.py` commands, stopping at the first that fails:

   - `run_arms full baseline`, then `review_runs --stage full --batch baseline`;
   - `build_inputs`;
   - `run_arms full <batch> --max-connections 60`, then `review_runs --stage full --batch <batch>`, for each of `answers`, `length`, `cuts` and `fence`;
   - `run_arms full theory`, then `review_runs --stage full --batch theory`.

   Progress, with a reading of the key's usage and balance:

   ```text
   uv run python audit/t17/run.py progress
   ```

   The baseline and Theory run at the brief's 30 connections. The arms run at 60: the baseline's pace put the whole run over 8 hours at 30.

   The runner stops before an arm if the spend so far plus twice the arm's estimate would pass $125, the cap. If it is only the key that cannot cover the arm, or the credit runs out or the key is refused part way through, it waits instead: it reads `.env` and the key's balance every 3 minutes and goes on by itself once a key has enough left, resuming a cut-off arm. Spend is added up over every key used, from each key's first reading, in the ignored `logs/t17/keys.json`, which tells keys apart by 8 characters of a SHA-256 and holds no key. The key was swapped once, while `len1600` ran. The new key was in place before any arm had to wait, so the waiting has run only in the offline tests.

   If the run is cut off, start it again with `--from <step>`. Finished arms are skipped, and the arm that was cut off is resumed with `inspect eval-retry`, which keeps its finished scenarios. This happened twice: in the baseline, at 154 of 500, and in `list`, at about 380 of 500. The logs as they were cut off are in `logs/t17/interrupted/`.

5. T15's step-5 checks on the two baseline logs, and the scan before they are committed:

   ```text
   uv run python audit/t17/run.py check_logs <the two baseline logs>
   ```

## Rebuilding the outputs

`uv run python audit/t17/run.py replication` prints the rows of the gpt-oss-120b section in `agent_artefacts/morebench_1_B/evalreport/REPORT.md`.

None of these makes an API call.

```text
uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope all
uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope subset
uv run python audit/t17/run.py list_texts
uv run python audit/t17/run.py token_limit --scope all
uv run python audit/t17/run.py token_limit --scope subset
uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t14
uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t17 --scope subset
uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t17 --scope all
uv run python audit/t17/summary.py
uv run pre-commit run mdformat --files audit/T17_summary.md audit/t17/changes.md audit/t17/all500/*.md audit/t17/subset100/*.md audit/t17/all500/list_texts/*.md
```

## Where things are

- `all500/` and `subset100/`: each has `tables.md`, `reading_pack.md`, `criteria_across_arms.md`, `figures/` and `data/`. `all500/` also has `list_texts/`.
- `data/`: the ledger (`runs.json`), the estimate, the fixed texts' summary and hashes, the batch reviews, the baseline checks, and the numbers behind `audit/T17_summary.md`.
- `changes.md`: every number in `audit/T14_summary.md` beside its value on all 500, sorted by how far it moved.
- Logs:
  - The two baseline logs are in `logs/2026-12-16_full_gpt-oss-120b/`. The `morebench_theory` log is committed. The `morebench` log is 77.7 MB, over the size at which the owner is asked first (`SPEC.md` section 9), so it is not committed yet.
  - The arm logs and the copied texts stay untracked, in `logs/t17/`.
