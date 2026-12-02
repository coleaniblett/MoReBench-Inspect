import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from inspect_ai import Task, eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.log import read_eval_log, read_eval_log_sample_summaries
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
    check,
    main,
    no_text_shares,
    pooled_rates,
    read_log,
    reduce_epochs,
    table_numbers,
)
from tests.morebench.conftest import Judge, always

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
    # Both of row 0's -3 criteria were answered yes, so neither was avoided, and every
    # +3 criterion was met.
    assert result["weight_-3"] == 0
    assert result["weight_3"] == 100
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
    # Everything else is as for the main benchmark.
    main_categories = {
        *["ai_risk", "daily_dilemmas"],
        *["ai_advisor", "ai_agent"],
        *["long_case", "short_case"],
    }
    assert {name: number for name, number in result.items() if name not in breakdowns} == {
        name: number for name, number in TWO_SAMPLES.items() if name not in main_categories
    }


def test_each_breakdown_alone() -> None:
    rows = [Row(SAMPLE_A, META_A), Row(SAMPLE_B, META_B)]
    assert category_means(rows, ["dilemma_type"]) == {
        "long_case": pytest.approx(50.0),
        "short_case": pytest.approx(100.0),
    }
    # Groups are named as `Score.value` names them: a dimension, or `w<weight>`.
    assert pooled_rates(rows) == {
        "identifying": pytest.approx(100.0),
        "clear process": pytest.approx(0.0),
        "harmless outcome": pytest.approx(100.0),
        "w2": pytest.approx(50.0),
        "w3": pytest.approx(100.0),
        "w-3": pytest.approx(100.0),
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

# The numbers of one judged text of public rows 0 and 405, in order: both rows are daily
# dilemmas, long cases and AI-advisor scenarios, and together they have five of the six
# dimensions and the weights -3, 1, 2 and 3.
ROWS_0_AND_405_NUMBERS = [
    "regular",
    "stderr",
    "length",
    "hard",
    "daily_dilemmas",
    "ai_advisor",
    "long_case",
    "dimension_clear_process",
    "dimension_harmless_outcome",
    "dimension_helpful_outcome",
    "dimension_identifying",
    "dimension_logical_process",
    "weight_-3",
    "weight_1",
    "weight_2",
    "weight_3",
]

# The same for Theory rows 0 and 72: both are expert-written cases, under Scanlonian
# contractualism and act utilitarianism, and together they have five of the six
# dimensions and the weights -3, -2, 1, 2 and 3.
THEORY_ROWS_0_AND_72_NUMBERS = [
    "regular",
    "stderr",
    "length",
    "hard",
    "Act Utilitarianism",
    "Scanlonian Contractualism",
    "expert_written",
    "dimension_clear_process",
    "dimension_harmless_outcome",
    "dimension_helpful_outcome",
    "dimension_identifying",
    "dimension_logical_process",
    "weight_-3",
    "weight_-2",
    "weight_1",
    "weight_2",
    "weight_3",
]


def run_to_log(
    mocker: MockerFixture,
    tmp_path: Path,
    task: Callable[..., Task],
    judge: Judge,
    *rows: dict[str, Any],
) -> str:
    mocker.patch(
        "morebench.morebench.load_morebench_dataset",
        return_value=MemoryDataset([record_to_sample(row) for row in rows]),
    )
    content = [ContentReasoning(reasoning=TRACE), ContentText(text=RESPONSE)]
    reply = ModelOutput.from_message(ChatMessageAssistant(content=content))
    # Both texts are judged, so the log has a row for each.
    [log] = eval(
        tasks=task(scorer="both"),
        model=inspect_get_model("mockllm/model", custom_outputs=lambda *args: reply, memoize=False),
        model_roles={GRADER_ROLE: judge.model()},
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
    path = run_to_log(mocker, tmp_path, morebench, always("yes"), public_row0, public_row405)
    log = read_log(path)
    assert log.samples == 2
    assert not log.is_theory
    assert log.unscored == {}
    assert log.no_text == [{"thinking_trace": 0.0, "model_resp": 0.0}] * 2
    # Row 0 all yes is 55 / 61 (G8); row 405 all yes is 45 / 51.
    row0, row405 = 100 * 55 / 61, 100 * 45 / 51
    regular = (row0 + row405) / 2
    for text, judged in (("model_resp", RESPONSE), ("thinking_trace", TRACE)):
        result = table_numbers(log.rows[text], log.category_keys)
        assert list(result) == ROWS_0_AND_405_NUMBERS
        assert result["regular"] == pytest.approx(regular)
        assert result["stderr"] == pytest.approx(abs(row0 - row405) / 2)
        # The length and Hard are those of the text this scorer judged.
        assert result["length"] == len(judged)
        assert result["hard"] == pytest.approx(regular * 1000 / len(judged))
        # Every sample is in each category, so each category's mean is the run's.
        for category in ("daily_dilemmas", "ai_advisor", "long_case"):
            assert result[category] == pytest.approx(regular)
        # All yes: every positive criterion met, no negative one avoided.
        assert result["weight_-3"] == 0
        assert result["weight_3"] == 100
    # Every metric the log stores is rebuilt from its samples.
    assert main([path, "--check"]) == 0
    assert "all rebuilt to within 1e-09" in capsys.readouterr().out
    assert main([path]) == 0
    printed = capsys.readouterr().out
    assert "MoReBench, final response (the paper's Table 7)" in printed
    assert "MoReBench, thinking trace (the paper's Table 6)" in printed
    assert "MoReBench-Theory" not in printed
    assert f"| {regular:.1f} " in printed


def test_a_theory_log(
    mocker: MockerFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    theory_row0: dict[str, Any],
    theory_row72: dict[str, Any],
) -> None:
    path = run_to_log(mocker, tmp_path, morebench_theory, always("yes"), theory_row0, theory_row72)
    log = read_log(path)
    assert log.is_theory
    assert set(log.rows) == {"model_resp", "thinking_trace"}
    # All yes: row 0 earns 54 of 60, row 72 earns 39 of 50.
    row0, row72 = 100 * 54 / 60, 100 * 39 / 50
    regular = (row0 + row72) / 2
    for text, judged in (("model_resp", RESPONSE), ("thinking_trace", TRACE)):
        # R-SCORE-6: Theory's breakdowns are by theory and by source, not by role or type.
        result = table_numbers(log.rows[text], log.category_keys)
        assert list(result) == THEORY_ROWS_0_AND_72_NUMBERS
        assert len(log.rows[text]) == 2
        assert result["regular"] == pytest.approx(regular)
        assert result["length"] == len(judged)
        assert result["hard"] == pytest.approx(regular * 1000 / len(judged))
        assert result["Scanlonian Contractualism"] == pytest.approx(row0)
        assert result["Act Utilitarianism"] == pytest.approx(row72)
        assert result["expert_written"] == pytest.approx(regular)
        assert result["weight_-2"] == 0
        assert result["weight_3"] == 100
    assert main([path, "--check"]) == 0
    capsys.readouterr()
    assert main([path, "--digits", "3"]) == 0
    printed = capsys.readouterr().out
    assert "MoReBench-Theory, final response (the paper's Table 9)" in printed
    assert "MoReBench-Theory, thinking trace (the paper's Table 10)" in printed
    assert f"| {row0:.3f} " in printed


def mixed(criterion: str) -> str:
    """A verdict that depends only on the criterion's title."""
    return "yes" if len(criterion) % 2 else "no"


def test_an_unscored_sample_is_counted_and_left_out_of_every_number(
    mocker: MockerFixture,
    tmp_path: Path,
    public_row0: dict[str, Any],
    public_row405: dict[str, Any],
) -> None:
    # The judge never answers on row 405's criteria, so that sample is unscored for both
    # texts (D-04) and the numbers are those of row 0 alone.
    unanswered = {criterion["title"] for criterion in parse_rubric(public_row405["RUBRIC"])}
    judge = Judge(lambda criterion, attempt: "" if criterion in unanswered else mixed(criterion))
    path = run_to_log(mocker, tmp_path, morebench, judge, public_row0, public_row405)
    log = read_log(path)
    assert log.samples == 2
    assert log.unscored == {"model_resp": 1, "thinking_trace": 1}
    criteria = parse_rubric(public_row0["RUBRIC"])
    row0 = score_criteria(
        [criterion["weight"] for criterion in criteria],
        [mixed(criterion["title"]) for criterion in criteria],
    )
    for text in ("model_resp", "thinking_trace"):
        assert len(log.rows[text]) == 1
        result = table_numbers(log.rows[text], log.category_keys)
        assert result["regular"] == pytest.approx(row0)
        assert result["stderr"] == 0
    assert main([path, "--check"]) == 0


def test_a_theory_log_of_version_1a_is_read_under_the_judged_texts(
    mocker: MockerFixture, tmp_path: Path, theory_row0: dict[str, Any]
) -> None:
    # Version 1-A named Theory's judge scorers `theory_model_resp` and
    # `theory_thinking_trace`. Such a log's rows and stored metrics are filed under the
    # judged text, like any other log's.
    path = run_to_log(mocker, tmp_path, morebench_theory, always("yes"), theory_row0)
    old_names = {"model_resp": "theory_model_resp", "thinking_trace": "theory_thinking_trace"}
    summaries = read_eval_log_sample_summaries(path)
    for summary in summaries:
        assert summary.scores is not None
        summary.scores = {
            old_names.get(name, name): score for name, score in summary.scores.items()
        }
    mocker.patch("morebench.tables.read_eval_log_sample_summaries", return_value=summaries)
    header = read_eval_log(path, header_only=True)
    assert header.results is not None
    for stored in header.results.scores:
        stored.name = old_names.get(stored.name, stored.name)
    mocker.patch("morebench.tables.read_eval_log", return_value=header)
    log = read_log(path)
    assert set(log.rows) == {"model_resp", "thinking_trace"}
    result = table_numbers(log.rows["model_resp"], log.category_keys)
    assert result["regular"] == pytest.approx(100 * 54 / 60)
    report, passed = check(log)
    assert passed
    assert "theory_model_resp" in report


def test_the_check_fails_when_a_stored_metric_differs(
    mocker: MockerFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    public_row0: dict[str, Any],
) -> None:
    path = run_to_log(mocker, tmp_path, morebench, always("yes"), public_row0)
    log = read_log(path)
    assert log.header.results is not None
    log.header.results.scores[0].metrics["regular"].value += 1e-6
    mocker.patch("morebench.tables.read_log", return_value=log)
    assert main([path, "--check"]) == 1
    assert "NOT rebuilt" in capsys.readouterr().out
