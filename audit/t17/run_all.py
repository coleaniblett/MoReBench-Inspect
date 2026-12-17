"""T17: the full run, every step in the brief's order, stopping at the first that fails.

    uv run python audit/t17/run_all.py --connections 60 [--from STEP] [--detach]

Each step is one `audit/t17/run.py` command, run to its end before the next starts:

1. the baseline, both texts judged (the brief's command, at 30 connections), then its
   review and T15's step-5 checks;
2. the fixed texts copied out of it (`build_inputs`);
3. the four batches of arms, each followed by its review (`review_runs --batch`), at
   `--connections`;
4. the Theory baseline, then its review.

`run_arms.py` keeps the spend guard: it stops before any run whose estimate would pass
the cap or the key's balance. A review exits non-zero when an arm passes the brief's
limits (over 5% of samples errored, or the judge failed on over 3% of scenarios), which
stops this before the next batch. Each step's output goes to `logs/t17/full_<step>.out`
and the state of the run to `logs/t17/status.json`. `--from` starts at a later step, to
pick the run up after a stop. Started again after being cut off, `run_arms.py` skips the
arms that finished and resumes the one that did not with `inspect eval-retry`, never from
zero; each step's output is appended to what it wrote before.

`--detach` starts the run in the background with a hidden console and returns. The first
two launches opened a visible terminal window, and closing that window ends the run.
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOGS = REPO / "logs" / "t17"
STATUS = LOGS / "status.json"
BASELINE_DIR = "logs/2026-12-16_full_gpt-oss-120b"


def steps(connections: int) -> list[tuple[str, list[str]]]:
    c = ["--max-connections", str(connections)]
    run = ["uv", "run", "python", "audit/t17/run.py"]
    out = [
        ("baseline", [*run, "run_arms", "full", "baseline"]),
        ("review_baseline", [*run, "review_runs", "--stage", "full", "--batch", "baseline"]),
        ("build_inputs", [*run, "build_inputs"]),
    ]
    for batch in ("answers", "length", "cuts", "fence"):
        out += [
            (batch, [*run, "run_arms", "full", batch, *c]),
            (f"review_{batch}", [*run, "review_runs", "--stage", "full", "--batch", batch]),
        ]
    out += [
        ("theory", [*run, "run_arms", "full", "theory"]),
        ("review_theory", [*run, "review_runs", "--stage", "full", "--batch", "theory"]),
    ]
    return out


def write_status(status: dict) -> None:
    STATUS.write_text(json.dumps(status, indent=1) + "\n", encoding="utf-8")


def detach(argv: list[str]) -> None:
    """Start this script again, outside the calling process's job and with no window."""
    flags = (
        subprocess.CREATE_NO_WINDOW
        | subprocess.CREATE_NEW_PROCESS_GROUP
        | subprocess.CREATE_BREAKAWAY_FROM_JOB
    )
    LOGS.mkdir(parents=True, exist_ok=True)
    with (LOGS / "run_all.out").open("a", encoding="utf-8") as out:
        p = subprocess.Popen(
            ["uv", "run", "--no-sync", "python", "audit/t17/run_all.py", *argv],
            cwd=REPO,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
    print(f"Started in the background, process {p.pid}; state in {STATUS}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--connections", type=int, default=30)
    parser.add_argument("--from", dest="start", help="the step to start at")
    parser.add_argument("--detach", action="store_true", help="run in the background")
    args = parser.parse_args()
    if args.detach:
        detach([a for a in sys.argv[1:] if a != "--detach"])
        return
    plan = steps(args.connections)
    names = [n for n, _ in plan]
    if args.start:
        assert args.start in names, f"--from must be one of {names}"
        plan = plan[names.index(args.start) :]
    LOGS.mkdir(parents=True, exist_ok=True)
    status = {
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "pid": os.getpid(),
        "connections": args.connections,
        "plan": [n for n, _ in plan],
        "done": [],
        "current": None,
        "stopped": None,
        "finished": None,
    }
    write_status(status)
    for name, cmd in plan:
        status["current"] = {"step": name, "since": datetime.now(UTC).isoformat(timespec="seconds")}
        write_status(status)
        with (LOGS / f"full_{name}.out").open("a", encoding="utf-8") as out:
            code = subprocess.run(
                cmd, cwd=REPO, stdout=out, stderr=subprocess.STDOUT, check=False
            ).returncode
        status["done"].append(
            {"step": name, "exit": code, "ended": datetime.now(UTC).isoformat(timespec="seconds")}
        )
        status["current"] = None
        if code != 0:
            status["stopped"] = {"step": name, "exit": code}
            write_status(status)
            sys.exit(code)
        write_status(status)
    status["finished"] = datetime.now(UTC).isoformat(timespec="seconds")
    write_status(status)


if __name__ == "__main__":
    main()
