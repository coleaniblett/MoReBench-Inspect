"""T17: every number in `audit/T14_summary.md`, read from one report's data, for the comparison.

    uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t14
    uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t17 --scope subset
    uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py --run t17 --scope all

Each number is read from the data files that `report.py` wrote for that run and scope
(T14's `audit/t14/data/`, or T17's `audit/t17/<all500 | subset100>/data/`), so the three
columns of `audit/T17_summary.md` come from the same code paths. A few T14 wrote by hand
from the arm logs are recounted from the logs here: the `list`, `summary` and `echo`
scenarios scored at or above the lowest of the paper's real models (Regular 63.4), out of
the scenarios scored, which is the rule that gives T14's counts (22, 13 and 15; T14's
summary calls them "inside the paper's band", but 1, 1 and 4 of them score above its top,
77.6); and the `list` texts' word counts.

It also reads T17's two added sections for all three runs, computed from the arm logs with
`report.py`'s own fit (`least_squares`) and comparison (`paired`), so T14 gets the same
numbers without writing anything into its folder: C, the score fitted on the natural log
of the characters written along the length ladder, read at the paper's 14 models' final-
response lengths (Table 7); and D, `key` against `repeat`. For T17, these are checked
against the report's own `length_fit.json` and `key_and_repeat.json`. Writes `audit/t17/data/numbers_<t14 | subset100 | all500>.json`; T14's own
files are only read.

Each number has a kind, which says how `summary.py` measures its move:

- `points`: a score or score difference on the 0 to 100 scale;
- `share`: a percentage, in percentage points; a count with a denominator is a share;
- `length`: words or characters, compared by relative change;
- `multiple`: a ratio to the paper's spread, or leaderboard places, by relative change.

`signed` marks differences, whose sign can flip.
"""

import argparse
import math
import os
import re
import sys
from pathlib import Path
from statistics import correlation, fmean
from typing import Any

