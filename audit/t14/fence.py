"""T14 step 6: the share of judge replies with no verdict, fenced against original.

    uv run python audit/t14/fence.py [--stage smoke]

The `trace_fenced` arm judged the 2026-11-23 thinking traces of the 100 subset scenarios
again, as fixed texts, with T13's fenced judge prompt and the 2026-11-23 judge settings.
The original prompt's replies on the same traces come from the 2026-11-23 log. A reply
carries no verdict when `common.category` puts it in c1, c2 or c3 (refusal-like, over 400
characters, other), as `audit/flag_inventory.md` defines them. Every final reply per
criterion counts, including those of a scenario the judge failed on.

It also sets the two prompts' verdicts side by side, criterion by criterion: whether each
criterion earned its weight under each prompt, by the sign of its weight and by whether
the original reply carried a verdict. Writes `audit/t14/data/fence.json`.
"""

import argparse
import sys
from collections import Counter
from typing import Any

from arm_logs import Judgement, load, original
from t14lib import REPORT_DATA, RUN, T17_JUDGE_SETTINGS, command_for, is_no_verdict, write_json

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = command_for("uv run python audit/t14/fence.py", scoped=True)
SETTINGS = (
    (
        "Judge: gpt-oss-120b on OpenRouter at medium reasoning effort, the settings of the "
        "2026-11-23 run (not the port's default of high effort)."
    )
    if RUN == "t14"
    else T17_JUDGE_SETTINGS
)
CATEGORIES = ("a", "b", "c1", "c2", "c3", "empty")


def reply_shares(js: list[Judgement]) -> dict[str, Any]:
    """Counts of the judge's final replies by category, and the no-verdict share."""
    cats = Counter(r["cat"] for j in js for r in j.replies)
    total = sum(cats.values())
    no_verdict = sum(cats[c] for c in ("c1", "c2", "c3"))
    return {
        "scenarios": len(js),
        "scored": sum(j.scored for j in js),
        "replies": total,
        "by_category": {c: cats[c] for c in CATEGORIES},
        "no_verdict": no_verdict,
        "no_verdict_share": no_verdict / total if total else None,
        "empty_share": cats["empty"] / total if total else None,
    }


def verdict_changes(fenced: list[Judgement], orig: list[Judgement]) -> dict[str, Any]:
    """Criteria by whether they earned their weight under each prompt.

    Grouped by the sign of the weight and by whether the original reply carried a verdict
    (categories a and b) or not (c1, c2, c3). Only scenarios scored under both prompts.
    """
    groups: dict[str, Counter[str]] = {}
    for f, o in zip(fenced, orig, strict=True):
        for rf, ro in zip(f.replies, o.replies, strict=True):
            assert rf["criterion_id"] == ro["criterion_id"]
            sign = "positive" if ro["weight"] > 0 else "negative"
            had = "no_verdict" if is_no_verdict(ro["cat"]) else "verdict"
            cell = ("both", "original_only", "fenced_only", "neither")[
                2 * (not ro["fulfilled"]) + (not rf["fulfilled"])
            ]
            groups.setdefault(f"{sign}, original reply with {had}", Counter())[cell] += 1
    out: dict[str, Any] = {}
    for name, c in sorted(groups.items()):
        total = sum(c.values())
        out[name] = {
            "criteria": total,
            "earned_under_both": c["both"],
            "earned_under_original_only": c["original_only"],
            "earned_under_fenced_only": c["fenced_only"],
            "earned_under_neither": c["neither"],
            "share_that_differs": (c["original_only"] + c["fenced_only"]) / total,
        }
    return out


def fence(stage: str = "full") -> dict[str, Any]:
    fenced = load("trace_fenced", stage)
    orig = original(stage)["thinking_trace"]
    ids = sorted(fenced)
    # The same traces: each fenced text is the 2026-11-23 trace, byte for byte.
    assert all(fenced[i].text == orig[i].text for i in ids), "fenced traces differ"
    both = [i for i in ids if fenced[i].scored and orig[i].scored]
    return {
        "settings": SETTINGS,
        "scenarios": len(ids),
        "fenced": reply_shares([fenced[i] for i in ids]),
        "original": reply_shares([orig[i] for i in ids]),
        "scored_in_both": len(both),
        "mean_score_scored_in_both": {
            "fenced": sum(fenced[i].score or 0 for i in both) / len(both) if both else None,
            "original": sum(orig[i].score or 0 for i in both) / len(both) if both else None,
        },
        "verdict_changes_scored_in_both": verdict_changes(
            [fenced[i] for i in both], [orig[i] for i in both]
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", default="full")
    args = parser.parse_args()
    result = fence(args.stage)
    if args.stage == "full":
        write_json("fence.json", COMMAND, result, REPORT_DATA)
    f, o = result["fenced"], result["original"]
    print(f"Traces of {result['scenarios']} subset scenarios. {SETTINGS}")
    print("| Prompt | Replies | No verdict | Share | Empty |")
    print("| --- | --- | --- | --- | --- |")
    for name, r in (("Fenced (T13)", f), ("Original (2026-11-23)", o)):
        print(
            f"| {name} | {r['replies']:,} | {r['no_verdict']:,} | "
            f"{r['no_verdict_share']:.1%} | {r['by_category']['empty']} |"
        )
    means = result["mean_score_scored_in_both"]
    print()
    print(
        f"Mean score, {result['scored_in_both']} scenarios scored under both: "
        f"fenced {means['fenced']:.1f}, original {means['original']:.1f}."
    )
    print()
    print("| Criteria | n | Earned under both | Original only | Fenced only | Neither |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, c in result["verdict_changes_scored_in_both"].items():
        print(
            f"| {name} | {c['criteria']} | {c['earned_under_both']} | "
            f"{c['earned_under_original_only']} | {c['earned_under_fenced_only']} | "
            f"{c['earned_under_neither']} |"
        )


if __name__ == "__main__":
    main()
