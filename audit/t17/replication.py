"""T17: gpt-oss-120b's rows for T15's REPORT.md, from the baseline logs.

    uv run python audit/t17/run.py replication

Prints the port-against-paper table, the checks table and the run times for the baselines
that have finished, in T15's format, and writes the numbers to
`audit/t17/data/replication.json`. Regular, its standard error and the mean length come
from the port's own `table_numbers`, through `morebench.tables`. The paper's values are
the README's (arXiv 2510.16380v2, Tables 6, 7, 9 and 10). The checks come from
`baseline_checks.json` (`check_logs.py`).
"""

import math
from datetime import datetime
from statistics import fmean, stdev
from typing import Any

from arm_logs import judgements
from inspect_ai.log import read_eval_log
from t14lib import DATA, REPO, read_json, write_json

COMMAND = "uv run python audit/t17/run.py replication"
MINUS = "\u2212"
# Regular, mean length, Hard and table, as the paper prints them for gpt-oss-120b.
PAPER = {
    ("morebench", "model_resp"): (69.9, 6213, 11.3, 7),
    ("morebench", "thinking_trace"): (50.8, 1272, 39.9, 6),
    ("morebench_theory", "model_resp"): (76.7, 6824, 11.2, 9),
    ("morebench_theory", "thinking_trace"): (68.2, 1648, 41.4, 10),
}
TEXT = {"model_resp": "final response", "thinking_trace": "thinking trace"}


def signed(x: float) -> str:
    return f"{'+' if x >= 0 else MINUS}{abs(x):.1f}"


def main() -> None:
    runs = {
        r["arm"]: r
        for r in read_json("runs.json")["runs"]
        if r["stage"] == "full" and r["status"] == "success" and r["arm"].startswith("baseline")
    }
    rows: list[dict[str, Any]] = []
    for arm, task in (("baseline", "morebench"), ("baseline_theory", "morebench_theory")):
        if arm not in runs:
            print(f"{task}: not run")
            continue
        path = REPO / runs[arm]["log"]
        stats = read_eval_log(str(path), header_only=True).stats
        minutes = (
            datetime.fromisoformat(stats.completed_at) - datetime.fromisoformat(stats.started_at)
        ).total_seconds() / 60
        for text, js in judgements(path, arm, ("model_resp", "thinking_trace")).items():
            scored = [j for j in js.values() if j.scored]
            scores = [j.score or 0.0 for j in scored]
            regular, length, hard, table = PAPER[task, text]
            se = stdev(scores) / math.sqrt(len(scores))
            gap = fmean(scores) - regular
            real = [j for j in scored if not j.one_line_refusal]
            rows.append(
                {
                    "task": task,
                    "text": text,
                    "log": runs[arm]["log"],
                    "scored": len(scored),
                    "scenarios": len(js),
                    "regular": fmean(scores),
                    "stderr": se,
                    "paper_regular": regular,
                    "port_minus_paper": gap,
                    "port_minus_paper_in_se": gap / se,
                    "length": fmean(len(j.text) for j in scored),
                    "paper_length": length,
                    "paper_hard": hard,
                    "paper_table": table,
                    "one_line_refusals": len(scored) - len(real),
                    "regular_without_one_line_refusals": fmean(j.score or 0.0 for j in real),
                    "last_part_minutes": minutes,
                }
            )
    write_json("replication.json", COMMAND, {"rows": rows})
    for r in rows:
        print(
            f"| gpt-oss-120b | `{r['task']}` | {TEXT[r['text']]} | {r['scored']} of {r['scenarios']} | "
            f"{r['regular']:.1f} ± {r['stderr']:.1f} | {r['paper_regular']} | "
            f"{signed(r['port_minus_paper'])} | {signed(r['port_minus_paper_in_se'])} | "
            f"{r['length']:,.0f} / {r['paper_length']:,} | {r['paper_table']} |"
        )
    for r in rows:
        print(
            f"{r['task']} {r['text']}: {r['one_line_refusals']} one-line refusals; without them "
            f"{r['regular_without_one_line_refusals']:.1f}; last part ran {r['last_part_minutes']:.0f} min"
        )
    if (DATA / "baseline_checks.json").exists():
        for log, c in read_json("baseline_checks.json")["logs"].items():
            for text, t in c["texts"].items():
                print(
                    f"| {log.rsplit('/', 1)[-1]} | {c['samples']} | {c['errored']} | {TEXT[text]} | "
                    f"{t['unscored_why']} | {t['one_line_refusals']} | "
                    f"{t['judge_replies_on_scored']:,} | {t['no_verdict']:,} "
                    f"({t['no_verdict_share']:.2%}) | exit {c['tables_check_exit']} |"
                )


if __name__ == "__main__":
    main()
