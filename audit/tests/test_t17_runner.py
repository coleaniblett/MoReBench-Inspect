"""T17: the runner sends the brief's flags, keeps T14's guard and adds the key's balance.

`t14lib` reads the run setting when it is imported, and the other tests import it at
T14's, so T17's runner is read in a fresh interpreter with `AUDIT_RUN=t17`. No model or
network call is made.
"""

import json
import os
import subprocess
import sys

import pytest
from conftest import REPO

PROBE = """
import json
from pathlib import Path
import run_arms as r
log = Path(r.REPO) / "logs" / "t17" / "x"
print(json.dumps({
    "cap": r.CAP,
    "batches": {k: list(v) for k, v in r.BATCHES.items()},
    "flags": r.flags("len400"),
    "flags_60": r.flags("echo", 60),
    "baseline": r.command("baseline", None, log),
    "theory": r.command("baseline_theory", None, log),
    "theory_smoke": r.command("baseline_theory", None, log, "smoke"),
    "echo_smoke": r.command("echo", ["a"], log, "smoke", 60),
    "retry": r.retry_command(log / "a.eval", log),
    "retry_60": r.retry_command(log / "a.eval", log, 60),
    "nothing_run": r.unfinished([]),
    "guard_ok": r.guard(10.0, from_key=105.0, from_logs=105.0, balance=20.0),
    "guard_balance": r.guard(10.0, from_key=105.0, from_logs=105.0, balance=19.9),
    "guard_cap": r.guard(10.0, from_key=105.1, from_logs=105.0, balance=100.0),
}))
"""


@pytest.fixture(scope="module")
def t17() -> dict:
    env = {**os.environ, "AUDIT_RUN": "t17", "AUDIT_SCOPE": "all", "PYTHONPATH": ""}
    path = os.pathsep.join([str(REPO / "audit" / "t14"), str(REPO / "audit" / "t17")])
    out = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path[:0] = {path.split(os.pathsep)!r}\n{PROBE}"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


BRIEF = [
    "--model", "openrouter/openai/gpt-oss-120b",
    "--temperature", "1.0",
    "--top-p", "0.95",
    "--max-connections", "30",
    "--retry-on-error", "3",
    "--fail-on-error", "0.05",
]  # fmt: skip


def test_flags_are_the_briefs_with_no_effort_and_no_judge_flag(t17) -> None:
    assert t17["flags"] == BRIEF
    assert not any("effort" in f or f == "--model-role" for f in t17["flags"])


def test_more_connections_changes_only_the_connections(t17) -> None:
    changed = [(a, b) for a, b in zip(BRIEF, t17["flags_60"], strict=True) if a != b]
    assert changed == [("30", "60")]


def test_baselines_are_the_eval_with_both_texts_judged_on_every_scenario(t17) -> None:
    assert t17["baseline"][:5] == [
        "inspect",
        "eval",
        "morebench/morebench",
        "-T",
        "scorer=both",
    ]
    assert t17["theory"][2:5] == ["morebench/morebench_theory", "-T", "scorer=both"]
    for cmd in (t17["baseline"], t17["theory"]):
        assert "--sample-id" not in cmd
        assert "--limit" not in cmd
        assert cmd[5 : 5 + len(BRIEF)] == BRIEF
    assert t17["theory_smoke"][-4:-2] == ["--limit", "3"]


def test_fixed_arms_read_the_smoke_texts_at_the_smoke_stage(t17) -> None:
    cmd = t17["echo_smoke"]
    assert cmd[2:7] == ["audit/t14/arms.py@t14_fixed", "-T", "arm=echo", "-T", "stage=smoke"]


def test_batches_are_the_briefs_order(t17) -> None:
    # The brief's $90, raised by the owner to $110 and then $125.
    assert t17["cap"] == 125.0
    assert t17["batches"] == {
        "baseline": ["baseline"],
        "answers": ["repeat", "list", "summary", "echo", "refusal", "key"],
        "length": ["len100", "len200", "len400", "len800", "len1600", "len3200"],
        "cuts": ["rejudge", "cut25", "cut50", "cut75"],
        "fence": ["trace_fenced", "resp_fenced", "r1_trace_fenced"],
        "theory": ["baseline_theory"],
    }
    arms = [a for b in t17["batches"].values() for a in b]
    assert "other_traces" not in arms


def test_guard_stops_before_the_cap_or_the_keys_balance(t17) -> None:
    # $105 so far and a $10 estimate: 105 + 2 x 10 fits the $125 cap and a $20 balance.
    assert t17["guard_ok"] == [10.0, 105.0, True]
    # Twice the estimate must fit in what is left on the key.
    assert t17["guard_balance"][2] is False
    # Total plus twice the estimate may not pass the cap.
    assert t17["guard_cap"][2] is False


def test_a_cut_off_arm_is_resumed_with_every_setting_from_its_log(t17) -> None:
    retry = ["inspect", "eval-retry", "logs/t17/x/a.eval"]
    assert t17["retry"] == [*retry, "--log-dir", "logs/t17/x"]
    assert t17["retry_60"] == [*retry, "--max-connections", "60", "--log-dir", "logs/t17/x"]
    assert t17["nothing_run"] == [None, 1.0, False]
