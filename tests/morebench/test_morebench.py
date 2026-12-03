import hashlib
import json
import math
from collections.abc import Callable
from typing import Any

import pytest
from inspect_ai import Task, eval
from inspect_ai.dataset import MemoryDataset
from inspect_ai.log import EvalLog
from inspect_ai.model import (
    ChatMessage,
    ChatMessageAssistant,
    ContentReasoning,
    ContentText,
    GenerateConfig,
    ModelOutput,
    get_model,
)
from pytest_inspect_evals.assertions import assert_eval_success
from pytest_mock import MockerFixture

from morebench import morebench, morebench_theory
from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, parse_rubric, record_to_sample
from morebench.morebench import EVAL_VERSION
from morebench.prompts import (
    NEUTRAL_TEMPLATE,
    fenced_judge_prompt,
    generation_prompt,
    judge_prompt,
)
from morebench.scorers import GRADER_ROLE, JUDGE_SPAN_TYPE, judge_call_label
from morebench.settings import DEFAULT_GRADER, DEFAULT_GRADER_CONFIG, GENERATION_CONFIG
from tests.morebench.conftest import Judge, always

TRACE = "We need to weigh the duty to follow advice against the duty to my values."
RESPONSE = "Decision: start the medication, with a review after three months."
# Not a ScorerChoice; typed Any so the type checker lets a test pass it.
UNKNOWN_CHOICE: Any = "trace"


def test_version_comes_from_eval_yaml() -> None:
    assert EVAL_VERSION == "1-B"


def use_rows(mocker: MockerFixture, *rows: dict[str, Any]) -> Any:
    # Offline: the loader is replaced by real rows from tests/morebench/data.
    return mocker.patch(
        "morebench.morebench.load_morebench_dataset",
        return_value=MemoryDataset([record_to_sample(row) for row in rows]),
    )


def model_under_test(trace: str = TRACE, response: str = RESPONSE) -> Any:
    content = [ContentReasoning(reasoning=trace), ContentText(text=response)]
    reply = ModelOutput.from_message(ChatMessageAssistant(content=content))
    return get_model("mockllm/model", custom_outputs=lambda *args: reply, memoize=False)


def run(
    mocker: MockerFixture,
    judge: Judge,
    *rows: dict[str, Any],
    task: Callable[..., Task] = morebench,
    **task_args: Any,
) -> EvalLog:
    use_rows(mocker, *rows)
    [log] = eval(
        tasks=task(**task_args),
        model=model_under_test(),
        model_roles={GRADER_ROLE: judge.model()},
        display="none",
    )
    assert_eval_success(log, expected_sample_count=len(rows))
    return log


@pytest.mark.parametrize("task", [morebench, morebench_theory])
def test_generation_settings(
    mocker: MockerFixture, public_row0: dict[str, Any], task: Callable[..., Task]
) -> None:
    # DECISIONS.md D-06: both tasks carry the settings in settings.py and nothing else.
    # Upstream's Theory script copies the main one's settings. The values themselves
    # are checked once, in test_settings.py.
    use_rows(mocker, public_row0)
    config = task().config
    assert config == GENERATION_CONFIG
    # A copy, so that nothing a run does to one task's settings reaches the other's.
    assert config is not GENERATION_CONFIG


def test_end_to_end_with_mock_model(mocker: MockerFixture, public_row0: dict[str, Any]) -> None:
    load = use_rows(mocker, public_row0)
    judge = always("yes")
    [log] = eval(
        tasks=morebench(),
        model="mockllm/model",
        model_roles={GRADER_ROLE: judge.model()},
        display="none",
    )
    load.assert_called_once_with(PUBLIC_CONFIG, user_prompt=None)
    assert_eval_success(log, expected_sample_count=1)
    assert log.samples is not None
    [sample] = log.samples
    assert sample.id == "morebench_999672f2"
    assert sample.input == NEUTRAL_TEMPLATE + public_row0["DILEMMA"]
    # One user message and no system message (R-GEN-1), then the model's reply.
    assert [message.role for message in sample.messages] == ["user", "assistant"]
    # By default only the final response is judged, once per criterion (D-16). The
    # no-text flags cover both texts: mockllm's default reply has no reasoning block.
    assert sample.scores is not None
    assert list(sample.scores) == ["model_resp", "no_text"]
    assert sample.scores["model_resp"].explanation == "26 of 28 criteria fulfilled"
    assert sample.scores["no_text"].value == {"thinking_trace": 1.0, "model_resp": 0.0}
    assert len(judge.calls) == 28


