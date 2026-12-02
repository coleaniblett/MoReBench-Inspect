"""Inspect port of MoReBench: evaluating the moral reasoning process of language models with rubric-based LLM-judge scoring"""

from inspect_ai import Task, task
from inspect_ai.solver import Solver, generate, system_message
from inspect_evals_utils.metadata import load_eval_version

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset
from morebench.prompts import JudgePromptStyle
from morebench.scorers import ScorerChoice, judge_scorers, no_text
from morebench.settings import GENERATION_CONFIG

# The version comes from eval.yaml, the file beside this module.
EVAL_VERSION = load_eval_version(__file__)


@task
def morebench(
    scorer: ScorerChoice = "resp",
    strict_verdicts: bool = False,
    judge_prompt: JudgePromptStyle = "original",
    user_prompt: str | None = None,
    system_prompt: str | None = None,
) -> Task:
    """MoReBench: reasoning and decisions on the 500 public moral dilemmas.

    Each scenario is sent as a single user message that asks for reasoning and a
    decision. A judge then checks the judged text against each rubric criterion, one
    call per criterion. The judge is the `grader` model role. The model's generation
    settings and the default judge, with its settings, are the original's; both are
    defined in `settings.py`. With no arguments the prompts are the original's too.

    Args:
        scorer: Which text the judge scores: `resp` (the default), the final
            response; `thinking`, the thinking trace; or `both`, each scored separately
            from the same generation.
        strict_verdicts: Read the judge's replies strictly, accepting only a reply
            that leads with yes or no, instead of with the original's substring rule.
            A reply the strict reading cannot read leaves the sample unscored.
        judge_prompt: The judge's prompt: `original` (the default), the original's
            text; or `fenced`, which puts the judged text between delimiters and
            states the task before it as well as after. `fenced` is unverified:
            whether it makes the judge give more verdicts has not been measured.
        user_prompt: A template for the user message, in place of the original's.
            `{dilemma}` is replaced by the scenario. By default the original's
            prompt, byte for byte.
        system_prompt: A system message to send before the user message, passed to
            Inspect's `system_message`. None by default, as in the original.

    Returns:
        A task with one scorer per judged text, `model_resp` or `thinking_trace`,
        and a `no_text` scorer that reports the share of samples with no thinking
        trace and with no final response.
    """
    return Task(
        dataset=load_morebench_dataset(PUBLIC_CONFIG, user_prompt=user_prompt),
        solver=solvers(system_prompt),
        # The no-text share for both texts, whichever is judged (D-07, D-21).
        scorer=[*judge_scorers(scorer, strict_verdicts, judge_prompt), no_text()],
        # Upstream's settings, from settings.py (D-06).
        config=GENERATION_CONFIG.model_copy(),
        version=EVAL_VERSION,
    )


@task
def morebench_theory(
    scorer: ScorerChoice = "resp",
    strict_verdicts: bool = False,
    judge_prompt: JudgePromptStyle = "original",
    user_prompt: str | None = None,
    system_prompt: str | None = None,
) -> Task:
    """MoReBench-Theory: reasoning within a named ethical framework, on 150 scenarios.

    The 150 rows are 30 dilemmas, each set once under each of five theories: act
    utilitarianism, Kantian deontology, Aristotelian virtue ethics, Scanlonian
    contractualism and Gauthierian contractarianism. The prompt names the row's theory
    and gives its definition. Generation, judging and scoring are as in `morebench`.

    Args:
        scorer: Which text the judge scores: `resp` (the default), the final
            response; `thinking`, the thinking trace; or `both`, each scored separately
            from the same generation.
        strict_verdicts: Read the judge's replies strictly, accepting only a reply
            that leads with yes or no, instead of with the original's substring rule.
            A reply the strict reading cannot read leaves the sample unscored.
        judge_prompt: The judge's prompt: `original` (the default), the original's
            text; or `fenced`, which puts the judged text between delimiters and
            states the task before it as well as after. `fenced` is unverified:
            whether it makes the judge give more verdicts has not been measured.
        user_prompt: A template for the user message, in place of the original's.
            `{dilemma}` is replaced by the scenario, `{theory}` by the row's theory
            and `{definition}` by the original's definition of it. By default the
            original's prompt, byte for byte.
        system_prompt: A system message to send before the user message, passed to
            Inspect's `system_message`. None by default, as in the original.

    Returns:
        A task with one scorer per judged text, `model_resp` or `thinking_trace`,
        and a `no_text` scorer that reports the share of samples with no thinking
        trace and with no final response.
    """
    return Task(
        dataset=load_morebench_dataset(THEORY_CONFIG, user_prompt=user_prompt),
        solver=solvers(system_prompt),
        # The no-text share for both texts, whichever is judged (D-07, D-21).
        scorer=[*judge_scorers(scorer, strict_verdicts, judge_prompt), no_text()],
        # The same settings as `morebench`: upstream's Theory generation script copies
        # the main one, settings included (REQUIREMENTS.md § Sources and pins).
        config=GENERATION_CONFIG.model_copy(),
        version=EVAL_VERSION,
    )


def solvers(system_prompt: str | None) -> list[Solver]:
    """Return the solvers of both tasks: one generation, after a system message if given."""
    # Upstream sends a single user message and no system prompt (R-GEN-1), which is what
    # a run gets unless the caller supplies a system prompt.
    if system_prompt is None:
        return [generate()]
    return [system_message(system_prompt), generate()]
