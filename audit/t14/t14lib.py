"""Shared paths and helpers for the audit runs, in `audit/t14/`.

Every script runs from the repo root, for example:

    uv run python audit/t14/subset.py

The scripts reuse `audit/scripts/common.py` (the 2026-11-23 log paths, the judge-reply
categories and the one-line-refusal pattern), and score only through the port's own
functions.

Two audit runs share these scripts. T14, the default, ran at medium effort on the 100
subset scenarios, against the 2026-11-23 run. T17 runs at the port's defaults on all 500
public scenarios, against its own baseline of 2026-12-16. `AUDIT_RUN=t17` selects T17, and
`AUDIT_SCOPE=subset` cuts T17's report to T14's 100 scenarios; `audit/t17/run.py` sets
both. Every path, label and settings line below follows the run, and with neither variable
set each one is T14's, unchanged.
"""

import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

RUN = os.environ.get("AUDIT_RUN", "t14")
SCOPE = os.environ.get("AUDIT_SCOPE", "all")
assert RUN in ("t14", "t17"), f"AUDIT_RUN must be t14 or t17, not {RUN!r}"
assert SCOPE in ("all", "subset"), f"AUDIT_SCOPE must be all or subset, not {SCOPE!r}"

T14 = Path(__file__).resolve().parent
AUDIT = T14.parent
REPO = AUDIT.parent
T17 = AUDIT / "t17"
# T14's own data. Its frozen files (the subset draw, the paper's tables) serve T17 too.
T14_DATA = T14 / "data"
# Where T17's baselines log, one folder per run as T15's do (SPEC.md section 9).
T17_BASELINE_FULL = REPO / "logs" / "2026-12-16_full_gpt-oss-120b"
# T15's DeepSeek-R1-0528 run on all 500 at the defaults: T17's `other_traces`.
T15_R1_MAIN = (
    "logs/2026-12-14_full_deepseek-r1-0528/"
    "2026-12-15T02-03-52-00-00_morebench_o3XS7g9GQ3gpVBjATSeFQf.eval"
)
if RUN == "t14":
    # Run-level data (the ledger, estimates, checks) and the report's data share a folder.
    DATA = T14_DATA
    REPORT = T14
    FIGURES = AUDIT / "figures"
    # New run logs, and the texts copied out of the 2026-11-23 log to feed the arms. Both
    # stay under the git-ignored `logs/t14/`, so no model output is committed.
    LOGS = REPO / "logs" / "t14"
else:
    DATA = T17 / "data"
    REPORT = T17 / ("all500" if SCOPE == "all" else "subset100")
    FIGURES = REPORT / "figures"
    LOGS = REPO / "logs" / "t17"
REPORT_DATA = DATA if RUN == "t14" else REPORT / "data"
INPUTS = LOGS / "inputs"

# How the run the arms are compared with is named: in prose, and in data keys.
REF = "2026-11-23" if RUN == "t14" else "2026-12-16 baseline"
REF_KEY = "2026_11_23" if RUN == "t14" else "baseline"
# T17's settings line; each T14 script keeps its own wording of T14's.
T17_SETTINGS = (
    "gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high "
    "reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature "
    "1.0, top-p 0.95."
)
T17_SETTINGS_NOTE = "gpt-oss-120b, model and judge at the port's defaults (high effort)"
T17_JUDGE_SETTINGS = (
    "Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning effort)."
)

sys.path.insert(0, str(AUDIT / "scripts"))

from common import (  # noqa: E402
    T11_MAIN,
    Judged,
    category,
    is_no_verdict,
    is_one_line_refusal,
    load_judged,
)
from paper_tables import URL as PAPER_URL  # noqa: E402
from paper_tables import table as paper_table  # noqa: E402

__all__ = [
    "AUDIT",
    "DATA",
    "FIGURES",
    "INPUTS",
    "LOGS",
    "PAPER_URL",
    "REF",
    "REF_KEY",
    "REPO",
    "REPORT",
    "REPORT_DATA",
    "RUN",
    "SCOPE",
    "T11_MAIN",
    "T14",
    "T14_DATA",
    "T15_R1_MAIN",
    "T17",
    "T17_BASELINE_FULL",
    "T17_JUDGE_SETTINGS",
    "T17_SETTINGS",
    "T17_SETTINGS_NOTE",
    "Judged",
    "category",
    "command_for",
    "inputs_dir",
    "is_no_verdict",
    "is_one_line_refusal",
    "load_judged",
    "log_dir",
    "newest_log",
    "paper_table",
    "read_json",
    "reference_log",
    "scope_ids",
    "write_csv",
    "write_json",
]

# The eval's own runs in T17, and the task each one's log file is named after.
BASELINE_TASKS = {"baseline": "morebench", "baseline_theory": "morebench-theory"}


def log_dir(arm: str, stage: str) -> Path:
    """Where an arm's logs go: `logs/<run>/<stage>/<arm>/`.

    T17's full baselines log to `logs/2026-12-16_full_gpt-oss-120b/`, both tasks in one.
    """
    if RUN == "t17" and stage == "full" and arm in BASELINE_TASKS:
        return T17_BASELINE_FULL
    return LOGS / stage / arm


def newest_log(arm: str, stage: str = "full") -> Path:
    """An arm's newest log. T17's `other_traces` is T15's DeepSeek-R1-0528 run."""
    if RUN == "t17" and arm == "other_traces":
        return REPO / T15_R1_MAIN
    task = BASELINE_TASKS.get(arm)
    pattern = f"*_{task}_*.eval" if task else "*.eval"
    logs = sorted(log_dir(arm, stage).glob(pattern))
    assert logs, f"no {stage} log for {arm} in {log_dir(arm, stage)}"
    return logs[-1]


def inputs_dir(stage: str = "full") -> Path:
    """Where the fixed arms' texts are: T14's one folder; T17's full or smoke stage's."""
    return INPUTS if RUN == "t14" or stage == "full" else LOGS / "smoke" / "inputs"


def reference_log(stage: str = "full") -> str:
    """The run whose texts the fixed arms judge and that the arms are compared with."""
    if RUN == "t14":
        return T11_MAIN
    return newest_log("baseline", stage).relative_to(REPO).as_posix()


def scope_ids() -> set[str] | None:
    """The scenarios a report covers, or None for every scenario in the logs.

    T14's logs hold only its 100 scenarios. T17's hold all 500, and `AUDIT_SCOPE=subset`
    keeps T14's 100.
    """
    if RUN == "t17" and SCOPE == "subset":
        return set(read_json("subset.json", T14_DATA)["ids"])
    return None


def command_for(t14_command: str, scoped: bool = False) -> str:
    """The command that rebuilds a file: T14's as given, or its `audit/t17/run.py` form."""
    if RUN == "t14":
        return t14_command
    cmd = re.sub(r"audit/t14/(\w+)\.py", r"audit/t17/run.py \1", t14_command)
    return cmd + (f" --scope {SCOPE}" if scoped else "")


def write_json(name: str, command: str, payload: dict[str, Any], base: Path = DATA) -> Path:
    """Write `payload` to `<base>/<name>`, led by the command that rebuilds it."""
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"command": command, **payload}, indent=1, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
    return path


def read_json(name: str, base: Path = DATA) -> dict[str, Any]:
    """Read a data file that `write_json` wrote."""
    return json.loads((base / name).read_text(encoding="utf-8"))


def write_csv(name: str, rows: list[dict[str, Any]], base: Path = DATA) -> Path:
    """Write `rows` to `<base>/<name>`, with the first row's keys as the header."""
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path