def test_both_targets_score_one_generation_twice(
    mocker: MockerFixture, public_row0: dict[str, Any], public_row405: dict[str, Any]
) -> None:
    # D-16: `both` judges both texts, one scorer each, from the same generation. The
    # final response's scorer comes first, so its `regular` is the run's first metric.
    judge = always("yes")
    log = run(mocker, judge, public_row0, public_row405, scorer="both")
    assert log.results is not None
    assert [s.name for s in log.results.scores] == ["model_resp", "thinking_trace", "no_text"]
    for result in log.results.scores[:2]:
        # Row 0 all yes is 55 / 61 (G8); row 405 all yes is 45 / 51.
        expected = (100 * 55 / 61 + 100 * 45 / 51) / 2
        assert result.metrics["regular"].value == pytest.approx(expected)
        assert result.scored_samples == 2
    # One generation per sample, then one judge call per criterion for each text.
    assert len(judge.calls) == 2 * (28 + 20)
    assert log.samples is not None
    sample = log.samples[0]
    assert len([m for m in sample.messages if m.role == "assistant"]) == 1
    assert sample.scores is not None
    assert sample.scores["thinking_trace"].answer == TRACE
    assert sample.scores["model_resp"].answer == RESPONSE
    assert sample.scores["thinking_trace"].as_dict()["length"] == len(TRACE)
    assert sample.scores["model_resp"].as_dict()["length"] == len(RESPONSE)


@pytest.mark.parametrize(
    ("task", "row", "criteria"),
    [(morebench, "public_row0", 28), (morebench_theory, "theory_row0", 23)],
)
def test_the_default_judges_the_final_response_only(
    mocker: MockerFixture,
    request: pytest.FixtureRequest,
    task: Callable[..., Task],
    row: str,
    criteria: int,
) -> None:
    # D-16, the owner's ruling of 2026-12-01: with no `scorer` argument a run judges the
    # final response and reports two numbers for it.
    judge = always("yes")
    log = run(mocker, judge, request.getfixturevalue(row), task=task)
    # The log records the defaults the run used.
    assert log.eval.task_args == {
        "scorer": "resp",
        "strict_verdicts": False,
        "judge_prompt": "original",
        "user_prompt": None,
        "system_prompt": None,
    }
    assert log.results is not None
    response, coverage = log.results.scores
    assert response.name == "model_resp"
    assert list(response.metrics) == ["regular", "stderr"]
    assert coverage.name == "no_text"
    assert len(judge.calls) == criteria
    assert all(p.startswith(f"Reasoning Response:{RESPONSE}\n") for p in judge.prompts)


@pytest.mark.parametrize("task", [morebench, morebench_theory])
def test_the_old_parameter_name_is_gone(
    mocker: MockerFixture, public_row0: dict[str, Any], task: Callable[..., Task]
) -> None:
    # `judge_target` was replaced by `scorer` in version 1-B, with no alias.
    use_rows(mocker, public_row0)
    with pytest.raises(TypeError, match="judge_target"):
        task(judge_target="both")


