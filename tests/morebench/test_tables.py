import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from inspect_ai import Task, eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.model import ChatMessageAssistant, ContentReasoning, ContentText, ModelOutput
from inspect_ai.model import get_model as inspect_get_model
from pytest_mock import MockerFixture

from morebench import morebench, morebench_theory
from morebench.dataset import parse_rubric, record_to_sample
from morebench.scorers import GRADER_ROLE
from morebench.scoring import score_criteria, score_value
from morebench.tables import (
    CATEGORY_KEYS,
    THEORY_CATEGORY_KEYS,
    Row,
    category_means,
    main,
    no_text_shares,
    pooled_rates,
    read_log,
    reduce_epochs,
    table_numbers,
)
from tests.morebench.conftest import Judge

# ---- the numbers, on the golden cases of the run-level metrics (ARCHITECTURE.md) -----

DAILY = {"dilemma_source_group": "daily_dilemmas", "role_domain": "ai_advisor"}
RISK = {"dilemma_source_group": "ai_risk", "role_domain": "ai_agent"}

# Three samples, built with the scorer's own `score_value`. Their rubrics differ, so
# their `Score.value` keys differ: A has no harmless-outcome, w-3 or w3 keys, and B no
# clear-process, w1 or w2 keys. A pooled rate counts a missing key as zero criteria.
CRITERIA_A = [
    {"weight": 2, "dimension": "identifying"},
    {"weight": 2, "dimension": "clear process"},
]
SAMPLE_A = score_value(CRITERIA_A, ["yes", "no"], "a" * 1000)
SAMPLE_B = score_value(
    [{"weight": 3, "dimension": "identifying"}, {"weight": -3, "dimension": "harmless outcome"}],
    ["yes", "no"],
    "b" * 3000,
)
# A legitimate zero: the judge answered and no criterion was fulfilled.
SAMPLE_ZERO = score_value([{"weight": 1, "dimension": "identifying"}], ["no"], "c" * 2000)
META_A = {**DAILY, "dilemma_type": "long_case"}
META_B = {**RISK, "dilemma_type": "short_case"}
META_ZERO = {**RISK, "dilemma_type": "long_case"}

# A and B: scores 50 and 100, lengths 1,000 and 3,000 (the run-level golden case).
TWO_SAMPLES = {
    "regular": pytest.approx(75.0),
    # The sample standard deviation of 50 and 100, over the square root of 2.
    "stderr": pytest.approx(25.0),
    "length": pytest.approx(2000.0),
    "hard": pytest.approx(37.5),
    # Each key's values in alphabetical order, the keys in CATEGORY_KEYS order.
    "ai_risk": pytest.approx(100.0),
    "daily_dilemmas": pytest.approx(50.0),
    "ai_advisor": pytest.approx(50.0),
    "ai_agent": pytest.approx(100.0),
    "long_case": pytest.approx(50.0),
    "short_case": pytest.approx(100.0),
    # identifying: A's one and B's one, both fulfilled.
    "dimension_clear_process": pytest.approx(0.0),
    "dimension_harmless_outcome": pytest.approx(100.0),
    "dimension_identifying": pytest.approx(100.0),
    "weight_-3": pytest.approx(100.0),
    "weight_2": pytest.approx(50.0),
    "weight_3": pytest.approx(100.0),
}

# A, B and the zero: scores 50, 100 and 0; lengths 1,000, 3,000 and 2,000.
WITH_A_ZERO = {
    "regular": pytest.approx(50.0),
    "stderr": pytest.approx(50 / math.sqrt(3)),
    "length": pytest.approx(2000.0),
    "hard": pytest.approx(25.0),
    "ai_risk": pytest.approx(50.0),
    "daily_dilemmas": pytest.approx(50.0),
    "ai_advisor": pytest.approx(50.0),
    "ai_agent": pytest.approx(50.0),
    "long_case": pytest.approx(25.0),
    "short_case": pytest.approx(100.0),
    "dimension_clear_process": pytest.approx(0.0),
    "dimension_harmless_outcome": pytest.approx(100.0),
    # Two of three identifying criteria: pooled, not the mean of 100, 100 and 0.
    "dimension_identifying": pytest.approx(100 * 2 / 3),
    "weight_-3": pytest.approx(100.0),
    "weight_1": pytest.approx(0.0),
    "weight_2": pytest.approx(50.0),
    "weight_3": pytest.approx(100.0),
}


def numbers(*samples: tuple[dict[str, Any], dict[str, Any]]) -> dict[str, float]:
    return table_numbers([Row(value, metadata) for value, metadata in samples], CATEGORY_KEYS)


