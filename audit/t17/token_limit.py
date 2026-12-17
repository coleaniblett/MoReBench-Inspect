"""T17: how often each arm's model ran into its 10,500-token limit, and what that did.

    uv run python audit/t17/run.py token_limit [--scope all | subset]

At high effort the model can spend the whole limit on reasoning. It then returns no text,
which leaves the scenario unscored (`no response`), or a text cut off part way, which is
scored as it stands. For each arm that writes its own text, this counts both and gives
the arm's mean score (refusals dropped, T14's rule) with and without the cut-off texts, and
its paired difference from `repeat` both ways. Writes `token_limit.json` to the report's
data folder.
"""

import math
from statistics import fmean, stdev
from typing import Any

from arm_logs import comparable, load, paired, refused
from inspect_ai.log import read_eval_log_samples
from t14lib import REPORT_DATA, SCOPE, T17_SETTINGS, newest_log, scope_ids, write_json

COMMAND = f"uv run python audit/t17/run.py token_limit --scope {SCOPE}"
ARMS = (
    "repeat", "list", "summary", "key",
    "len100", "len200", "len400", "len800", "len1600", "len3200",
)  # fmt: skip


def mean(js: dict[str, Any]) -> dict[str, float]:
    scores = [j.score or 0.0 for j in js.values() if j.scored and not refused(j)]
    return {
        "n": len(scores),
        "regular": fmean(scores),
        "stderr": stdev(scores) / math.sqrt(len(scores)) if len(scores) > 1 else 0.0,
    }


def main() -> None:
    keep = scope_ids()
    repeat = load("repeat")
    arms = []
    for arm in ARMS:
        hit, samples = {}, 0
        for s in read_eval_log_samples(str(newest_log(arm)), all_samples_required=False):
            if keep is not None and str(s.id) not in keep:
                continue
            samples += 1
            if s.output.stop_reason == "max_tokens":
                hit[str(s.id)] = bool(s.output.completion.strip())
        js = load(arm)
        lost = [i for i, text in hit.items() if not text]
        others = [i for i in js if i not in lost]
        whole = {i: j for i, j in js.items() if i not in hit}
        row = {
            "arm": arm,
            "scenarios": samples,
            "hit_the_limit": len(hit),
            "no_text": sum(not text for text in hit.values()),
            "text_cut_off": sum(hit.values()),
            "mean": mean(js),
            "mean_without_cut_off_texts": mean(whole),
        }
        if arm != "repeat" and lost:
            # Whether the scenarios with no text are ones a real answer scores low on.
            row["repeat_on_scenarios_with_no_text"] = mean({i: repeat[i] for i in lost})
            row["repeat_on_the_other_scenarios"] = mean({i: repeat[i] for i in others})
        if arm != "repeat":
            row["difference_from_repeat"] = paired(js, repeat)
            row["difference_from_repeat_without_cut_off_texts"] = paired(whole, repeat)
            assert row["difference_from_repeat"]["n"] == len(comparable(js, repeat))
        arms.append(row)
        print(
            f"{arm:8s} limit {len(hit):3d} of {samples}: no text {row['no_text']}, cut off "
            f"{row['text_cut_off']}; mean {row['mean']['regular']:.1f} (n={row['mean']['n']}), "
            f"without the cut-off texts {row['mean_without_cut_off_texts']['regular']:.1f}"
        )
    write_json(
        "token_limit.json",
        COMMAND,
        {"settings": T17_SETTINGS, "token_limit": 10500, "arms": arms},
        REPORT_DATA,
    )


if __name__ == "__main__":
    main()
