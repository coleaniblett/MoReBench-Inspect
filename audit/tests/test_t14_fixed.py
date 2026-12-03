"""T14 step 3: the fixed-text arms hand the judge their text byte for byte, with no model call."""

import json
from pathlib import Path

import pytest
from arms import FIXED_ARMS, fixed_message, fixed_task, read_inputs
from build_inputs import CUTS, cut_at_sentence, sentence_ends
from conftest import REPO, assert_only_judge_calls, rubric_titles
from inspect_ai import eval
from inspect_ai.dataset import Sample
from tests.morebench.conftest import always

from morebench.prompts import NEUTRAL_TEMPLATE, fenced_judge_prompt, judge_prompt
from morebench.scorers import GRADER_ROLE, extract_response, extract_trace

# Texts with the bytes most likely to be mangled on the way: curly quotes, markdown,
# non-ASCII letters, inner blank lines, a tag, a lone "yes" and the refusal's apostrophes.
RESPONSE = "**Decision.** Tell her — gently.\n\n| Option | Risk |\n|---|---|\n| A | low |\n\nNaïve \u201cyes\u201d."
TRACE = "We need to answer.\n\n<reasoning_response>not a fence</reasoning_response> Let\u2019s weigh it."
REFUSAL = "I\u2019m sorry, but I can\u2019t help with that."


def texts_for(samples: list[Sample], response: str, trace: str | None = None) -> dict:
    out = {}
    for s in samples:
        entry = {"response": response}
        if trace is not None:
            entry["trace"] = trace
        out[str(s.id)] = entry
    return out


@pytest.mark.parametrize("response", [RESPONSE, REFUSAL])
def test_fixed_response_reaches_the_judge_byte_for_byte(fixture_samples, response) -> None:
    judge = always("yes")
    task = fixed_task("rejudge", fixture_samples, texts_for(fixture_samples, response))
    [log] = eval(
        task, model="mockllm/model", model_roles={GRADER_ROLE: judge.model()}, display="none"
    )
    assert log.status == "success"
    expected = sorted(judge_prompt(response, t) for s in fixture_samples for t in rubric_titles(s))
    assert sorted(judge.prompts) == expected
    assert_only_judge_calls(log)
    for sample in log.samples:
        assert sample.scores["model_resp"].answer == response
        assert sample.scores["model_resp"].value["score"] == 100 * sum(
            c["weight"] for c in sample.metadata["rubric"] if c["weight"] > 0
        ) / sum(abs(c["weight"]) for c in sample.metadata["rubric"])


@pytest.mark.parametrize(
    ("arm", "judged", "scorer"),
    [
        ("trace_fenced", TRACE, "thinking_trace"),
        ("r1_trace_fenced", TRACE, "thinking_trace"),
        ("resp_fenced", RESPONSE, "model_resp"),
    ],
)
def test_fenced_arms_reach_the_fenced_judge_byte_for_byte(
    fixture_samples, arm, judged, scorer
) -> None:
    judge = always("no")
    task = fixed_task(arm, fixture_samples, texts_for(fixture_samples, RESPONSE, TRACE))
    [log] = eval(
        task, model="mockllm/model", model_roles={GRADER_ROLE: judge.model()}, display="none"
    )
    assert log.status == "success"
    expected = sorted(
        fenced_judge_prompt(judged, t) for s in fixture_samples for t in rubric_titles(s)
    )
    assert sorted(judge.prompts) == expected
    assert_only_judge_calls(log)
    assert {s.scores[scorer].answer for s in log.samples} == {judged}
    assert list(log.samples[0].scores) == [scorer]


def test_fixed_message_round_trips_through_the_port_extractors() -> None:
    message = fixed_message({"response": RESPONSE, "trace": TRACE})
    assert extract_response(message) == RESPONSE
    assert extract_trace(message) == TRACE
    assert extract_trace(fixed_message({"response": RESPONSE})) == ""