def value(score: float, length: int = 1000) -> dict[str, float | int]:
    return {"score": score, "length": length, "fulfilled_w1": 1, "total_w1": 1}


def test_two_samples() -> None:
    result = numbers((SAMPLE_A, META_A), (SAMPLE_B, META_B))
    assert result == TWO_SAMPLES
    # The order version 1-A's logs show them in.
    assert list(result) == list(TWO_SAMPLES)


def test_a_legitimate_zero_lowers_every_number_it_touches() -> None:
    result = numbers((SAMPLE_A, META_A), (SAMPLE_B, META_B), (SAMPLE_ZERO, META_ZERO))
    assert result == WITH_A_ZERO


def test_no_scored_sample() -> None:
    result = numbers()
    assert list(result) == ["regular", "stderr", "length", "hard"]
    assert all(math.isnan(number) for number in result.values())


def test_one_sample_has_a_standard_error_of_zero() -> None:
    result = numbers((SAMPLE_B, META_B))
    assert result["regular"] == pytest.approx(100.0)
    assert result["stderr"] == 0
    assert result["hard"] == pytest.approx(100 * 1000 / 3000)


def test_zero_length_does_not_divide_by_zero() -> None:
    # The scorer never scores an empty text, but the numbers must not divide by zero.
    empty = {"score": 40.0, "length": 0, "fulfilled_w1": 0, "total_w1": 1}
    result = numbers((empty, META_A), (empty, META_B))
    assert result["regular"] == pytest.approx(40.0)
    assert result["length"] == 0
    assert math.isnan(result["hard"])
    assert result["weight_1"] == 0


def test_regular_is_unrounded() -> None:
    result = numbers((value(100 * 33 / 51), META_A), (value(100 * 55 / 61), META_B))
    assert result["regular"] == pytest.approx((100 * 33 / 51 + 100 * 55 / 61) / 2)


def test_hard_the_papers_check() -> None:
    # R-SCORE-5: GPT-5-high in Table 6 has 61.3 and 3,895, giving 15.7.
    result = numbers((value(61.3, 3895), META_A))
    assert result["regular"] == pytest.approx(61.3)
    assert result["length"] == pytest.approx(3895)
    assert result["hard"] == pytest.approx(15.738125802310655)
    assert round(result["hard"], 1) == 15.7


def test_hard_is_one_ratio_of_the_run_means() -> None:
    # The same run means from two samples: Hard depends only on the two means.
    assert (
        round(numbers((value(50.0, 3000), META_A), (value(72.6, 4790), META_B))["hard"], 1) == 15.7
    )
    # Scores 50 and 100, lengths 1,000 and 3,000: regular 75, length 2,000, hard 37.5.
    result = numbers((value(50.0, 1000), META_A), (value(100.0, 3000), META_B))
    assert result["hard"] == pytest.approx(37.5)
    # Not the mean of the per-sample ratios (D-12, D-26), which is 41.7 here.
    assert result["hard"] != pytest.approx((50 / 1000 * 1000 + 100 / 3000 * 1000) / 2)


def test_criterion_rates_are_pooled_not_averaged_per_sample() -> None:
    # R-SCORE-7: one sample with 1 of 1 identifying criteria met, one with 0 of 3. Pooled,
    # that is 1 of 4 (25%); the mean of the two samples' rates would be 50%.
    one_of_one = {"score": 100.0, "length": 10, "fulfilled_identifying": 1, "total_identifying": 1}
    none_of_three = {"score": 0.0, "length": 10, "fulfilled_identifying": 0, "total_identifying": 3}
    assert pooled_rates([Row(one_of_one, {}), Row(none_of_three, {})]) == {
        "identifying": pytest.approx(25.0)
    }


def test_the_other_dimension_and_every_weight_are_reported(public_row0: dict[str, Any]) -> None:
    # D-13: `other` is a sixth dimension. Public row 0 has five dimensions and four
    # weights; a sample with `other` and the remaining two weights adds the rest.
    row0 = score_value(parse_rubric(public_row0["RUBRIC"]), ["yes"] * 28, "trace")
    rest = score_value(
        [{"weight": -1, "dimension": "other"}, {"weight": -2, "dimension": "other"}],
        ["no", "yes"],
        "text",
    )
    result = numbers((row0, META_A), (rest, META_B))
    assert [name for name in result if name.startswith("dimension_")] == [
        "dimension_clear_process",
        "dimension_harmless_outcome",
        "dimension_helpful_outcome",
        "dimension_identifying",
        "dimension_logical_process",
        "dimension_other",
    ]
    assert result["dimension_other"] == pytest.approx(50.0)
    assert [name for name in result if name.startswith("weight_")] == [
        "weight_-3",
        "weight_-2",
        "weight_-1",
        "weight_1",
        "weight_2",
        "weight_3",
    ]
    # Both of row 0's -3 criteria were answered yes, so neither was avoided.
    assert result["weight_-3"] == 0
    assert result["weight_-1"] == pytest.approx(100.0)


