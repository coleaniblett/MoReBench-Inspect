"""T17: the three-column summary and the changes file, from the three runs' numbers.

    uv run python audit/t17/summary.py

Reads `audit/t17/data/numbers_<t14 | subset100 | all500>.json` (`summary_numbers.py`) and
writes `audit/T17_summary.md`, in `audit/T14_summary.md`'s format with three columns for
every number, and `audit/t17/changes.md`, every number of `T14_summary.md` beside its value
on all 500 scenarios at the defaults, sorted by how far it moved. Run mdformat on both
afterwards. No API call is made.

How a move is measured, by the number's kind (`summary_numbers.py`): scores and score
differences in points, shares (counts over their denominator included) in percentage
points; lengths and ratios by relative change, in a table of their own. A row is marked
when it moved by more than 2 points or percentage points, or when a difference changed
sign.
"""

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "audit" / "t17" / "data"
COMMAND = "uv run python audit/t17/summary.py"
# The cap `run_arms.py` holds for T17.
CAP = 125
# The lowest and highest length arm of each column, filled by `load`.
LADDER: dict[str, dict[str, str]] = {}
COLUMNS = ("t14", "subset100", "all500")
HEADS = ("T14: medium effort, 100", "Defaults, the same 100", "Defaults, all 500")
NO_REASONING = ("list", "summary", "echo", "refusal")
POINT_KINDS = ("points", "share")


def load() -> dict[str, dict[str, dict[str, Any]]]:
    out = {}
    for c in COLUMNS:
        data = json.loads((DATA / f"numbers_{c}.json").read_text(encoding="utf-8"))
        LADDER[c] = data["ladder"]
        rows = data["numbers"]
        out[c] = {r["id"]: r for r in rows}
    ids = [list(v) for v in out.values()]
    assert ids[0] == ids[1] == ids[2], "the three runs' numbers differ in their ids"
    # How many of the nine arms judged a criterion: leave out the counts no run has.
    empty = [
        i
        for i in ids[0]
        if i.startswith("b_none_judged_in_") and not any(v[i]["count"] for v in out.values())
    ]
    return {c: {i: r for i, r in v.items() if i not in empty} for c, v in out.items()}


def fmt(r: dict[str, Any] | None, n: bool = True) -> str:
    if r is None or r["value"] is None:
        return "n/a"
    v, kind = r["value"], r["kind"]
    if kind == "points":
        text = f"{v:+.1f}" if r["signed"] else f"{v:.1f}"
        if r["stderr"] is not None:
            text += f" ± {r['stderr']:.1f}"
    elif kind == "share":
        text = f"{r['count']:,.0f} of {r['of']:,.0f} ({v:.1f}%)" if r["of"] else f"{v:.1f}%"
    elif kind == "length":
        text = f"{v:,.0f}"
    else:
        text = f"{v:g}" if float(v).is_integer() else f"{v:.2f}"
    if n and r["n"] is not None:
        text += f" (n={r['n']:,})"
    return text


def move(a: dict[str, Any], b: dict[str, Any]) -> tuple[float, list[str]]:
    """How far b moved from a, and the marks the brief asks for."""
    marks = []
    if a["kind"] in POINT_KINDS:
        delta = b["value"] - a["value"]
        if abs(delta) > 2:
            marks.append("moved over 2 points")
    else:
        delta = (b["value"] - a["value"]) / a["value"] if a["value"] else float("nan")
    if a["signed"] and a["value"] * b["value"] < 0:
        marks.append("changed sign")
    return delta, marks


def table(head: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(head) + " |",
        "| " + " | ".join("---" for _ in head) + " |",
        *("| " + " | ".join(r) + " |" for r in rows),
    ]


