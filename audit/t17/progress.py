"""T17: one line on the full run's progress, for the 15-minute checks.

    uv run python audit/t17/run.py progress [--pid PID]

Reads `logs/t17/status.json` (written by `run_all.py`), the newest progress line of the
current step's output or, since `--display plain` prints none mid-run, the samples the
running arm's log holds so far, and the key's billed usage and balance from OpenRouter
(never the key itself). Says whether `run_all.py`, or the process `--pid` names, is still alive. Each reading of
the key is appended to `audit/t17/data/spend_readings.jsonl` with its time and label, as T15's
spend ledger did.
"""

import argparse
import json
import re
import subprocess
from datetime import UTC, datetime

from inspect_ai.log import read_eval_log_sample_summaries
from run_arms import BASELINE_TASKS, WAITING, key_spend
from t14lib import DATA, LOGS, log_dir, read_json

PROGRESS = re.compile(r"Samples:\s*(\d+)/\s*(\d+)")


def alive(pid: int) -> bool:
    out = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False
    ).stdout
    return str(pid) in out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int)
    args = parser.parse_args()
    status = json.loads((LOGS / "status.json").read_text(encoding="utf-8"))
    args.pid = args.pid or status.get("pid")
    current = (status.get("current") or {}).get("step")
    samples = ""
    if current:
        out = LOGS / f"full_{current}.out"
        if out.exists():
            text = out.read_text(encoding="utf-8", errors="replace")
            arms = re.findall(r"^== full (\S+):", text, flags=re.MULTILINE)
            # Only the current arm's lines: a resumed step's output follows its earlier part.
            found = PROGRESS.findall(text[text.rfind("\n== full ") :])
            arm = arms[-1] if arms else current
            samples = f" {arm} {found[-1][0]}/{found[-1][1]}" if found else f" {arm} starting"
            if not found and arms:
                task = BASELINE_TASKS.get(arm)
                logs = sorted(log_dir(arm, "full").glob(f"*_{task}_*.eval" if task else "*.eval"))
                if logs and logs[-1].stat().st_mtime >= out.stat().st_ctime:
                    try:
                        n = len(read_eval_log_sample_summaries(str(logs[-1])))
                        samples = f" {arm} {n} samples logged"
                    except Exception:  # a log being written may not read yet
                        samples = f" {arm} running"
    if WAITING.exists():
        samples += f" WAITING for credit: {json.loads(WAITING.read_text(encoding='utf-8'))['why']}"
    spent, left = key_spend(read_json("runs.json"))
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with (DATA / "spend_readings.jsonl").open("a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "time": now,
                    "label": f"progress check, step {current or 'none'}",
                    "key_spend_since_t17_start_usd": spent,
                    "key_balance_usd": left,
                }
            )
            + "\n"
        )
    done = [d["step"] for d in status["done"]]
    state_word = (
        f"STOPPED at {status['stopped']}"
        if status.get("stopped")
        else "FINISHED"
        if status.get("finished")
        else f"running {current}{samples}"
    )
    pid = f"; process {'alive' if alive(args.pid) else 'GONE'}" if args.pid else ""
    print(
        f"{now} {state_word}; done {len(done)}/{len(status['plan'])} "
        f"({', '.join(done[-3:]) or 'none'}); spend ${spent:.2f}, left on the key "
        f"{'no limit' if left is None else f'${left:.2f}'}{pid}",
        flush=True,
    )


if __name__ == "__main__":
    main()
