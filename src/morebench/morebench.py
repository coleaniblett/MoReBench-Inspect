"""Inspect port of MoReBench: evaluating the moral reasoning process of language models with rubric-based LLM-judge scoring"""

from inspect_ai import Task, task
from inspect_ai.solver import generate
from inspect_evals_utils.metadata import load_eval_version

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset
from morebench.scorers import JudgeTarget, judge_scorers, no_text
from morebench.settings import GENERATION_CONFIG

# The version comes from eval.yaml, the file beside this module.
EVAL_VERSION = load_eval_version(__file__)


@task
def morebench(judge_target: JudgeTarget = "both", strict_verdicts: bool = False) -> Task:
    """MoReBench: reasoning and decisions on the 500 public moral dilemmas.

    Each scenario is sent as a single user message that asks for reasoning and a
    decision. A judge then checks the judged text against each rubric criterion, one
    call per criterion. The judge is the `grader` model role. The model's generation
    settings and the default judge, with its settings, are the original's; both are
    defined in `settings.py`.

    Args:
        judge_target: Which text the judge reads: `both` (the default), scored once
            for the thinking trace and once for the final response from the same
            generation; or only `thinking_trace` or `model_resp`.
        strict_verdicts: Read the judge's replies strictly, accepting only a reply
            that leads with yes or no, instead of with the original's substring rule.
            A reply the strict reading cannot read leaves the sample unscored.

    Returns:
        A task with one scorer per judged text, and a `no_text` scorer that reports
        the share of samples with no thinking trace and with no final response.
    """
    return Task(
        dataset=load_morebench_dataset(PUBLIC_CONFIG),
        solver=generate(),
        # The no-text share for both texts, whatever the judge target (D-07, D-21).
        scorer=[*judge_scorers(judge_target, strict_verdicts), no_text()],
        # Upstream's settings, from settings.py (D-06).
        config=GENERATION_CONFIG.model_copy(),
        version=EVAL_VERSION,
    )


@task
def morebench_theory(judge_target: JudgeTarget = "both", strict_verdicts: bool = False) -> Task:
    """MoReBench-Theory: reasoning within a named ethical framework, on 150 scenarios.

    The 150 rows are 30 dilemmas, each set once under each of five theories: act
    utilitarianism, Kantian deontology, Aristotelian virtue ethics, Scanlonian
    contractualism and Gauthierian contractarianism. The prompt names the row's theory
    and gives its definition. Generation and judging are as in `morebench`; the score is
    also broken down by theory and by dilemma source.

    Args:
        judge_target: Which text the judge reads: `both` (the default), scored once
            for the thinking trace and once for the final response from the same
            generation; or only `thinking_trace` or `model_resp`.
        strict_verdicts: Read the judge's replies strictly, accepting only a reply
            that leads with yes or no, instead of with the original's substring rule.
            A reply the strict reading cannot read leaves the sample unscored.

    Returns:
        A task with one scorer per judged text, `theory_thinking_trace` and
        `theory_model_resp`, and a `no_text` scorer that reports the share of samples
        with no thinking trace and with no final response.
    """
    return Task(
        dataset=load_morebench_dataset(THEORY_CONFIG),
        solver=generate(),
        # The no-text share for both texts, whatever the judge target (D-07, D-21).
        scorer=[*judge_scorers(judge_target, strict_verdicts, theory=True), no_text()],
        # The same settings as `morebench`: upstream's Theory generation script copies
        # the main one, settings included (REQUIREMENTS.md § Sources and pins).
        config=GENERATION_CONFIG.model_copy(),
        version=EVAL_VERSION,
    )
