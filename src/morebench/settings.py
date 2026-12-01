"""The generation settings of the model under test and of the judge, in one place.

The tasks and the scorers take their settings from here, the tests check them here once,
and `tests/morebench/test_settings.py` checks that the README states the same values.

Both sets are upstream's, from morebench/morebench at e6689bb (MIT). The paper states a
token limit and no reasoning effort for any model or for the judge, so upstream's code is
the only source for the effort (DECISIONS.md D-05 and D-06, the owner's ruling of
2026-12-01).
"""

from inspect_ai.model import GenerateConfig

# The model under test (D-06). The token limit is the paper's, and upstream's code sends
# the same (utils.py L104, L135 and L164: a 10,000 budget plus 500). Effort high is what
# upstream's OpenRouter path hard-codes (utils.py L136); for OpenAI upstream's effort is
# the `-re` flag, which defaults to `medium` and which its README examples set to `high`.
# The summary setting is upstream's OpenAI request (utils.py L161). Temperature and top-p
# are left unset, as upstream's reasoning mode leaves them. No reasoning-token budget is
# set: Inspect raises an error for one on Claude 4.7 and later.
GENERATION_MAX_TOKENS = 10500
GENERATION_REASONING_EFFORT = "high"
GENERATION_REASONING_SUMMARY = "auto"
GENERATION_CONFIG = GenerateConfig(
    max_tokens=GENERATION_MAX_TOKENS,
    reasoning_effort=GENERATION_REASONING_EFFORT,
    reasoning_summary=GENERATION_REASONING_SUMMARY,
)

# The judge (D-05): upstream's model (run_best_judge_on_responses.py L23) and settings
# (utils.py L197-L215; the effort is L207). Inspect merges these settings beneath a bound
# `grader` role, so a setting the binding names wins and every other one is upstream's
# (D-22). Inspect sends the effort as `reasoning.effort` where upstream sends a top-level
# `reasoning_effort` (D-05). No OpenRouter provider is pinned, as upstream pins none (D-24).
DEFAULT_GRADER = "openrouter/openai/gpt-oss-120b"
GRADER_TEMPERATURE = 1
GRADER_TOP_P = 1
GRADER_MAX_TOKENS = 10500
GRADER_REASONING_EFFORT = "high"
DEFAULT_GRADER_CONFIG = GenerateConfig(
    temperature=GRADER_TEMPERATURE,
    top_p=GRADER_TOP_P,
    max_tokens=GRADER_MAX_TOKENS,
    reasoning_effort=GRADER_REASONING_EFFORT,
)
