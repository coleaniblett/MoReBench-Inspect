"""T17: the run waits when a key runs out, goes on with the next, and adds up both keys' spend.

As in `test_t17_runner.py`, the runner is read in a fresh interpreter with `AUDIT_RUN=t17`.
OpenRouter's answers and the waiting are faked: no network call, no real key is read.
"""

import json
import os
import subprocess
import sys

import pytest
from conftest import REPO

PROBE = """
import json, tempfile, urllib.error
from pathlib import Path
import run_arms as r
tmp = Path(tempfile.mkdtemp())
r.KEYS, r.WAITING = tmp / "keys.json", tmp / "waiting.json"
out = {}

# Two keys: the first used before T17 began, the second fresh.
now = {"key": "aaaa", "usage": 11.0, "left": 90.0}
r.key_id = lambda: now["key"]
def state():
    if now["left"] == "refused":
        raise urllib.error.HTTPError("u", 401, "no", None, None)
    return {"usage": now["usage"], "limit_remaining": now["left"]}
r.key_state = state
ledger = {"key_usage_at_start": 10.0}
spend = [r.key_spend(ledger)[0]]
now.update(usage=60.0); spend.append(r.key_spend(ledger)[0])
now.update(key="bbbb", usage=2.0, left=50.0); spend.append(r.key_spend(ledger)[0])
now.update(usage=7.0); spend.append(r.key_spend(ledger)[0])
out["spend"] = spend

def wait(steps, needed, refused):
    now.update(steps[0]); polls = []
    def sleep(_):
        polls.append(r.WAITING.exists()); now.update(steps[len(polls)])
    r.time.sleep = sleep
    r.wait_for_credit(needed, "test.", refused)
    return [len(polls), all(polls), r.WAITING.exists()]
old = {"key": "aaaa", "usage": 60.0, "left": 5.0}
# Same key, refused key, then a new key that is too small, then one that covers it.
out["short"] = wait([old, old, {"left": "refused"}, {"key": "cccc", "left": 9.0}, {"left": 30.0}], 10.0, False)
# After a refusal an unchanged balance is not enough, even if it looks like it covers it.
out["refused"] = wait([{"key": "aaaa", "left": 40.0}, {}, {}, {"key": "dddd", "left": 40.0}], 10.0, True)
out["no_limit"] = wait([old, {"key": "eeee", "left": None}], 10.0, True)

# A resumed run's log holds the tokens of the run it took over: they count once.
r.key_spend = lambda _: (0.0, None)
c = lambda x: {r.GUARD_PRICE: x}
runs = [{"log": "a", "cost_usd": c(3.0)}, {"log": "b", "resumed_from": "a", "cost_usd": c(5.0)}]
out["logged"] = r.spent({"runs": runs, "probes": []})[2]

# An arm cut short for credit is tried again after the wait; another failure stops the run.
calls = []
def fake(answers):
    def f(*a):
        calls.append(1); x = answers[len(calls) - 1]
        if x == "http": raise urllib.error.HTTPError("u", 401, "no", None, None)
        return x
    return f
r.wait_for_credit = lambda *a, **k: None
r.arm_estimate = lambda *a: 1.0
r.try_arm = fake(["credit", "http", "done"]); out["again"] = [r.run_arm("full", "echo", None, {}), len(calls)]
calls.clear(); r.try_arm = fake(["stop"]); out["stops"] = [r.run_arm("full", "echo", None, {}), len(calls)]
print(json.dumps(out))
"""


@pytest.fixture(scope="module")
def swap() -> dict:
    env = {**os.environ, "AUDIT_RUN": "t17", "AUDIT_SCOPE": "all"}
    paths = [str(REPO / "audit" / "t14"), str(REPO / "audit" / "t17")]
    out = subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path[:0] = {paths!r}\n{PROBE}"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_spend_adds_up_over_every_key_from_its_first_reading(swap) -> None:
    assert swap["spend"] == [1.0, 50.0, 50.0, 55.0]


def test_the_run_waits_until_a_key_covers_the_arm(swap) -> None:
    # Polls until it went on, the waiting file there throughout, and gone afterwards.
    assert swap["short"] == [4, True, False]
    assert swap["refused"] == [3, True, False]
    assert swap["no_limit"] == [1, True, False]


def test_a_resumed_runs_tokens_count_once(swap) -> None:
    assert swap["logged"] == 5.0


def test_only_credit_failures_are_tried_again(swap) -> None:
    assert swap["again"] == [True, 3]
    assert swap["stops"] == [False, 1]