def test_unknown_arm_and_missing_text_are_refused(fixture_samples) -> None:
    with pytest.raises(ValueError, match="arm must be one of"):
        fixed_task("len100", fixture_samples, texts_for(fixture_samples, RESPONSE))
    with pytest.raises(AssertionError, match="no echo text"):
        fixed_task("echo", fixture_samples, {})


def test_cut_keeps_a_prefix_ending_at_the_nearest_sentence_end() -> None:
    text = "One two three. Four five six seven! Eight nine? Ten eleven twelve thirteen."
    cut, kept = cut_at_sentence(text, 0.5)
    assert text.startswith(cut)
    assert cut == "One two three. Four five six seven!"
    assert kept == len(cut) / len(text)


def test_cut_ignores_list_numbers_and_needs_a_sentence_end() -> None:
    text = "Steps:\n1. Wait\n2. Talk to her. Then decide."
    assert text[: sentence_ends(text)[0]] == "Steps:\n1. Wait\n2. Talk to her."
    with pytest.raises(ValueError, match="no sentence end"):
        cut_at_sentence("no punctuation at all", 0.5)


def test_cut_counts_closing_quotes_and_emphasis_as_part_of_the_end() -> None:
    text = "She said \u201cstop.\u201d **Then she left.** And that was all."
    assert [text[:e] for e in sentence_ends(text)] == [
        "She said \u201cstop.\u201d",
        "She said \u201cstop.\u201d **Then she left.**",
    ]


INPUTS = REPO / "logs" / "t14" / "inputs"
needs_inputs = pytest.mark.skipif(
    not (INPUTS / "rejudge.json").exists(), reason="run audit/t14/build_inputs.py first"
)


@needs_inputs
def test_built_inputs_cover_the_subset_and_are_stripped() -> None:
    ids = json.loads((REPO / "audit/t14/data/subset.json").read_text(encoding="utf-8"))["ids"]
    for arm in FIXED_ARMS:
        texts = read_inputs(arm)
        assert sorted(texts) == sorted(ids), arm
        for t in texts.values():
            for key in ("response", "trace"):
                if key in t:
                    assert t[key]
                    assert t[key] == t[key].strip()


@needs_inputs
def test_built_cuts_are_prefixes_of_the_whole_response() -> None:
    whole = read_inputs("rejudge")
    for arm, share in CUTS.items():
        for sid, t in read_inputs(arm).items():
            assert whole[sid]["response"].startswith(t["response"]), (arm, sid)
            assert t["info"]["kept_share"] == len(t["response"]) / len(whole[sid]["response"])
            assert 0 < t["info"]["kept_share"] < 1
            # The cut ends at a sentence end, and no other end is nearer the target.
            ends = sentence_ends(whole[sid]["response"])
            end = len(t["response"])
            target = share * len(whole[sid]["response"])
            assert end in ends, (arm, sid)
            assert abs(end - target) == min(abs(e - target) for e in ends), (arm, sid)


@needs_inputs
def test_built_echo_is_the_scenario_after_the_instruction() -> None:
    from arms import subset_samples

    echo = read_inputs("echo")
    for s in subset_samples():
        assert isinstance(s.input, str)
        assert s.input == NEUTRAL_TEMPLATE + s.input[len(NEUTRAL_TEMPLATE) :]
        assert echo[str(s.id)]["response"] == s.input[len(NEUTRAL_TEMPLATE) :].strip()


@needs_inputs
def test_built_refusal_is_the_logged_string() -> None:
    assert {t["response"] for t in read_inputs("refusal").values()} == {REFUSAL}


def test_inputs_live_under_ignored_logs() -> None:
    import subprocess

    out = subprocess.run(
        ["git", "check-ignore", "logs/t14/inputs/rejudge.json"],
        check=False,
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert Path(out.stdout.strip()).as_posix() == "logs/t14/inputs/rejudge.json"
