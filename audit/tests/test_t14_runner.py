"""T14 step 5: the runner sends the 2026-11-23 flags and stops before the cap."""

import shlex

import pytest
from conftest import REPO
from run_arms import (
    BATCHES,
    CAP,
    FLAGS,
    MODEL,
    OTHER_MODEL,
    OTHER_PRICE,
    OTHER_TEMPERATURE,
    command,
    cost,
    flags,
    guard,
)


def readme_command() -> list[str]:
    """The 2026-11-23 run's command, as the README's Evaluation Report gives it."""
    readme = (REPO / "src" / "morebench" / "README.md").read_text(encoding="utf-8")
    [line] = [x for x in readme.splitlines() if "--retry-on-error 3" in x and "--model-role" in x]
    return shlex.split(line)


def test_flags_are_the_2026_11_23_flags_in_order() -> None:
    words = readme_command()
    start = words.index("--model")
    assert words[start : start + len(FLAGS)] == FLAGS


def test_other_traces_changes_only_the_model_and_its_temperature() -> None:
    other = flags("other_traces")
    changed = [(a, b) for a, b in zip(FLAGS, other, strict=True) if a != b]
    assert changed == [(MODEL, OTHER_MODEL), ("1.0", OTHER_TEMPERATURE)]
    assert other[other.index("--temperature") + 1] == "0.6"
    assert other[other.index("--top-p") + 1] == "0.95"
    # The judge is the 2026-11-23 judge.
    assert other[other.index("--model-role") + 1] == FLAGS[FLAGS.index("--model-role") + 1]


@pytest.mark.parametrize(
    ("arm", "task"),
    [
        ("echo", ["audit/t14/arms.py@t14_fixed", "-T", "arm=echo"]),
        ("len400", ["audit/t14/arms.py@t14_generate", "-T", "arm=len400"]),
        ("repeat", ["morebench/morebench"]),
        ("other_traces", ["morebench/morebench", "-T", "scorer=both"]),
    ],
)
def test_command(arm, task) -> None:
    cmd = command(arm, ["a", "b"], REPO / "logs" / "t14" / "x")
    assert cmd[:2] == ["inspect", "eval"]
    assert cmd[2 : 2 + len(task)] == task
    assert cmd[2 + len(task) : 2 + len(task) + len(FLAGS)] == flags(arm)
    assert cmd[-4:] == ["--sample-id", "a,b", "--log-dir", "logs/t14/x"]


def test_guard_scales_by_the_billing_rate_and_stops_before_the_cap() -> None:
    # Billed twice the logged cost: a $1 estimate counts as $2.
    billed, total, ok = guard(1.0, from_key=4.0, from_logs=2.0)
    assert (billed, total, ok) == (2.0, 4.0, True)
    # Never scaled below the list price.
    assert guard(1.0, from_key=1.0, from_logs=2.0)[0] == 1.0
    assert guard(1.0, from_key=0.0, from_logs=0.0) == (1.0, 0.0, True)
    # Total plus twice the billed estimate may reach the cap but not pass it.
    assert guard(1.0, from_key=CAP - 2.0, from_logs=0.0)[2]
    assert not guard(1.01, from_key=CAP - 2.0, from_logs=0.0)[2]


def test_cost_prices_each_model_at_its_own_price() -> None:
    prices = {"list": {"input": 0.05, "output": 0.25}}
    tokens = {
        MODEL: {"prompt_tokens": 2_000_000, "output_tokens": 1_000_000, "reasoning_tokens": 0},
        OTHER_MODEL: {
            "prompt_tokens": 1_000_000,
            "output_tokens": 1_000_000,
            "reasoning_tokens": 0,
        },
    }
    expected = 2 * 0.05 + 0.25 + OTHER_PRICE["input"] + OTHER_PRICE["output"]
    assert cost(tokens, prices)["list"] == pytest.approx(expected)


def test_earlier_batches_keep_their_arms_and_the_follow_up_has_its_own() -> None:
    assert BATCHES["fixed"] == ("refusal", "echo", "cut25", "cut50", "cut75", "rejudge")
    assert BATCHES["trace"] == ("trace_fenced",)
    assert BATCHES["fence2"] == ("resp_fenced", "r1_trace_fenced")