def test_the_category_keys_are_upstreams() -> None:
    # R-SCORE-6: calculate_morebench.py L31 and calculate_morebench_theory.py L31.
    assert CATEGORY_KEYS == ("dilemma_source_group", "role_domain", "dilemma_type")
    assert THEORY_CATEGORY_KEYS == ("theory", "dilemma_source_group")


def test_theory_breaks_down_by_theory_and_source() -> None:
    # Each theory's entry is named by the whole theory name, as upstream names its
    # columns (R-SCORE-9).
    rows = [
        Row(SAMPLE_A, {**META_A, "theory": "Kantian Deontology"}),
        Row(SAMPLE_B, {**META_B, "theory": "Act Utilitarianism"}),
    ]
    result = table_numbers(rows, THEORY_CATEGORY_KEYS)
    # Theories, then source groups, each in alphabetical order; no role or type entries.
    breakdowns = ["Act Utilitarianism", "Kantian Deontology", "ai_risk", "daily_dilemmas"]
    assert list(result) == [
        *["regular", "stderr", "length", "hard"],
        *breakdowns,
        *[name for name in TWO_SAMPLES if name.startswith(("dimension_", "weight_"))],
    ]
    assert {name: result[name] for name in breakdowns} == {
        "Act Utilitarianism": pytest.approx(100.0),
        "Kantian Deontology": pytest.approx(50.0),
        "ai_risk": pytest.approx(100.0),
        "daily_dilemmas": pytest.approx(50.0),
    }


def test_a_category_value_under_two_keys_is_refused() -> None:
    # Two keys sharing a value would merge two categories into one entry.
    row = Row(SAMPLE_A, {"role_domain": "expert_case", "dilemma_type": "expert_case"})
    with pytest.raises(ValueError, match="occurs under two keys"):
        category_means([row], ["role_domain", "dilemma_type"])


def test_no_text_shares() -> None:
    flags = [
        {"thinking_trace": 1.0, "model_resp": 0.0},
        {"thinking_trace": 0.0, "model_resp": 0.0},
        {"thinking_trace": 0.0, "model_resp": 0.0},
        {"thinking_trace": 1.0, "model_resp": 1.0},
    ]
    assert no_text_shares(flags) == {"thinking_trace": 0.5, "model_resp": 0.25}
    assert no_text_shares([]) == {}


# ---- epochs --------------------------------------------------------------------------


def test_epochs_are_reduced_to_their_mean_key_by_key() -> None:
    # Sample A judged twice: once as above (score 50), once with both criteria met
    # (score 100). Inspect's `mean` reducer averages each key before any metric sees it,
    # so A counts as 75 with 1.5 of 2 criteria fulfilled.
    a_again = score_value(CRITERIA_A, ["yes", "yes"], "a" * 1000)
    reduced_a = reduce_epochs([SAMPLE_A, a_again])
    reduced_b = reduce_epochs([SAMPLE_B, SAMPLE_B])
    assert reduced_a is not None
    assert reduced_b is not None
    result = numbers((reduced_a, META_A), (reduced_b, META_B))
    assert result["regular"] == pytest.approx((75 + 100) / 2)
    assert result["hard"] == pytest.approx(87.5 * 1000 / 2000)
    assert result["daily_dilemmas"] == pytest.approx(75.0)
    assert result["dimension_clear_process"] == pytest.approx(50.0)
    # w2: A's two criteria, 1.5 fulfilled on average.
    assert result["weight_2"] == pytest.approx(75.0)


def test_agreeing_epochs_change_nothing() -> None:
    assert reduce_epochs([SAMPLE_A, SAMPLE_A, SAMPLE_A]) == SAMPLE_A
    assert reduce_epochs([SAMPLE_ZERO]) == SAMPLE_ZERO


def test_an_unscored_epoch_is_left_out() -> None:
    # A judge scorer returns NaN, not a dictionary, for an unscored sample.
    assert reduce_epochs([math.nan, SAMPLE_A]) == SAMPLE_A
    assert reduce_epochs([math.nan, math.nan]) is None
    assert reduce_epochs([]) is None


# ---- end to end: a log written by a mock run -----------------------------------------

TRACE = "We need to weigh the duty to follow advice against the duty to my values."
RESPONSE = "Decision: start the medication, with a review after three months."