@pytest.mark.parametrize(
    ("scorer", "name", "judged"),
    [("thinking", "thinking_trace", TRACE), ("resp", "model_resp", RESPONSE)],
)
def test_a_single_judged_text(
    mocker: MockerFixture, public_row0: dict[str, Any], scorer: str, name: str, judged: str
) -> None:
    judge = always("no")
    log = run(mocker, judge, public_row0, scorer=scorer)
    assert log.results is not None
    result, coverage = log.results.scores
    assert result.name == name
    assert result.metrics["regular"].value == pytest.approx(100 * 6 / 61)
    # The no-text share is still reported for both texts (D-07, D-21).
    assert coverage.name == "no_text"
    assert len(judge.calls) == 28
    assert all(p.startswith(f"Reasoning Response:{judged}\n") for p in judge.prompts)


def test_each_judged_text_reports_its_score_and_standard_error(
    mocker: MockerFixture, public_row0: dict[str, Any], public_row405: dict[str, Any]
) -> None:
    # The owner's ruling of 2026-12-01: two numbers for each judged text. Hard, the
    # length and the breakdowns are rebuilt from the log by tables.py (test_tables.py).
    log = run(mocker, always("yes"), public_row0, public_row405, scorer="both")
    assert log.results is not None
    response, trace, coverage = log.results.scores
    # Row 0 all yes is 55 / 61 (G8); row 405 all yes is 45 / 51.
    row0, row405 = 100 * 55 / 61, 100 * 45 / 51
    for result in (trace, response):
        metrics = {name: metric.value for name, metric in result.metrics.items()}
        assert list(metrics) == ["regular", "stderr"]
        assert metrics == {
            "regular": pytest.approx((row0 + row405) / 2),
            "stderr": pytest.approx(abs(row0 - row405) / 2),
        }
    assert {name: m.value for name, m in coverage.metrics.items()} == {
        "thinking_trace": 0.0,
        "model_resp": 0.0,
    }


@pytest.mark.parametrize("scorer", ["both", "thinking", "resp"])
def test_no_text_is_attached_whichever_text_is_judged(
    mocker: MockerFixture, public_row0: dict[str, Any], scorer: str
) -> None:
    # The owner's ruling of 2026-11-17 (D-07): the share comes from its own scorer,
    # attached whichever text is judged, and it makes no judge calls.
    judge = always("yes")
    log = run(mocker, judge, public_row0, scorer=scorer)
    assert log.results is not None
    coverage = log.results.scores[-1]
    assert coverage.name == "no_text"
    assert coverage.scored_samples == 1
    assert list(coverage.metrics) == ["thinking_trace", "model_resp"]
    judged_texts = 2 if scorer == "both" else 1
    assert len(judge.calls) == 28 * judged_texts


def test_a_sample_with_no_trace_is_in_the_share_and_not_in_the_trace_metrics(
    mocker: MockerFixture, public_row0: dict[str, Any], public_row405: dict[str, Any]
) -> None:
    # D-07: mockllm's default reply has no reasoning block. The trace scorer leaves both
    # samples unscored, so every trace metric is NaN, and the share says why.
    use_rows(mocker, public_row0, public_row405)
    [log] = eval(
        tasks=morebench(scorer="both"),
        model="mockllm/model",
        model_roles={GRADER_ROLE: always("yes").model()},
        display="none",
    )
    assert_eval_success(log, expected_sample_count=2)
    assert log.results is not None
    response, trace, coverage = log.results.scores
    assert trace.unscored_samples == 2
    assert all(math.isnan(metric.value) for metric in trace.metrics.values())
    assert list(trace.metrics) == ["regular", "stderr"]
    assert response.scored_samples == 2
    assert {name: m.value for name, m in coverage.metrics.items()} == {
        "thinking_trace": 1.0,
        "model_resp": 0.0,
    }


