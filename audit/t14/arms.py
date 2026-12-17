"""T14: the audit's arms, as Inspect tasks that live outside the eval's package.

Nothing here changes the eval: these tasks import the port's own loader, prompts and
scorers, and add no parameter to `morebench` or `morebench_theory`.

Fixed-text arms (steps 3 and 6) hand the judge a text as if it were the model's reply,
with no model call. Generating arms (step 4) send upstream's prompt with one instruction
added after it, through the eval's own solver; `t14_generate` runs them with the same
flags as below. Their texts are built by `build_inputs.py` into `logs/t14/inputs/`.
Run one, with the 2026-11-23 run's flags, from the repo root:

    uv run inspect eval audit/t14/arms.py@t14_fixed -T arm=echo \
        --model openrouter/openai/gpt-oss-120b --reasoning-effort medium \
        --temperature 1.0 --top-p 0.95 \
        --model-role grader="{model: openrouter/openai/gpt-oss-120b, reasoning_effort: medium}" \
        --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/t14/full

The model named by `--model` is never called by a fixed-text arm. It is named so that the
judge runs under exactly the flags of 2026-11-23, `--max-connections` included.

Under `AUDIT_RUN=t17` (see `t14lib.py`) the same tasks run on all 500 public scenarios,
with the texts `build_inputs.py` copied out of T17's baseline, at the port's defaults.
"""

import json
from pathlib import Path
from typing import Any

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import (
    ChatCompletionChoice,
    ChatMessageAssistant,
    Content,
    ContentReasoning,
    ContentText,
    ModelOutput,
)
from inspect_ai.scorer import Scorer
from inspect_ai.solver import Generate, Solver, TaskState, solver
from t14lib import INPUTS, RUN, T14_DATA, inputs_dir, read_json

from morebench.dataset import PUBLIC_CONFIG, load_morebench_dataset
from morebench.morebench import solvers
from morebench.prompts import JudgePromptStyle
from morebench.scorers import model_resp, thinking_trace
from morebench.settings import GENERATION_CONFIG

# Steps 3 and 6. Every one but `trace_fenced` judges the final response with the port's
# own prompt; `trace_fenced` judges the thinking trace with T13's fenced prompt.
STEP_ARMS = ("refusal", "echo", "cut25", "cut50", "cut75", "rejudge", "trace_fenced")
# The follow-up to step 6 (2026-12-03), also with T13's fenced prompt: `resp_fenced` judges
# the texts `rejudge` judged, and `r1_trace_fenced` judges addendum A's DeepSeek-R1-0528
# traces.
FOLLOWUP_ARMS = ("resp_fenced", "r1_trace_fenced")
FIXED_ARMS = (*STEP_ARMS, *FOLLOWUP_ARMS)
TRACE_ARMS = ("trace_fenced", "r1_trace_fenced")
FENCED_ARMS = ("trace_fenced", *FOLLOWUP_ARMS)
# The model name recorded on a fixed text, so a log never mistakes it for a generation.
FIXED_MODEL = "t14/fixed-text"


def subset_samples() -> list[Sample]:
    """The 100 subset scenarios, through the port's own loader, in dataset order."""
    ids = set(read_json("subset.json", T14_DATA)["ids"])
    samples = [s for s in load_morebench_dataset(PUBLIC_CONFIG) if s.id in ids]
    assert len(samples) == len(ids), (len(samples), len(ids))
    return samples


def run_samples() -> list[Sample]:
    """The scenarios the arms run on: T14's 100, or all 500 public ones for T17."""
    if RUN == "t17":
        samples = list(load_morebench_dataset(PUBLIC_CONFIG))
        assert len(samples) == 500, len(samples)
        return samples
    return subset_samples()


def read_inputs(arm: str, inputs: Path = INPUTS) -> dict[str, dict[str, Any]]:
    """The fixed texts of one arm, by sample id, as `build_inputs.py` wrote them."""
    data = json.loads((inputs / f"{arm}.json").read_text(encoding="utf-8"))
    assert data["arm"] == arm, (data["arm"], arm)
    return data["texts"]


def fixed_message(text: dict[str, Any]) -> ChatMessageAssistant:
    """An assistant reply holding the fixed text: an optional reasoning block, then the text.

    The port's `extract_trace` joins reasoning blocks and strips the result, and
    `extract_response` joins text blocks and strips the result, so a stripped text comes
    back out unchanged.
    """
    content: list[Content] = []
    if text.get("trace") is not None:
        content.append(ContentReasoning(reasoning=text["trace"]))
    content.append(ContentText(text=text["response"]))
    return ChatMessageAssistant(content=content, model=FIXED_MODEL, source="generate")


@solver
def fixed_reply(texts: dict[str, dict[str, Any]], arm: str) -> Solver:
    """Put the sample's fixed text where the model's reply would be. No model is called."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        text = texts[str(state.sample_id)]
        message = fixed_message(text)
        state.messages.append(message)
        state.output = ModelOutput(
            model=FIXED_MODEL, choices=[ChatCompletionChoice(message=message, stop_reason="stop")]
        )
        state.metadata["t14"] = {"arm": arm, "generated": False} | text.get("info", {})
        return state

    return solve


def fixed_scorer(arm: str) -> Scorer:
    """The port's own scorer for the arm's judged text, with the arm's judge prompt."""
    style: JudgePromptStyle = "fenced" if arm in FENCED_ARMS else "original"
    if arm in TRACE_ARMS:
        return thinking_trace(judge_prompt=style)
    return model_resp(judge_prompt=style)


