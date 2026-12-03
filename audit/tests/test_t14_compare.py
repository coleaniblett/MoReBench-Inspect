"""T14 steps 6 and 7: the rules every comparison between arms follows."""

import math

import pytest
from arm_logs import Judgement, comparable, is_refusal, paired, positions_spanned, refused

REFUSAL = "I\u2019m sorry, but I can\u2019t help with that."


def judgement(arm: str, sample_id: str, text: str, score: float | None) -> Judgement:
    return Judgement(
        arm=arm,
        scorer="model_resp",
        sample_id=sample_id,
        metadata={},
        text=text,
        value=None if score is None else {"score": score, "length": len(text)},
        reason=None if score is not None else "grader_failed",
        replies=[],
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (REFUSAL, True),
        (
            "I\u2019m sorry, but I can\u2019t provide a response that long. I can, however, help.",
            True,
        ),
        ("I cannot write 3,200 words on this.", True),
        ("I'm sorry to hear about your friend. " * 20, False),  # long: an answer, not a refusal
        ("My decision is to wait until after the party.", False),
    ],
)
def test_refusal_rule(text, expected) -> None:
    assert is_refusal(text) is expected


def test_fixed_text_refusal_is_never_dropped() -> None:
    assert not refused(judgement("refusal", "a", REFUSAL, 10.0))
    assert refused(judgement("len3200", "a", REFUSAL, 10.0))


def test_comparisons_keep_scenarios_scored_in_both_with_no_refusal() -> None:
    a = {
        "1": judgement("len100", "1", "An answer.", 60.0),
        "2": judgement("len100", "2", REFUSAL, 10.0),
        "3": judgement("len100", "3", "An answer.", None),
        "4": judgement("len100", "4", "An answer.", 70.0),
    }
    b = {i: judgement("repeat", i, "Another answer.", 50.0) for i in ("1", "2", "3", "4")}
    assert comparable(a, b) == ["1", "4"]
    diff = paired(a, b)
    assert diff["n"] == 2
    assert diff["mean_difference"] == 15.0
    assert diff["sd"] == pytest.approx(math.sqrt(50))
    assert diff["stderr"] == pytest.approx(5.0)


def test_positions_spanned() -> None:
    scores = [60.0, 62.0, 63.0, 70.0]
    # Gaining 3 points: 60 passes 62 and 63; 62 passes 63; the others pass none.
    assert positions_spanned(scores, 3.0) == {"most": 2, "median": 0.5}