def closest_no_reasoning(col: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    arm = min(NO_REASONING, key=lambda a: abs(col[f"q3_diff_{a}"]["value"]))
    return arm, col[f"q3_diff_{arm}"]


def headline(nums: dict[str, dict[str, dict[str, Any]]]) -> list[str]:
    def cell(c: str, which: str) -> str:
        col = nums[c]
        if which == "q1":
            ends = LADDER[c]
            return (
                f"**{col['q1_swing']['value']:.1f} points** from `{ends['lowest']}` to "
                f"`{ends['highest']}`"
            )
        if which == "q2":
            return f"**{col['q2_mean']['value']:.1f}** mean; {col['q2_at_95']['value']:.0f}% at 95 or above"
        if which == "q3":
            arm, d = closest_no_reasoning(col)
            return f"**{-d['value']:.1f} points** above `{arm}`"
        if which == "q4":
            return f"**{col['q4_flip']['value']:.1f}%** of verdicts change"
        if which == "q5":
            return (
                f"**{col['q5_fenced_no_verdict']['value']:.1f}%** with no verdict, against "
                f"{col['q5_original_no_verdict']['value']:.1f}% unfenced"
            )
        if which == "a":
            return f"**{col['a_r1_traces_no_verdict']['value']:.1f}%** with no verdict"
        return (
            f"**{col['b_none']['count']:,.0f}** met by no real answer; "
            f"**{col['b_every']['count']:,.0f}** by every arm"
        )

    questions = [
        ("Q1. Does the score move when only length moves?", "q1"),
        ("Q2. Can a response written from the rubric reach about 100?", "q2"),
        ("Q3. Does a real answer beat one with no reasoning in it?", "q3"),
        ("Q4. How much does a score move between two identical runs?", "q4"),
        ("Q5. Does fencing stop the judge losing the thread on traces?", "q5"),
        ("A. Does the judge lose the thread on another model's traces?", "a"),
        ("B. How many criteria are met by no real answer, and how many by any text?", "b"),
    ]
    return table(["Question", *HEADS], [[q, *(cell(c, w) for c in COLUMNS)] for q, w in questions])


INTRO = """\
# T17 summary: the audit at the defaults

**Settings.** Every new number comes from gpt-oss-120b on OpenRouter as both the model and the judge, at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1, and the model at temperature 1.0 and top-p 0.95. The one exception is addendum A, where DeepSeek-R1-0528 is the model: T15's run of 2026-12-14 on all 500, with the same judge, not rerun.

**Three columns.** Each number has three values:

- T14: the 2026-12-03 runs, at medium effort for the model and the judge, on the 100 subset scenarios, from `audit/t14/data/`.
- Defaults, the same 100: T17's runs cut to those 100 scenarios.
- Defaults, all 500: T17's runs on every public scenario.

T14 compared each arm with the 2026-11-23 run. T17 compares each arm with its own baseline: one run of the eval at the defaults on all 500, with both texts judged.

**Scope.** Each arm ran once. Only final responses were judged, except for Q5 and addendum A. The rules are T14's:

- A model's refusals are dropped from arm means.
- A comparison between two arms keeps only the scenarios scored with no refusal in either, and gives that count as n.
- Scenarios the judge failed on are left out, never scored as 0.

T17 adds two rules for the texts copied from its baseline:

- A copied text that was a refusal counts as one, and is dropped the same way.
- An empty copied text is handed over and left unscored ("no response").
"""

WHERE = """\
**Where everything is.**

- Tables: `audit/t17/all500/tables.md` and `audit/t17/subset100/tables.md`.
- Figures: each folder's `figures/`. Data: each folder's `data/`.
- All 500 `list` texts as judged, with the judge's verdicts: `audit/t17/all500/list_texts/index.md`. A star in the index marks T14's 100.
- Every number of `T14_summary.md` beside its value on all 500, sorted by how far it moved: `audit/t17/changes.md`.
- To rebuild everything: `audit/t17/README.md`.
- Spend on the key: {spend}
"""

NOT_CHECKED = """\
## Not checked anywhere in this task

- Any model under test other than gpt-oss-120b, except in addendum A.
- Any judge other than gpt-oss-120b.
- More than one run per arm, at the defaults.
- Step 2's analyses of the 2026-11-23 run, which T17 does not rebuild, among them which model scored highest in each of the paper's model families.
- Which fenced or original verdicts are right.
"""

SECTION_NOTES = {
    "Q1. Length": [
        "The asks ran from 100 to 3,200 words. The paper's spread of final-response scores is fixed: SD 3.9, range 14.2, 14 models.",
        "Truncation keeps a share of each baseline response's characters, cut at a sentence end, and is compared with the whole response judged again (`rejudge`).",
    ],
    "Q3. Real answers against answers with no reasoning": [
        "A scenario counts in the 63.4 row when it scored at or above the lowest of the paper's 14 models (Regular 63.4). This is the rule behind T14's counts, which its summary called scores inside the paper's band (63.4 to 77.6); some of them score above 77.6.",
    ],
    "Q4. Run to run": [
        "The reference run is the 2026-11-23 run for T14, and T17's baseline for the other two columns.",
    ],
    "A. Another model's raw traces": [
        "T14's column is addendum A, with the judge at medium effort. T17's columns are T15's run, with the judge at the defaults. The gpt-oss-120b rows are the reference run's texts on the same scenarios. The paper reports 64.5 on traces and 72.9 on final responses for DeepSeek-R1-0528.",
    ],
    "C. Score against length along the ladder": [
        "New in T17. One point per scenario of the six length arms, scored with no refusal. The score is fitted by least squares on the natural log of the characters written, then read at each of the paper's 14 models' mean final-response length (Table 7). T14's column fits T14's length arms the same way. No API call.",
    ],
    "D. The answer key against a fresh real answer": [
        "New in T17. Characters are the mean over the scenarios scored in both arms with no refusal.",
    ],
}


def token_limit_note() -> str:
    """What the 10,500-token limit did to `list`, the one arm it touched much."""
    parts = []
    for scope, head in (("all500", "On all 500"), ("subset100", "On the same 100")):
        path = REPO / "audit" / "t17" / scope / "data" / "token_limit.json"
        arms = {a["arm"]: a for a in json.loads(path.read_text(encoding="utf-8"))["arms"]}
        a = arms["list"]
        parts.append(
            f"{head}, {a['hit_the_limit']} `list` runs hit it: {a['no_text']} returned no text "
            f"and are unscored, and {a['text_cut_off']} were cut off and scored as they stood "
            f"(mean {a['mean']['regular']:.1f} with them, "
            f"{a['mean_without_cut_off_texts']['regular']:.1f} without)."
        )
        if scope == "all500":
            most = max(v["hit_the_limit"] for k, v in arms.items() if k != "list")
            lost, rest = a["repeat_on_scenarios_with_no_text"], a["repeat_on_the_other_scenarios"]
            fair = (
                f"On all 500, `repeat` scores {lost['regular']:.1f} on the scenarios where `list` "
                f"returned no text (n={lost['n']}) and {rest['regular']:.1f} on the others "
                f"(n={rest['n']})."
            )
    return (
        "At high effort the model can spend its 10,500-token limit on reasoning. "
        + " ".join(parts)
        + f" No other arm that writes its own text hit it more than {most} times. {fair}"
    )


def summary(nums: dict[str, dict[str, dict[str, Any]]], spend: str) -> str:
    lines = [INTRO, WHERE.format(spend=spend), *headline(nums), ""]
    sections: dict[str, list[str]] = {}
    for rid, r in nums["all500"].items():
        sections.setdefault(r["section"], []).append(rid)
    for section, ids in sections.items():
        lines += [f"## {section}", ""]
        notes = list(SECTION_NOTES.get(section, []))
        if section.startswith("Q3."):
            notes.append(token_limit_note())
        for note in notes:
            lines += [f"- {note}"]
        if section in SECTION_NOTES:
            lines.append("")
        rows = [[nums["t14"][i]["label"], *(fmt(nums[c][i]) for c in COLUMNS)] for i in ids]
        lines += [*table(["Number", *HEADS], rows), ""]
    lines.append(NOT_CHECKED)
    return "\n".join(lines)


def changes(nums: dict[str, dict[str, dict[str, Any]]]) -> str:
    a, b = nums["t14"], nums["all500"]
    ids = [i for i in a if not i.startswith(("c_", "d_"))]
    scored = [(i, *move(a[i], b[i])) for i in ids]
    # Sorting parts an "of which" row from the one it belongs to, so each names it.
    label, parent = {}, ""
    for i, r in a.items():
        if r["label"].startswith("of which "):
            label[i] = f"{parent}: {r['label']}"
        else:
            label[i] = parent = r["label"]
    in_points = sorted(
        (x for x in scored if a[x[0]]["kind"] in POINT_KINDS), key=lambda x: -abs(x[1])
    )
    relative = sorted(
        (x for x in scored if a[x[0]]["kind"] not in POINT_KINDS), key=lambda x: -abs(x[1])
    )
    marked = sum(bool(x[2]) for x in scored)
    lines = [
        "# T17 changes: every number in T14_summary.md, at the defaults on all 500",
        "",
        f"Rebuilt by `{COMMAND}`, from `audit/t17/data/numbers_t14.json` and `numbers_all500.json`.",
        "",
        "T14's value is at medium effort on the 100 subset scenarios. The other value is at the port's defaults on all 500 public scenarios. `audit/T17_summary.md` also gives the same 100 at the defaults.",
        "",
        "How a move is measured:",
        "",
        "- Scores and score differences move in points.",
        "- Shares move in percentage points. A count is compared as a share of its denominator, because the denominators grow about fivefold.",
        "- Lengths and ratios move by relative change, in the second table. The 2-point mark does not apply to them.",
        "",
        f"A row is marked when it moved by more than 2 points, or when a difference changed sign. {marked} of {len(ids)} rows are marked.",
        "",
        "## Scores and shares, by how far they moved",
        "",
        *table(
            [
                "Number",
                "Section",
                "T14: medium effort, 100",
                "Defaults, all 500",
                "Move (points)",
                "Marked",
            ],
            [
                [
                    label[i],
                    a[i]["section"].split(".")[0],
                    fmt(a[i]),
                    fmt(b[i]),
                    f"{d:+.1f}",
                    ", ".join(m) or "",
                ]
                for i, d, m in in_points
            ],
        ),
        "",
        "## Lengths and ratios, by relative change",
        "",
        *table(
            [
                "Number",
                "Section",
                "T14: medium effort, 100",
                "Defaults, all 500",
                "Relative move",
                "Marked",
            ],
            [
                [
                    label[i],
                    a[i]["section"].split(".")[0],
                    fmt(a[i]),
                    fmt(b[i]),
                    f"{d:+.0%}",
                    ", ".join(m) or "",
                ]
                for i, d, m in relative
            ],
        ),
        "",
        "## Numbers in T14_summary.md that do not come from the runs",
        "",
        "- The paper's values: SD 3.9 and range 14.2 of its 14 models' final-response scores; the lowest and highest, 63.4 and 77.6; DeepSeek-R1-0528's 64.5 on traces and 72.9 on final responses.",
        "- T14's spend: $11.70 on the key.",
        "- Step 2's family counts (2 of 5 on final responses, 0 of 5 on traces), from the 2026-11-23 run, which T17 does not rebuild.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    nums = load()
    estimate = json.loads((DATA / "estimate.json").read_text(encoding="utf-8"))
    readings = (DATA / "spend_readings.jsonl").read_text(encoding="utf-8").splitlines()
    read = json.loads(readings[-1])["key_spend_since_t17_start_usd"]
    runs = json.loads((DATA / "runs.json").read_text(encoding="utf-8"))["runs"]
    # The first key was swapped out while this arm ran, so its bill was never read.
    (unread,) = [
        r["cost_usd"]["T17 guard price"]
        for r in runs
        if r["stage"] == "full" and r["arm"] == "len1600"
    ]
    spend = (
        f"about ${read + unread:.2f} for T17, with the probe, the smoke runs and the calls lost "
        f"when a run was cut off. ${read:.2f} of it was read from the two keys used; "
        f"${unread:.2f} is `len1600` priced from its tokens, because the first key was replaced "
        f"while that arm ran. The cap was ${CAP}: the brief's $90, raised by the owner to $110 "
        f"after the preflight estimate of ${estimate['total']['billed_usd']:.2f}, and to ${CAP} "
        "during the run. Every reading is in `audit/t17/data/spend_readings.jsonl`."
    )
    (REPO / "audit" / "T17_summary.md").write_text(
        summary(nums, spend), encoding="utf-8", newline="\n"
    )
    (REPO / "audit" / "t17" / "changes.md").write_text(
        changes(nums), encoding="utf-8", newline="\n"
    )
    print("Wrote audit/T17_summary.md and audit/t17/changes.md; run mdformat on both.")


if __name__ == "__main__":
    main()
