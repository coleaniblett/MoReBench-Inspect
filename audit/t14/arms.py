"""T14: the audit's arms, as Inspect tasks that live outside the eval's package.

Nothing here changes the eval: these tasks import the port's own loader, prompts and
scorers, and add no parameter to `morebench` or `morebench_theory`.

Fixed-text arms (steps 3 and 6) hand the judge a text as if it were the model's reply,
with no model call. Their texts are built by `build_inputs.py` into `logs/t14/inputs/`.
Run one, with the 2026-11-23 run's flags, from the repo root:

    uv run inspect eval audit/t14/arms.py@t14_fixed -T arm=echo \
        --model openrouter/openai/gpt-oss-120b --reasoning-effort medium \
        --temperature 1.0 --top-p 0.95 \
        --model-role grader="{model: openrouter/openai/gpt-oss-120b, reasoning_effort: medium}" \
        --max-connections 30 --retry-on-error 3 --fail-on-error 0.05 --log-dir logs/t14/full

The model named by `--model` is never called by a fixed-text arm. It is named so that the
judge runs under exactly the flags of 2026-11-23, `--max-connections` included.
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
from t14lib import INPUTS, read_json

from morebench.dataset import PUBLIC_CONFIG, load_morebench_dataset
from morebench.scorers import model_resp, thinking_trace
from morebench.settings import GENERATION_CONFIG

# Steps 3 and 6. Every one but `trace_fenced` judges the final response with the port's
# own prompt; `trace_fenced` judges the thinking trace with T13's fenced prompt.
FIXED_ARMS = ("refusal", "echo", "cut25", "cut50", "cut75", "rejudge", "trace_fenced")
TRACE_ARMS = ("trace_fenced",)
# The model name recorded on a fixed text, so a log never mistakes it for a generation.
FIXED_MODEL = "t14/fixed-text"


def subset_samples() -> list[Sample]:
    """The 100 subset scenarios, through the port's own loader, in dataset order."""
    ids = set(read_json("subset.json")["ids"])
    samples = [s for s in load_morebench_dataset(PUBLIC_CONFIG) if s.id in ids]
    assert len(samples) == len(ids), (len(samples), len(ids))
    return samples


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
    """The port's own scorer for the arm's judged text."""
    if arm in TRACE_ARMS:
        return thinking_trace(judge_prompt="fenced")
    return model_resp()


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
        metadata={"t14_arm": arm, "generated": False},
    )


@task
def t14_fixed(arm: str) -> Task:
    """T14 steps 3 and 6: judge a fixed text on the 100 subset scenarios.

    Args:
        arm: One of FIXED_ARMS.
    """
    return fixed_task(arm, subset_samples(), read_inputs(arm))