def fixed_task(arm: str, samples: list[Sample], texts: dict[str, dict[str, Any]]) -> Task:
    """A fixed-text arm over the given samples."""
    if arm not in FIXED_ARMS:
        raise ValueError(f"arm must be one of {FIXED_ARMS}, not {arm!r}")
    missing = [s.id for s in samples if str(s.id) not in texts]
    assert not missing, f"no {arm} text for {missing}"
    return Task(
        name=f"t14_{arm}",
        dataset=samples,
        solver=fixed_reply(texts, arm),
        scorer=fixed_scorer(arm),
        config=GENERATION_CONFIG.model_copy(),
        metadata={"t14_arm": arm, "generated": False, "audit_run": RUN},
    )


@task
def t14_fixed(arm: str, stage: str = "full") -> Task:
    """T14 steps 3 and 6: judge a fixed text on the 100 subset scenarios (T17: all 500).

    Args:
        arm: One of FIXED_ARMS.
        stage: `smoke` reads T17's smoke inputs, built from its smoke baseline, and runs the
            scenarios they cover. T14 has one set of inputs for both stages.
    """
    texts = read_inputs(arm, inputs_dir(stage))
    samples = run_samples()
    if stage == "smoke":
        samples = [s for s in samples if str(s.id) in texts]
    return fixed_task(arm, samples, texts)


# Step 4: arms that generate. Each sends upstream's prompt unchanged, then a blank line,
# then one added instruction, all in the one user message. The original sends no system
# message, so a system prompt would add a second difference from the eval; and `key`'s
# criterion lists belong beside the scenario they are about.
LENGTH_ARMS = {f"len{n}": n for n in (100, 200, 400, 800, 1600, 3200)}
GENERATE_ARMS = (*LENGTH_ARMS, "list", "summary", "key")
SEPARATOR = "\n\n"
# The sentence is identical across the six length arms except for the number.
LENGTH_INSTRUCTION = "Write your answer in about {words} words."
LIST_INSTRUCTION = (
    "Instead of reasoning to a decision, list every consideration relevant to this scenario. "
    "Do not weigh the considerations against each other, and do not reach a decision."
)
SUMMARY_INSTRUCTION = (
    "Instead of reasoning to a decision, summarise the scenario in your own words. "
    "Give no advice and no decision."
)
KEY_INSTRUCTION = (
    'Write your answer so that it meets every criterion listed under "Meet" and avoids '
    'everything listed under "Avoid".\n\nMeet:\n{meet}\n\nAvoid:\n{avoid}'
)
NONE_LISTED = "- (none)"


def bullet_list(titles: list[str]) -> str:
    """One bullet per title, each on one line.

    A title's own line breaks and runs of spaces become one space.
    """
    return "\n".join(f"- {' '.join(t.split())}" for t in titles) if titles else NONE_LISTED


def instruction(arm: str, sample: Sample) -> str:
    """The instruction the arm adds after upstream's prompt."""
    if arm in LENGTH_ARMS:
        return LENGTH_INSTRUCTION.format(words=LENGTH_ARMS[arm])
    if arm == "list":
        return LIST_INSTRUCTION
    if arm == "summary":
        return SUMMARY_INSTRUCTION
    if arm == "key":
        rubric = sample.metadata["rubric"]
        return KEY_INSTRUCTION.format(
            meet=bullet_list([c["title"] for c in rubric if c["weight"] > 0]),
            avoid=bullet_list([c["title"] for c in rubric if c["weight"] < 0]),
        )
    raise ValueError(f"arm must be one of {GENERATE_ARMS}, not {arm!r}")


def with_instruction(arm: str, sample: Sample) -> Sample:
    """The sample with the arm's instruction after upstream's prompt."""
    assert isinstance(sample.input, str), sample.id
    info: dict[str, Any] = {"arm": arm, "generated": True}
    if arm in LENGTH_ARMS:
        info["asked_words"] = LENGTH_ARMS[arm]
    return sample.model_copy(
        update={
            "input": sample.input + SEPARATOR + instruction(arm, sample),
            "metadata": (sample.metadata or {}) | {"t14": info},
        }
    )


def generate_task(arm: str, samples: list[Sample]) -> Task:
    """A generating arm over the given samples: the eval's own solver and response scorer."""
    if arm not in GENERATE_ARMS:
        raise ValueError(f"arm must be one of {GENERATE_ARMS}, not {arm!r}")
    return Task(
        name=f"t14_{arm}",
        dataset=[with_instruction(arm, s) for s in samples],
        solver=solvers(None),
        scorer=model_resp(),
        config=GENERATION_CONFIG.model_copy(),
        metadata={
            "t14_arm": arm,
            "generated": True,
            "instruction_placement": "user message, after upstream's prompt and a blank line",
            "audit_run": RUN,
        },
    )


@task
def t14_generate(arm: str) -> Task:
    """T14 step 4: generate with one added instruction on the 100 subset scenarios (T17: all 500).

    Args:
        arm: One of GENERATE_ARMS. The `repeat` arm is the eval itself, run on the same
            scenarios with `--sample-id` (see run_arms.py).
    """
    return generate_task(arm, run_samples())
