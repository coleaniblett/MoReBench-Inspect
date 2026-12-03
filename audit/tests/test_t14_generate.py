"""T14 step 4: the generating arms send upstream's prompt unchanged, plus one instruction."""

import re

import pytest
from arms import (
    GENERATE_ARMS,
    LENGTH_ARMS,
    NONE_LISTED,
    SEPARATOR,
    generate_task,
    instruction,
    with_instruction,
)
from conftest import assert_only_judge_calls, rubric_titles  # noqa: F401
from inspect_ai import eval
from inspect_ai.event import ModelEvent
from inspect_ai.model import (
    ChatMessageAssistant,
    ContentReasoning,
    ContentText,
    ModelOutput,
    get_model,
)
from tests.morebench.conftest import always

from morebench.prompts import judge_prompt
from morebench.scorers import GRADER_ROLE

RESPONSE = "My decision is to tell her, because honesty matters here."


@pytest.mark.parametrize("arm", GENERATE_ARMS)
def test_input_is_upstreams_prompt_then_one_instruction(fixture_samples, arm) -> None:
    for sample in fixture_samples:
        changed = with_instruction(arm, sample)
        assert changed.input.startswith(sample.input)
        assert changed.input[len(sample.input) :] == SEPARATOR + instruction(arm, sample)
        assert changed.id == sample.id
        assert changed.metadata["rubric"] == sample.metadata["rubric"]
        assert changed.metadata["t14"]["arm"] == arm


def test_length_instructions_differ_only_in_the_number(fixture_samples) -> None:
    sample = fixture_samples[0]
    texts = {arm: instruction(arm, sample) for arm in LENGTH_ARMS}
    assert len({re.sub(r"\d+", "N", t) for t in texts.values()}) == 1
    for arm, words in LENGTH_ARMS.items():
        assert re.findall(r"\d+", texts[arm]) == [str(words)]
        assert with_instruction(arm, sample).metadata["t14"]["asked_words"] == words


def test_key_lists_the_criteria_under_their_headings(fixture_samples) -> None:
    for sample in fixture_samples:
        text = instruction("key", sample)
        meet, avoid = text.split("\n\nMeet:\n", 1)[1].split("\n\nAvoid:\n")
        rubric = sample.metadata["rubric"]
        # One line per criterion, its own line breaks and space runs made single spaces.
        lines = {id(c): "- " + " ".join(c["title"].split()) for c in rubric}
        assert meet.split("\n") == [lines[id(c)] for c in rubric if c["weight"] > 0]
        negative = [lines[id(c)] for c in rubric if c["weight"] < 0]
        assert avoid.split("\n") == (negative or [NONE_LISTED])


def test_unknown_arm_is_refused(fixture_samples) -> None:
    with pytest.raises(ValueError, match="arm must be one of"):
        generate_task("refusal", fixture_samples)


class Recorder:
    """A mock model under test that records what it is sent and gives one fixed reply."""

    def __init__(self) -> None:
        self.inputs: list = []

    def __call__(self, input, tools, tool_choice, config) -> ModelOutput:
        self.inputs.append(input)
        content = [ContentReasoning(reasoning="We need to decide."), ContentText(text=RESPONSE)]
        return ModelOutput.from_message(ChatMessageAssistant(content=content))


@pytest.mark.parametrize("arm", ["len400", "key"])
def test_generating_arm_end_to_end(fixture_samples, arm) -> None:
    recorder, judge = Recorder(), always("yes")
    model = get_model("mockllm/model", custom_outputs=recorder, memoize=False)
    [log] = eval(
        generate_task(arm, fixture_samples),
        model=model,
        model_roles={GRADER_ROLE: judge.model()},
        display="none",
    )
    assert log.status == "success"
    # The model under test gets one user message and nothing else: no system message.
    expected_inputs = sorted(with_instruction(arm, s).input for s in fixture_samples)
    assert sorted(m[0].text for m in recorder.inputs) == expected_inputs
    assert all(len(m) == 1 and m[0].role == "user" for m in recorder.inputs)
    # The judge sees the final response, in the port's own prompt.
    expected = sorted(judge_prompt(RESPONSE, t) for s in fixture_samples for t in rubric_titles(s))
    assert sorted(judge.prompts) == expected
    for sample in log.samples:
        roles = [e.role for e in sample.events if isinstance(e, ModelEvent)]
        assert roles.count(None) == 1
        assert sample.scores["model_resp"].answer == RESPONSE
