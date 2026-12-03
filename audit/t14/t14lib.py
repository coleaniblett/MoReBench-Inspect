"""Shared paths and helpers for the T14 audit runs, in `audit/t14/`.

Every T14 script runs from the repo root, for example:

    uv run python audit/t14/subset.py

The scripts reuse `audit/scripts/common.py` (the 2026-11-23 log paths, the judge-reply
categories and the one-line-refusal pattern), and score only through the port's own
functions.
"""

import csv
import json
import sys
from pathlib import Path
from typing import Any

T14 = Path(__file__).resolve().parent
AUDIT = T14.parent
REPO = AUDIT.parent
DATA = T14 / "data"
FIGURES = AUDIT / "figures"
# New run logs, and the texts copied out of the 2026-11-23 log to feed the arms. Both
# stay under the git-ignored `logs/`, so no model output is committed.
LOGS = REPO / "logs" / "t14"
INPUTS = LOGS / "inputs"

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
    "REPO",
    "T11_MAIN",
    "T14",
    "Judged",
    "category",
    "is_no_verdict",
    "is_one_line_refusal",
    "load_judged",
    "paper_table",
    "read_json",
    "write_csv",
    "write_json",
]


def write_json(name: str, command: str, payload: dict[str, Any]) -> Path:
    """Write `payload` to `audit/t14/data/<name>`, led by the command that rebuilds it."""
    path = DATA / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"command": command, **payload}, indent=1, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
    return path


def read_json(name: str) -> dict[str, Any]:
    """Read a data file that `write_json` wrote."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def write_csv(name: str, rows: list[dict[str, Any]]) -> Path:
    """Write `rows` to `audit/t14/data/<name>`, with the first row's keys as the header."""
    path = DATA / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path