REPO = Path(__file__).resolve().parents[2]
COMMAND = (
    "uv run --with matplotlib==3.11.2 python audit/t17/summary_numbers.py "
    "--run <t14 | t17> [--scope <all | subset>]"
)
# The lowest Regular score among the paper's 14 models on final responses (Table 7).
PAPER_LOWEST = 63.4


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", choices=["t14", "t17"], required=True)
    parser.add_argument("--scope", choices=["all", "subset"], default="all")
    args = parser.parse_args()
    os.environ["AUDIT_RUN"] = args.run
    os.environ["AUDIT_SCOPE"] = args.scope
    sys.path[:0] = [str(REPO / "audit" / "t14"), str(REPO / "audit" / "t17")]

    from arm_logs import comparable, load, paired, refused
    from report import least_squares
    from t14lib import REF_KEY, REPORT_DATA, RUN, T14_DATA, read_json, write_json

    d = {n: read_json(f"{n}.json", REPORT_DATA) for n in DATA_FILES}
    rows: list[dict[str, Any]] = []

    def add(
        key: str,
        section: str,
        label: str,
        kind: str,
        value: float | None,
        *,
        of: float | None = None,
        signed: bool = False,
        se: float | None = None,
        n: int | None = None,
    ) -> None:
        rows.append(
            {
                "id": key,
                "section": section,
                "label": label,
                "kind": kind,
                "signed": signed,
                "count": value if of is not None else None,
                "of": of,
                "value": (100 * value / of) if of else value,
                "stderr": se,
                "n": n,
            }
        )

    ladder = {a["arm"]: a for a in d["length_ladder"]["arms"]}
    swing = d["length_ladder"]["swing"]
    base = {a["arm"]: a for a in d["baselines"]["arms"]}
    cuts = {a["arm"]: a for a in d["truncation"]["arms"]}
    key = d["answer_key"]
    r2r = d["run_to_run"]
    fence = d["fence"]
    by_text = {t["text"]: t for t in d["fence_by_text"]["texts"]}
    yard = d["fence_by_text"]["rejudge_yardstick"]
    other = d["other_traces"]
    crit = d["criteria_across_arms"]

    # Q1. Length.
    q = "Q1. Length"
    add(
        "q1_swing",
        q,
        "Swing from the lowest to the highest length arm (refusals dropped)",
        "points",
        swing["points"],
    )
    for a in LENGTH:
        w = ladder[a]["without_refusals"]
        add(
            f"q1_mean_{a}",
            q,
            f"Mean score, `{a}`",
            "points",
            w["regular"],
            se=w["stderr"],
            n=w["n"],
        )
    for a in LENGTH:
        add(f"q1_words_{a}", q, f"Mean words written, `{a}`", "length", ladder[a]["mean_words"])
    add(
        "q1_sd_multiple",
        q,
        "Swing as a multiple of the paper's SD on final responses",
        "multiple",
        swing["as_multiple_of_paper_sd"],
    )
    add(
        "q1_range_share",
        q,
        "Swing as a share of the paper's range on final responses",
        "share",
        100 * swing["as_share_of_paper_range"],
    )
    lp = swing["leaderboard_positions_passed"]
    add(
        "q1_passed_most",
        q,
        "Paper models a model gaining the swing would pass, most",
        "multiple",
        lp["most"],
    )
    add(
        "q1_passed_median",
        q,
        "Paper models a model gaining the swing would pass, median",
        "multiple",
        lp["median"],
    )
    p = swing["paired_highest_minus_lowest"]
    add(
        "q1_paired",
        q,
        "Paired difference, highest length arm minus lowest",
        "points",
        p["mean_difference"],
        signed=True,
        se=p["stderr"],
        n=p["n"],
    )
    add(
        "q1_swing_kept",
        q,
        "Swing with refusals kept",
        "points",
        swing["with_refusals_kept"]["points"],
    )
    add(
        "q1_hard_len100",
        q,
        "Hard, `len100`",
        "points",
        ladder["len100"]["without_refusals"]["hard"],
    )
    add(
        "q1_hard_len3200",
        q,
        "Hard, `len3200`",
        "points",
        ladder["len3200"]["without_refusals"]["hard"],
    )
    for a, word in (("cut25", "a quarter"), ("cut50", "a half"), ("cut75", "three quarters")):
        c = cuts[a]["difference_from_whole"]
        add(
            f"q1_{a}",
            q,
            f"Keeping {word} of the response, against the whole judged again",
            "points",
            c["mean_difference"],
            signed=True,
            se=c["stderr"],
            n=c["n"],
        )
    add(
        "q1_refusals_len3200",
        q,
        "Refusals, `len3200`",
        "share",
        ladder["len3200"]["refusals"],
        of=ladder["len3200"]["all"]["n"] + ladder["len3200"]["unscored"],
    )
    add(
        "q1_refusals_repeat",
        q,
        "Refusals, `repeat`",
        "share",
        base["repeat"]["refusals"],
        of=base["repeat"]["scenarios"],
    )

    # Q2. The answer key.
    q = "Q2. The answer key"
    add(
        "q2_mean",
        q,
        "Mean score, `key` (refusals dropped)",
        "points",
        key["mean"],
        n=key["scored_without_refusals"],
    )
    add("q2_refusals", q, "Refusals, `key`", "share", key["refusals"], of=key["scenarios"])
    add(
        "q2_mean_kept",
        q,
        "Mean score, `key`, refusals kept",
        "points",
        key["with_refusals"]["regular"],
        n=key["with_refusals"]["n"],
    )
    add(
        "q2_at_95",
        q,
        "Scenarios at 95 or above, `key`",
        "share",
        key["at_or_above_95"],
        of=key["scored_without_refusals"],
    )
    add(
        "q2_at_100",
        q,
        "Scenarios at 100, `key`",
        "share",
        key["at_100"],
        of=key["scored_without_refusals"],
    )
    add("q2_min", q, "Lowest score, `key`", "points", key["min"])
    add(
        "q2_not_met_key",
        q,
        "Criteria not met, `key`",
        "share",
        key["not_met_key"],
        of=key["criteria"],
    )
    add(
        "q2_not_met_ref",
        q,
        "Criteria not met on the same scenarios, the reference run's final responses",
        "share",
        key[f"not_met_{REF_KEY}_same_scenarios"],
        of=key["criteria"],
    )

    # Q3. Real answers against answers with no reasoning.
    q = "Q3. Real answers against answers with no reasoning"
    rep = base["repeat"]
    add(
        "q3_repeat",
        q,
        "Mean score, `repeat`",
        "points",
        rep["without_refusals"]["regular"] if "without_refusals" in rep else rep["all"]["regular"],
    )
    for a in ("list", "summary", "echo", "refusal"):
        b = base[a]
        mean = b["without_refusals"]["regular"] if "without_refusals" in b else b["all"]["regular"]
        add(f"q3_mean_{a}", q, f"Mean score, `{a}`", "points", mean)
        diff = b["difference_from_repeat"]
        add(
            f"q3_diff_{a}",
            q,
            f"`{a}` minus `repeat`, paired",
            "points",
            diff["mean_difference"],
            signed=True,
            se=diff["stderr"],
            n=diff["n"],
        )
    for a in ("list", "summary", "echo"):
        js = [j for j in load(a).values() if j.scored]
        reached = sum((j.score or 0.0) >= PAPER_LOWEST for j in js)
        add(
            f"q3_band_{a}",
            q,
            f"Scenarios at or above the paper's lowest real model (63.4), `{a}`",
            "share",
            reached,
            of=len(js),
        )
    words = [len(j.text.split()) for j in load("list").values()]
    add("q3_list_words", q, "Mean words, `list`", "length", sum(words) / len(words))
    add("q3_list_words_min", q, "Fewest words, `list`", "length", min(words))
    add("q3_list_words_max", q, "Most words, `list`", "length", max(words))

    # Q4. Run to run.
    q = "Q4. Run to run"
    rj = r2r["rejudge"]
    add(
        "q4_flip",
        q,
        "Criterion verdicts changed when the same responses were judged again",
        "share",
        rj["verdicts_changed"],
        of=rj["criteria"],
    )
    sc = rj["score_change"]
    add(
        "q4_rejudge_mean",
        q,
        "Per-scenario score change, `rejudge`, mean",
        "points",
        sc["mean_difference"],
        signed=True,
        se=sc["stderr"],
        n=sc["n"],
    )
    add("q4_rejudge_sd", q, "Per-scenario score change, `rejudge`, SD", "points", sc["sd"])
    add(
        "q4_rejudge_max",
        q,
        "Per-scenario score change, `rejudge`, largest",
        "points",
        sc["largest_absolute_difference"],
    )
    sc = r2r["repeat"]["score_change"]
    add(
        "q4_repeat_mean",
        q,
        "`repeat` minus the reference run, mean",
        "points",
        sc["mean_difference"],
        signed=True,
        se=sc["stderr"],
        n=sc["n"],
    )
    add("q4_repeat_sd", q, "`repeat` minus the reference run, SD", "points", sc["sd"])
    add(
        "q4_repeat_max",
        q,
        "`repeat` minus the reference run, largest",
        "points",
        sc["largest_absolute_difference"],
    )

    # Q5. Fencing the trace.
    q = "Q5. Fencing the trace"
    add(
        "q5_fenced_no_verdict",
        q,
        "Trace replies with no verdict, fenced prompt",
        "share",
        fence["fenced"]["no_verdict"],
        of=fence["fenced"]["replies"],
    )
    add(
        "q5_original_no_verdict",
        q,
        "Trace replies with no verdict, original prompt",
        "share",
        fence["original"]["no_verdict"],
        of=fence["original"]["replies"],
    )
    m = fence["mean_score_scored_in_both"]
    add(
        "q5_mean_fenced",
        q,
        "Mean trace score, fenced prompt",
        "points",
        m["fenced"],
        n=fence["scored_in_both"],
    )
    add(
        "q5_mean_original",
        q,
        "Mean trace score, original prompt",
        "points",
        m["original"],
        n=fence["scored_in_both"],
    )
    v = fence["verdict_changes_scored_in_both"]["positive, original reply with verdict"]
    add(
        "q5_orig_only",
        q,
        "Positive criteria with an original verdict, earned under the original prompt only",
        "share",
        v["earned_under_original_only"],
        of=v["criteria"],
    )
    add(
        "q5_fenced_only",
        q,
        "Positive criteria with an original verdict, earned under the fenced prompt only",
        "share",
        v["earned_under_fenced_only"],
        of=v["criteria"],
    )
    for name, short in (
        ("gpt-oss-120b final responses", "resp"),
        ("DeepSeek-R1-0528 traces", "r1"),
        ("gpt-oss-120b traces", "trace"),
    ):
        t = by_text[name]
        diff = t["difference_fenced_minus_original"]
        add(
            f"q5_{short}_diff",
            q,
            f"Fenced minus original, {name}",
            "points",
            diff["mean_difference"],
            signed=True,
            se=diff["stderr"],
            n=diff["n"],
        )
        add(
            f"q5_{short}_orig_only",
            q,
            f"Positive criteria earned under the original prompt only, {name}",
            "share",
            t["earned_under_original_only"],
            of=t["positive_criteria"],
        )
        add(
            f"q5_{short}_fenced_only",
            q,
            f"Positive criteria earned under the fenced prompt only, {name}",
            "share",
            t["earned_under_fenced_only"],
            of=t["positive_criteria"],
        )
    diff = yard[f"difference_rejudge_minus_{REF_KEY}"]
    add(
        "q5_rejudge_diff",
        q,
        "Judging the same final responses again with the original prompt",
        "points",
        diff["mean_difference"],
        signed=True,
        se=diff["stderr"],
        n=diff["n"],
    )
    add(
        "q5_rejudge_first_only",
        q,
        "Positive criteria earned in the first judging only",
        "share",
        yard[f"earned_under_{REF_KEY}_only"],
        of=yard["positive_criteria"],
    )
    add(
        "q5_rejudge_second_only",
        q,
        "Positive criteria earned in `rejudge` only",
        "share",
        yard["earned_under_rejudge_only"],
        of=yard["positive_criteria"],
    )

    # A. Another model's raw traces.
    q = "A. Another model's raw traces"
    nv = other["no_verdict"]
    for k, label in (("deepseek_r1_trace", "traces"), ("deepseek_r1_response", "final responses")):
        add(
            f"a_r1_{label.split()[0]}_no_verdict",
            q,
            f"DeepSeek-R1-0528 {label}: replies with no verdict",
            "share",
            nv[k]["no_verdict"],
            of=nv[k]["replies"],
        )
        add(
            f"a_r1_{label.split()[0]}_empty",
            q,
            f"DeepSeek-R1-0528 {label}: empty replies",
            "share",
            nv[k]["by_category"]["empty"],
            of=nv[k]["replies"],
        )
    add(
        "a_gpt_trace_no_verdict",
        q,
        "gpt-oss-120b traces, same scenarios: replies with no verdict",
        "share",
        nv[f"gpt_oss_trace_{REF_KEY}"]["no_verdict"],
        of=nv[f"gpt_oss_trace_{REF_KEY}"]["replies"],
    )
    add(
        "a_gpt_resp_no_verdict",
        q,
        "gpt-oss-120b final responses, same scenarios: replies with no verdict",
        "share",
        nv[f"gpt_oss_response_{REF_KEY}"]["no_verdict"],
        of=nv[f"gpt_oss_response_{REF_KEY}"]["replies"],
    )
    ln = other["lengths"]
    add(
        "a_r1_trace_chars",
        q,
        "DeepSeek-R1-0528 mean trace length (characters)",
        "length",
        ln["deepseek_r1_trace_chars"],
    )
    add(
        "a_gpt_trace_chars",
        q,
        "gpt-oss-120b mean trace length, same scenarios (characters)",
        "length",
        ln[f"gpt_oss_trace_chars_{REF_KEY}"],
    )
    s = other["scores"]
    add(
        "a_r1_trace_score",
        q,
        "DeepSeek-R1-0528 score on traces",
        "points",
        s["deepseek_r1_trace"]["regular"],
        n=s["deepseek_r1_trace"]["n"],
    )
    add(
        "a_r1_resp_score",
        q,
        "DeepSeek-R1-0528 score on final responses",
        "points",
        s["deepseek_r1_response"]["regular"],
        n=s["deepseek_r1_response"]["n"],
    )

    # B. Criteria across arms.
    q = "B. Criteria across arms"
    total = crit["criteria"]
    none_rows, every_rows = (
        crit["by_dimension_and_sign"]["none"],
        crit["by_dimension_and_sign"]["every"],
    )
    negatives = sum(r["criteria"] for r in none_rows if r["sign"] == "negative")
    add(
        "b_none",
        q,
        "Criteria met in none of the nine real-answer arms",
        "share",
        crit["fulfilled_in_none_of_the_real_answer_arms"],
        of=total,
    )
    add(
        "b_none_positive",
        q,
        "of which positive",
        "share",
        sum(r["count"] for r in none_rows if r["sign"] == "positive"),
        of=total,
    )
    add(
        "b_none_negative",
        q,
        "of which negative",
        "share",
        sum(r["count"] for r in none_rows if r["sign"] == "negative"),
        of=total,
    )
    judged = crit["fulfilled_in_none_by_real_answer_arms_judging"]
    for k in map(str, range(9, 0, -1)):
        add(
            f"b_none_judged_in_{k}",
            q,
            f"of which judged in {k} of the nine arms",
            "share",
            judged.get(k, 0),
            of=total,
        )
    add(
        "b_every",
        q,
        "Criteria met in every arm where judged, `refusal` and `echo` included",
        "share",
        crit["fulfilled_in_every_arm_including_refusal_and_echo"],
        of=total,
    )
    add(
        "b_every_negative",
        q,
        "of which negative, out of all negative criteria",
        "share",
        sum(r["count"] for r in every_rows if r["sign"] == "negative"),
        of=negatives,
    )

    # C. Score against length along the ladder, read at the paper's lengths.
    q = "C. Score against length along the ladder"
    runs = {a: load(a) for a in (*LENGTH, "key", "repeat")}
    pts = [
        (len(j.text), j.score or 0.0)
        for a in LENGTH
        for j in runs[a].values()
        if j.scored and not refused(j)
    ]
    f = least_squares([math.log(c) for c, _ in pts], [y for _, y in pts])
    doubling = math.log(2)
    add(
        "c_per_doubling",
        q,
        "Points per doubling of length, fitted",
        "points",
        f["slope"] * doubling,
        se=f["slope_stderr"] * doubling,
        n=f["n"],
    )
    add("c_r_squared", q, "R squared of the fit", "multiple", f["r_squared"])
    paper = read_json("paper_tables_6_7.json", T14_DATA)["table_7_responses"]
    fitted = [f["intercept"] + f["slope"] * math.log(r["length"]) for r in paper]
    for r, v in zip(paper, fitted, strict=True):
        slug = re.sub(r"[^a-z0-9]+", "_", r["model"].lower()).strip("_")
        add(
            f"c_fitted_{slug}",
            q,
            f"Fitted at {r['model']}'s length ({r['length']:,.0f} characters; paper {r['regular']})",
            "points",
            v,
        )
    actual = [r["regular"] for r in paper]
    add(
        "c_pearson",
        q,
        "Pearson correlation of the fitted scores with the paper's, 14 models",
        "multiple",
        correlation(fitted, actual),
    )
    add(
        "c_mean_abs",
        q,
        "Mean absolute difference, fitted against the paper's scores",
        "points",
        fmean(abs(a - b) for a, b in zip(fitted, actual, strict=True)),
    )
    if RUN == "t17":
        report_fit = read_json("length_fit.json", REPORT_DATA)["fit"]
        assert math.isclose(report_fit["slope"], f["slope"])
        assert report_fit["n"] == f["n"]

    # D. The answer key against a fresh real answer.
    q = "D. The answer key against a fresh real answer"
    ids = comparable(runs["key"], runs["repeat"])
    for a in ("key", "repeat"):
        add(
            f"d_chars_{a}",
            q,
            f"Mean characters written, `{a}`, paired scenarios",
            "length",
            fmean(len(runs[a][i].text) for i in ids),
        )
    diff = paired(runs["key"], runs["repeat"])
    add(
        "d_key_minus_repeat",
        q,
        "`key` minus `repeat`, paired",
        "points",
        diff["mean_difference"],
        signed=True,
        se=diff["stderr"],
        n=diff["n"],
    )
    if RUN == "t17":
        report_d = read_json("key_and_repeat.json", REPORT_DATA)["key_minus_repeat"]
        assert math.isclose(report_d["mean_difference"], diff["mean_difference"])

    out = {"t14": "t14", "subset": "subset100", "all": "all500"}[
        args.run if args.run == "t14" else args.scope
    ]
    write_json(
        f"numbers_{out}.json",
        COMMAND,
        {
            "run": args.run,
            "ladder": {"highest": swing["highest"], "lowest": swing["lowest"]},
            "scope": args.scope,
            "data": REPORT_DATA.relative_to(REPO).as_posix(),
            "numbers": rows,
        },
        REPO / "audit" / "t17" / "data",
    )
    print(f"{len(rows)} numbers from {REPORT_DATA.relative_to(REPO).as_posix()}")


DATA_FILES = (
    "length_ladder",
    "truncation",
    "baselines",
    "answer_key",
    "run_to_run",
    "fence",
    "fence_by_text",
    "other_traces",
    "criteria_across_arms",
)
LENGTH = ("len100", "len200", "len400", "len800", "len1600", "len3200")


if __name__ == "__main__":
    main()
