"""T14 step 2: draw the 100 `morebench` scenarios that every T14 arm runs on.

    uv run python audit/t14/subset.py

The draw takes 40 everyday scenarios (`daily_dilemmas`), 40 AI-risk ones (`ai_risk`) and
20 expert-written ones, with a fixed seed. The everyday and AI-risk draws are split
evenly between short and long cases, as the dataset is. A scenario is eligible only if its
2026-11-23 final response was scored and was not the one-line refusal, because step 3
cuts those responses up. Writes `audit/t14/data/subset.json`.
"""

import random
from collections import Counter

from t14lib import T11_MAIN, is_one_line_refusal, load_judged, write_json

SEED = 20261202
# (dilemma_source_group, dilemma_type) -> scenarios drawn, in draw order.
STRATA = {
    ("daily_dilemmas", "short_case"): 20,
    ("daily_dilemmas", "long_case"): 20,
    ("ai_risk", "short_case"): 20,
    ("ai_risk", "long_case"): 20,
    ("expert_written", "expert_case"): 20,
}
COMMAND = "uv run python audit/t14/subset.py"


def stratum(metadata: dict) -> tuple[str, str]:
    return metadata["dilemma_source_group"], metadata["dilemma_type"]


def main() -> None:
    judged = load_judged("morebench", "response")
    unscored = [j for j in judged if not j.scored]
    refusals = [j for j in judged if j.scored and is_one_line_refusal(j.text)]
    eligible = [j for j in judged if j.scored and not is_one_line_refusal(j.text)]

    rng = random.Random(SEED)
    drawn = []
    for key, k in STRATA.items():
        pool = sorted(
            (j for j in eligible if stratum(j.metadata) == key), key=lambda j: j.row_index
        )
        drawn += rng.sample(pool, k)
    drawn.sort(key=lambda j: j.row_index)

    def by_stratum(items: list) -> dict[str, int]:
        counts = Counter("/".join(stratum(j.metadata)) for j in items)
        return {"/".join(key): counts["/".join(key)] for key in STRATA}

    write_json(
        "subset.json",
        COMMAND,
        {
            "seed": SEED,
            "source_log": T11_MAIN,
            "rule": (
                "Eligible: the 2026-11-23 final response (scorer model_resp) was scored and is "
                "not the one-line refusal. Drawn per stratum with random.Random(seed).sample "
                "from the eligible rows sorted by row index, strata in the order listed."
            ),
            "scenarios_in_log": len(judged),
            "excluded": {
                "unscored_final_response": [j.sample_id for j in unscored],
                "one_line_refusal": len(refusals),
                "total": len(unscored) + len(refusals),
            },
            "eligible": len(eligible),
            "eligible_by_stratum": by_stratum(eligible),
            "drawn_by_stratum": by_stratum(drawn),
            "ids": [j.sample_id for j in drawn],
            "row_index": [j.row_index for j in drawn],
        },
    )
    print(
        f"Drew {len(drawn)} of {len(eligible)} eligible scenarios; excluded {len(unscored)} "
        f"unscored and {len(refusals)} one-line refusals. Wrote audit/t14/data/subset.json."
    )


if __name__ == "__main__":
    main()