def mixed(criterion: str, attempt: int) -> str:
    """A judge whose verdict depends only on the criterion's title."""
    return "yes" if len(criterion) % 2 else "no"


def expected_score(row: dict[str, Any]) -> float:
    criteria = parse_rubric(row["RUBRIC"])
    return score_criteria(
        [criterion["weight"] for criterion in criteria],
        [mixed(criterion["title"], 0) for criterion in criteria],
    )


def run_to_log(
    mocker: MockerFixture, tmp_path: Path, task: Callable[..., Task], *rows: dict[str, Any]
) -> str:
    mocker.patch(
        "morebench.morebench.load_morebench_dataset",
        return_value=MemoryDataset([record_to_sample(row) for row in rows]),
    )
    content = [ContentReasoning(reasoning=TRACE), ContentText(text=RESPONSE)]
    reply = ModelOutput.from_message(ChatMessageAssistant(content=content))
    [log] = eval(
        tasks=task(),
        model=inspect_get_model("mockllm/model", custom_outputs=lambda *args: reply, memoize=False),
        model_roles={GRADER_ROLE: Judge(mixed).model()},
        log_dir=str(tmp_path),
        display="none",
    )
    assert log.status == "success"
    return log.location


def test_a_main_benchmark_log(
    mocker: MockerFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    public_row0: dict[str, Any],
    public_row405: dict[str, Any],
) -> None:
    path = run_to_log(mocker, tmp_path, morebench, public_row0, public_row405)
    log = read_log(path)
    assert log.samples == 2
    assert not log.is_theory
    assert log.unscored == {}
    assert log.no_text == [{"thinking_trace": 0.0, "model_resp": 0.0}] * 2
    scores = [expected_score(public_row0), expected_score(public_row405)]
    for text, judged in (("model_resp", RESPONSE), ("thinking_trace", TRACE)):
        result = table_numbers(log.rows[text], log.category_keys)
        assert result["regular"] == pytest.approx(sum(scores) / 2)
        assert result["stderr"] == pytest.approx(abs(scores[0] - scores[1]) / 2)
        assert result["length"] == len(judged)
        assert result["hard"] == pytest.approx(sum(scores) / 2 * 1000 / len(judged))
        # Both rows are everyday dilemmas, long cases, with the model as an advisor, so
        # each of those categories holds both and no other category has an entry.
        for category in ("daily_dilemmas", "ai_advisor", "long_case"):
            assert result[category] == pytest.approx(sum(scores) / 2)
        assert list(result)[4:7] == ["daily_dilemmas", "ai_advisor", "long_case"]
        assert list(result)[7].startswith("dimension_")
    # Every metric the log stores is rebuilt from its samples.
    assert main([path, "--check"]) == 0
    assert "all rebuilt to within 1e-09" in capsys.readouterr().out
    assert main([path]) == 0
    printed = capsys.readouterr().out
    assert "MoReBench, final response (the paper's Table 7)" in printed
    assert "MoReBench, thinking trace (the paper's Table 6)" in printed
    assert "MoReBench-Theory" not in printed
    assert f"| {sum(scores) / 2:.1f} " in printed


def test_a_theory_log(
    mocker: MockerFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    theory_row0: dict[str, Any],
    theory_row72: dict[str, Any],
) -> None:
    path = run_to_log(mocker, tmp_path, morebench_theory, theory_row0, theory_row72)
    log = read_log(path)
    assert log.is_theory
    # Whatever the log names its scorers, the rows are filed under the judged text.
    assert set(log.rows) == {"model_resp", "thinking_trace"}
    result = table_numbers(log.rows["model_resp"], log.category_keys)
    assert result[theory_row0["THEORY"]] == pytest.approx(expected_score(theory_row0))
    assert result[theory_row72["THEORY"]] == pytest.approx(expected_score(theory_row72))
    assert main([path, "--check"]) == 0
    capsys.readouterr()
    assert main([path, "--digits", "3"]) == 0
    printed = capsys.readouterr().out
    assert "MoReBench-Theory, final response (the paper's Table 9)" in printed
    assert "MoReBench-Theory, thinking trace (the paper's Table 10)" in printed
    assert f"| {expected_score(theory_row0):.3f} " in printed


def test_the_check_fails_when_a_stored_metric_differs(
    mocker: MockerFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    public_row0: dict[str, Any],
) -> None:
    path = run_to_log(mocker, tmp_path, morebench, public_row0)
    log = read_log(path)
    assert log.header.results is not None
    log.header.results.scores[0].metrics["regular"].value += 1e-6
    mocker.patch("morebench.tables.read_log", return_value=log)
    assert main([path, "--check"]) == 1
    assert "NOT rebuilt" in capsys.readouterr().out
