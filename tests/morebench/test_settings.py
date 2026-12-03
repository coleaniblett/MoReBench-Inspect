from pathlib import Path

import morebench.settings
from morebench.settings import (
    DEFAULT_GRADER,
    DEFAULT_GRADER_CONFIG,
    GENERATION_CONFIG,
    GENERATION_MAX_TOKENS,
    GENERATION_REASONING_EFFORT,
    GRADER_MAX_TOKENS,
    GRADER_REASONING_EFFORT,
    GRADER_TEMPERATURE,
    GRADER_TOP_P,
)

README = Path(morebench.settings.__file__).with_name("README.md")


def test_the_generation_settings_are_upstreams() -> None:
    # D-06 and R-GEN-6: the paper's token limit, which upstream's code also sends, and
    # upstream's effort and summary setting. Nothing else is set: a reasoning-token
    # budget makes Inspect raise an error on Claude 4.7 and later, and the sampling
    # settings are left to the command line.
    assert GENERATION_CONFIG.model_dump(exclude_none=True) == {
        "max_tokens": 10500,
        "reasoning_effort": "high",
        "reasoning_summary": "auto",
    }


def test_the_default_judge_and_its_settings_are_upstreams() -> None:
    # R-JUDGE-3 and D-05: upstream's judge model and settings.
    assert DEFAULT_GRADER == "openrouter/openai/gpt-oss-120b"
    assert DEFAULT_GRADER_CONFIG.model_dump(exclude_none=True) == {
        "temperature": 1,
        "top_p": 1,
        "max_tokens": 10500,
        "reasoning_effort": "high",
    }


def test_the_readme_states_these_settings() -> None:
    # The README's two sentences on the defaults are rebuilt from the settings, so a
    # changed setting fails here until the README says the same.
    readme = README.read_text(encoding="utf-8")
    assert (
        f"The tasks set a {GENERATION_MAX_TOKENS:,}-token limit, {GENERATION_REASONING_EFFORT} "
        "reasoning effort and reasoning summaries, and leave temperature and top-p unset"
    ) in readme
    assert (
        f"The default judge is `{DEFAULT_GRADER}` with the original's settings: "
        f"temperature {GRADER_TEMPERATURE}, top-p {GRADER_TOP_P}, "
        f"a {GRADER_MAX_TOKENS:,}-token limit and {GRADER_REASONING_EFFORT} reasoning effort"
    ) in readme


def test_the_readmes_replication_command_runs_at_the_defaults() -> None:
    # Peer review items A1 and B4: the task's defaults, the README's replication command
    # and the decision record agree. The replication passes no reasoning effort, for
    # the model or for the judge, so it runs at the settings above.
    readme = README.read_text(encoding="utf-8")
    start = readme.index("### Replication at the defaults")
    section = readme[start : readme.index("### Comparison run at medium effort")]
    commands = [line for line in section.splitlines() if line.startswith("uv run inspect eval")]
    assert len(commands) == 2
    for command in commands:
        assert "reasoning-effort" not in command
        assert "reasoning_effort" not in command
        assert "--model-role" not in command
        assert "-T scorer=both" in command