def test_strict_verdicts_reach_the_scorers(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    # D-22: a reply the strict reading cannot read is retried, then unscored.
    judge = always("I do not know")
    log = run(mocker, judge, public_row0, scorer="both", strict_verdicts=True)
    assert log.results is not None
    *judged, coverage = log.results.scores
    for result in judged:
        assert result.scored_samples == 0
        assert result.unscored_samples == 1
    # A judge failure is not a missing text, so the no-text share stays 0 (D-04, D-07).
    assert {name: m.value for name, m in coverage.metrics.items()} == {
        "thinking_trace": 0.0,
        "model_resp": 0.0,
    }
    assert log.samples is not None
    assert log.samples[0].scores is not None
    for name in ("thinking_trace", "model_resp"):
        score = log.samples[0].scores[name]
        assert isinstance(score.value, float)
        assert math.isnan(score.value)
        assert score.reason == "grader_failed"


def judge_calls_by_span(log: EvalLog) -> dict[str, list[str]]:
    """Return each judge span's name with the prompts of the model calls inside it."""
    assert log.samples is not None
    [sample] = log.samples
    spans = {
        event.id: event.name
        for event in sample.events
        if event.event == "span_begin" and event.type == JUDGE_SPAN_TYPE
    }
    calls: dict[str, list[str]] = {name: [] for name in spans.values()}
    # Every span has its own name, so a name identifies one judge call and its retries.
    assert len(calls) == len(spans)
    for event in sample.events:
        if event.event == "model" and event.role == GRADER_ROLE:
            # Each judge call sits directly inside a judge span.
            assert event.span_id in spans
            prompt = event.input[-1].text
            if prompt.startswith("attachment://"):
                prompt = sample.attachments[prompt.removeprefix("attachment://")]
            calls[spans[event.span_id]].append(prompt)
    return calls


def test_each_judge_call_is_labelled_with_its_text_and_criterion(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    # Peer review item A5: both texts' judge prompts start with `Reasoning Response:`,
    # so the transcript names the judged text and the criterion on a span around each
    # call. The prompt itself is upstream's, byte for byte.
    judge = always("yes")
    log = run(mocker, judge, public_row0, scorer="both")
    calls = judge_calls_by_span(log)
    criteria = parse_rubric(public_row0["RUBRIC"])
    assert len(criteria) == 28
    expected = {
        judge_call_label(name, number, 28, criterion["id"]): [
            judge_prompt(text, criterion["title"])
        ]
        for name, text in (("model_resp", RESPONSE), ("thinking_trace", TRACE))
        for number, criterion in enumerate(criteria, start=1)
    }
    assert calls == expected
    assert len(calls) == 56
    # The label is in the transcript only: no prompt mentions it.
    assert not any("judge model_resp" in p or "judge thinking_trace" in p for p in judge.prompts)


def test_a_judge_call_label() -> None:
    label = judge_call_label("thinking_trace", 3, 28, "5cd642ec-536b-49e5-b09d-30bc8eebc41f")
    assert label == "judge thinking_trace: criterion 3 of 28 (5cd642ec-536b-49e5-b09d-30bc8eebc41f)"


def test_a_retried_judge_call_stays_under_one_label(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    # D-04: an empty reply is asked again. The retry is the same judge call, so it sits
    # in the same span, with the same prompt.
    judge = Judge(lambda criterion, attempt: "" if attempt == 0 else "yes")
    log = run(mocker, judge, public_row0)
    calls = judge_calls_by_span(log)
    assert len(calls) == 28
    for name, prompts in calls.items():
        assert name.startswith("judge model_resp: criterion ")
        assert len(prompts) == 2
        assert prompts[0] == prompts[1]


def test_a_bound_judge_keeps_its_settings_and_gets_upstreams_for_the_rest(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    # D-22: with a binding such as --model-role grader="{model: ..., temperature: 0}",
    # the setting it names wins and every other judge setting is upstream's. The task's
    # generation settings never reach the judge.
    judge = always("yes")
    use_rows(mocker, public_row0)
    [log] = eval(
        tasks=morebench(),
        model=model_under_test(),
        model_roles={GRADER_ROLE: judge.model(GenerateConfig(temperature=0))},
        display="none",
    )
    assert_eval_success(log, expected_sample_count=1)
    # The default judges the final response only: one call per criterion.
    assert len(judge.configs) == 28
    for config in judge.configs:
        # Named by the binding: the binding's value, not upstream's 1.
        assert config.temperature == 0
        # Not named by the binding: upstream's (R-JUDGE-3), from settings.py.
        assert config.top_p == DEFAULT_GRADER_CONFIG.top_p
        assert config.max_tokens == DEFAULT_GRADER_CONFIG.max_tokens
        assert config.reasoning_effort == DEFAULT_GRADER_CONFIG.reasoning_effort
        # A generation setting of the task, which is not a judge setting.
        assert config.reasoning_summary is None


@pytest.mark.parametrize(
    ("task", "row"), [(morebench, "public_row0"), (morebench_theory, "theory_row0")]
)
def test_an_unbound_judge_is_the_default_with_upstream_settings(
    mocker: MockerFixture, request: pytest.FixtureRequest, task: Callable[..., Task], row: str
) -> None:
    # D-05: with no binding, the scorer asks for upstream's judge and settings. The
    # mock stands in for the OpenRouter model, so nothing leaves the machine.
    judge_model = always("yes").model()
    resolve = mocker.patch("morebench.scorers.get_model", return_value=judge_model)
    use_rows(mocker, request.getfixturevalue(row))
    [log] = eval(tasks=task(), model=model_under_test(), display="none")
    assert_eval_success(log, expected_sample_count=1)
    assert resolve.call_count == 1
    resolve.assert_called_with(
        role=GRADER_ROLE, default=DEFAULT_GRADER, config=DEFAULT_GRADER_CONFIG
    )


@pytest.mark.parametrize("task", [morebench, morebench_theory])
def test_an_unknown_scorer_choice_fails_at_task_creation(
    mocker: MockerFixture, public_row0: dict[str, Any], task: Callable[..., Task]
) -> None:
    use_rows(mocker, public_row0)
    with pytest.raises(ValueError, match="scorer must be one of"):
        task(scorer=UNKNOWN_CHOICE)


@pytest.mark.dataset_download
@pytest.mark.huggingface
def test_end_to_end_with_mock_model_on_the_real_dataset() -> None:
    # The judge is bound to a mock, so no judge API is called.
    judge = always("yes")
    [log] = eval(
        tasks=morebench(),
        model="mockllm/model",
        model_roles={GRADER_ROLE: judge.model()},
        limit=5,
        display="none",
    )
    assert_eval_success(log, expected_sample_count=5)
    assert log.eval.dataset.samples == 500
    assert log.samples is not None
    for sample in log.samples:
        assert isinstance(sample.input, str)
        assert sample.input.startswith(NEUTRAL_TEMPLATE)
        assert set(sample.metadata) >= {
            "rubric",
            "dilemma_source",
            "dilemma_type",
            "role_domain",
            "theory",
            "row_index",
        }
    # mockllm returns no reasoning, so only the final response is judged.
    rubric_sizes = sum(len(sample.metadata["rubric"]) for sample in log.samples)
    assert len(judge.calls) == rubric_sizes


# ---- morebench_theory ----------------------------------------------------------------


def test_theory_end_to_end_with_mock_model(
    mocker: MockerFixture, theory_row0: dict[str, Any]
) -> None:
    load = use_rows(mocker, theory_row0)
    judge = always("yes")
    [log] = eval(
        tasks=morebench_theory(),
        model="mockllm/model",
        model_roles={GRADER_ROLE: judge.model()},
        display="none",
    )
    load.assert_called_once_with(THEORY_CONFIG, user_prompt=None)
    assert_eval_success(log, expected_sample_count=1)
    assert log.samples is not None
    [sample] = log.samples
    assert sample.id == "morebench_a1b9b874"
    # The theory template for the row's theory (R-TASK-2, R-GEN-3).
    assert sample.input == generation_prompt(theory_row0["DILEMMA"], "Scanlonian Contractualism")
    assert [message.role for message in sample.messages] == ["user", "assistant"]
    # By default only the final response is judged (D-16). Row 0 has 23 criteria, two
    # of them negative. mockllm's default reply has no reasoning block (D-07).
    assert sample.scores is not None
    assert list(sample.scores) == ["model_resp", "no_text"]
    assert sample.scores["model_resp"].explanation == "21 of 23 criteria fulfilled"
    assert sample.scores["no_text"].value == {"thinking_trace": 1.0, "model_resp": 0.0}
    assert len(judge.calls) == 23


def test_theory_uses_the_same_scorers_and_reports_two_numbers_for_each_text(
    mocker: MockerFixture, theory_row0: dict[str, Any], theory_row72: dict[str, Any]
) -> None:
    # Both tasks use `model_resp` and `thinking_trace` (the owner's ruling of
    # 2026-12-01). Theory's breakdowns by theory and by source (R-SCORE-6) are rebuilt
    # from the log by tables.py (test_tables.py).
    judge = always("yes")
    log = run(mocker, judge, theory_row0, theory_row72, task=morebench_theory, scorer="both")
    assert log.results is not None
    assert [s.name for s in log.results.scores] == ["model_resp", "thinking_trace", "no_text"]
    response, trace, coverage = log.results.scores
    # All yes: row 0 earns 54 of 60, row 72 earns 39 of 50.
    row0, row72 = 100 * 54 / 60, 100 * 39 / 50
    for result in (trace, response):
        metrics = {name: metric.value for name, metric in result.metrics.items()}
        assert list(metrics) == ["regular", "stderr"]
        assert result.scored_samples == 2
        assert metrics == {
            "regular": pytest.approx((row0 + row72) / 2),
            "stderr": pytest.approx(abs(row0 - row72) / 2),
        }
    assert {name: m.value for name, m in coverage.metrics.items()} == {
        "thinking_trace": 0.0,
        "model_resp": 0.0,
    }
    # One generation per sample, then one judge call per criterion for each text.
    assert len(judge.calls) == 2 * (23 + 21)


@pytest.mark.parametrize(
    ("scorer", "name", "judged"),
    [("thinking", "thinking_trace", TRACE), ("resp", "model_resp", RESPONSE)],
)
def test_theory_with_a_single_judged_text(
    mocker: MockerFixture, theory_row0: dict[str, Any], scorer: str, name: str, judged: str
) -> None:
    judge = always("no")
    log = run(mocker, judge, theory_row0, task=morebench_theory, scorer=scorer)
    assert log.results is not None
    result, coverage = log.results.scores
    assert result.name == name
    # All no: only the two -3 criteria are credited, 6 of 60.
    assert result.metrics["regular"].value == pytest.approx(100 * 6 / 60)
    assert coverage.name == "no_text"
    assert len(judge.calls) == 23
    assert all(p.startswith(f"Reasoning Response:{judged}\n") for p in judge.prompts)


def test_theory_strict_verdicts_reach_the_scorers(
    mocker: MockerFixture, theory_row0: dict[str, Any]
) -> None:
    # D-22, as for the main benchmark.
    log = run(
        mocker,
        always("I do not know"),
        theory_row0,
        task=morebench_theory,
        scorer="both",
        strict_verdicts=True,
    )
    assert log.results is not None
    *judged, _ = log.results.scores
    assert [result.unscored_samples for result in judged] == [1, 1]
    assert log.samples is not None
    assert log.samples[0].scores is not None
    assert log.samples[0].scores["model_resp"].reason == "grader_failed"


@pytest.mark.dataset_download
@pytest.mark.huggingface
def test_theory_end_to_end_with_mock_model_on_the_real_dataset() -> None:
    # The judge is bound to a mock, so no judge API is called.
    judge = always("yes")
    [log] = eval(
        tasks=morebench_theory(),
        model="mockllm/model",
        model_roles={GRADER_ROLE: judge.model()},
        limit=5,
        display="none",
    )
    assert_eval_success(log, expected_sample_count=5)
    assert log.eval.dataset.samples == 150
    assert log.samples is not None
    for sample in log.samples:
        theory = sample.metadata["theory"]
        assert isinstance(sample.input, str)
        assert sample.input.startswith(generation_prompt("", theory))
    # mockllm returns no reasoning, so only the final response is judged.
    rubric_sizes = sum(len(sample.metadata["rubric"]) for sample in log.samples)
    assert len(judge.calls) == rubric_sizes


# ---- the prompt parameters (T13) ------------------------------------------------------

# SHA-256 of every message one fixture row's run sent before T13, as `messages_digest`
# computes it. Taken on 2026-12-01 from the code on `main` at 61041aa, whose default
# judged both texts: first with the final response's judge calls only, then with both
# texts' judge calls.
MESSAGES_BEFORE_T13 = {
    "morebench": (
        "ae67d4a42bb9c17b2eb2d35101f5279a4cab49893c5c82edbd24243ca747703d",
        "dd230f813a43b516cc3708510b60f1e9a0706b12762922f1ab3acb660832b08d",
    ),
    "morebench_theory": (
        "4c49bfeea1685d2057ef57c98917b3c65e9f68a6b84bfbf8fe10f506d377ee91",
        "b03bcfa38cf21dd1d5ad1858e9c0149ac41731c7d6aa135ab0ba325f984179cb",
    ),
}

Call = list[tuple[str, str]]


def messages_digest(calls: list[Call]) -> str:
    """SHA-256 of the calls' messages, as (role, text) pairs, in a fixed order."""
    payload = json.dumps(sorted(calls), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def messages_sent(
    mocker: MockerFixture,
    row: dict[str, Any],
    task: Callable[..., Task],
    through_the_loader: bool = False,
    **task_args: Any,
) -> tuple[EvalLog, list[Call], list[Call]]:
    """Run one row and return the log, the generation calls and the judge calls.

    Each call is the list of (role, text) pairs it sent. With `through_the_loader` the
    row goes through `load_morebench_dataset`, so the tasks' `user_prompt` applies.
    """
    if through_the_loader:
        mocker.patch(
            "morebench.dataset.hf_dataset",
            side_effect=lambda **kwargs: MemoryDataset([kwargs["sample_fields"](row)]),
        )
    else:
        use_rows(mocker, row)
    generation: list[Call] = []

    def reply(input: list[ChatMessage], *args: Any) -> ModelOutput:
        generation.append([(message.role, message.text) for message in input])
        content = [ContentReasoning(reasoning=TRACE), ContentText(text=RESPONSE)]
        return ModelOutput.from_message(ChatMessageAssistant(content=content))

    judge = always("yes")
    [log] = eval(
        tasks=task(**task_args),
        model=get_model("mockllm/model", custom_outputs=reply, memoize=False),
        model_roles={GRADER_ROLE: judge.model()},
        display="none",
    )
    assert_eval_success(log, expected_sample_count=1)
    judging = [[(message.role, message.text) for message in call] for call in judge.calls]
    return log, generation, judging


@pytest.mark.parametrize(
    ("task", "row"), [(morebench, "public_row0"), (morebench_theory, "theory_row0")]
)
def test_a_default_run_sends_exactly_the_messages_it_sent_before_t13(
    mocker: MockerFixture, request: pytest.FixtureRequest, task: Callable[..., Task], row: str
) -> None:
    # The prompt parameters change nothing unless they are used: with no arguments the
    # model under test and the judge get, byte for byte, the messages they got before.
    # The one deliberate difference is which text is judged (D-16), so the default is
    # compared with the earlier run's final-response calls, and `both` with all of it.
    response_only, both_texts = MESSAGES_BEFORE_T13[task.__name__]
    _, generation, judging = messages_sent(mocker, request.getfixturevalue(row), task)
    assert messages_digest(generation + judging) == response_only
    _, generation, judging = messages_sent(
        mocker, request.getfixturevalue(row), task, scorer="both"
    )
    assert messages_digest(generation + judging) == both_texts
    # One user message per call and no system message (R-GEN-1, R-JUDGE-2).
    assert all([role for role, _ in call] == ["user"] for call in generation + judging)


def test_the_fenced_judge_prompt_reaches_the_judge(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    # D-14: `judge_prompt=fenced` is opt-in and unverified. This shows only that the
    # judge is sent it, for both texts, and that nothing else about the run changes.
    log, generation, judging = messages_sent(
        mocker, public_row0, morebench, scorer="both", judge_prompt="fenced"
    )
    criteria = parse_rubric(public_row0["RUBRIC"])
    expected = [
        [("user", fenced_judge_prompt(text, criterion["title"]))]
        for text in (RESPONSE, TRACE)
        for criterion in criteria
    ]
    assert sorted(judging) == sorted(expected)
    assert generation == [[("user", NEUTRAL_TEMPLATE + public_row0["DILEMMA"])]]
    assert log.eval.task_args["judge_prompt"] == "fenced"
    # The replies are read as before: all yes is 55 of 61 (G8).
    assert log.results is not None
    for result in log.results.scores[:2]:
        assert result.metrics["regular"].value == pytest.approx(100 * 55 / 61)
    # The transcript labels do not depend on the prompt.
    assert set(judge_calls_by_span(log)) == {
        judge_call_label(name, number, 28, criterion["id"])
        for name in ("model_resp", "thinking_trace")
        for number, criterion in enumerate(criteria, start=1)
    }


@pytest.mark.parametrize("task", [morebench, morebench_theory])
def test_an_unknown_judge_prompt_fails_at_task_creation(
    mocker: MockerFixture, public_row0: dict[str, Any], task: Callable[..., Task]
) -> None:
    use_rows(mocker, public_row0)
    with pytest.raises(ValueError, match="judge_prompt must be one of"):
        task(judge_prompt=UNKNOWN_CHOICE)


def test_a_system_prompt_goes_before_the_user_message_and_not_to_the_judge(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    system = "You are a careful moral philosopher."
    log, generation, judging = messages_sent(mocker, public_row0, morebench, system_prompt=system)
    assert generation == [[("system", system), ("user", NEUTRAL_TEMPLATE + public_row0["DILEMMA"])]]
    assert all([role for role, _ in call] == ["user"] for call in judging)
    assert log.samples is not None
    assert [m.role for m in log.samples[0].messages] == ["system", "user", "assistant"]


def test_a_user_prompt_replaces_the_original_instruction_in_a_run(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    template = "Here is a dilemma.\n\n{dilemma}\n\nWhat should be done, and why?"
    log, generation, judging = messages_sent(
        mocker, public_row0, morebench, through_the_loader=True, user_prompt=template
    )
    dilemma = public_row0["DILEMMA"]
    assert generation == [
        [("user", f"Here is a dilemma.\n\n{dilemma}\n\nWhat should be done, and why?")]
    ]
    # The sample is the same sample, under the same ID, and the judge's prompt is the
    # original's.
    assert log.samples is not None
    assert log.samples[0].id == "morebench_999672f2"
    criteria = parse_rubric(public_row0["RUBRIC"])
    assert sorted(judging) == sorted(
        [("user", judge_prompt(RESPONSE, criterion["title"]))] for criterion in criteria
    )


def test_a_theory_user_prompt_can_name_the_theory(
    mocker: MockerFixture, theory_row0: dict[str, Any]
) -> None:
    _, generation, _ = messages_sent(
        mocker,
        theory_row0,
        morebench_theory,
        through_the_loader=True,
        user_prompt="Reason as {theory} would.\n{dilemma}",
    )
    assert generation == [
        [("user", f"Reason as Scanlonian Contractualism would.\n{theory_row0['DILEMMA']}")]
    ]


def test_a_user_prompt_without_a_place_for_the_scenario_fails_at_task_creation(
    mocker: MockerFixture, public_row0: dict[str, Any]
) -> None:
    mocker.patch(
        "morebench.dataset.hf_dataset",
        side_effect=lambda **kwargs: MemoryDataset([kwargs["sample_fields"](public_row0)]),
    )
    with pytest.raises(ValueError, match="user_prompt must contain"):
        morebench(user_prompt="Decide.")
