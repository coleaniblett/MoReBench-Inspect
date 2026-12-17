"""T14 step 7: every table and figure of the audit runs, rebuilt from the logs.

    uv run --with matplotlib==3.11.2 python audit/t14/report.py

This is the one command. It reruns step 2 (`free_analyses.py`, `figures.py`) and step 6
(`fence.py`), then builds step 7 and the two addenda from the arms' logs in
`logs/t14/full/`:

1. the length ladder (Q1), 2. truncation (Q1), 3. the baselines ladder (Q2, Q3),
4. the answer key (Q2), 5. a reading pack of 25 unmet `key` criteria, 6. run to run (Q4),
7. the fence (Q5), A. another model's traces (`other_traces`), B. criteria across arms.

Data go to `audit/t14/data/`, figures to `audit/figures/`, and every table to
`audit/t14/tables.md`. The reading pack and addendum B's examples, which Cole reads by
hand, go to `audit/t14/reading_pack.md` and `audit/t14/criteria_across_arms.md`.
`--stage smoke` runs steps 7, A and B on the smoke test's 3 scenarios instead, and writes
only under `logs/t14/smoke/report/`, to try the script.

Rules for every number:
- A scenario the judge failed on is unscored, as the eval leaves it (D-04), and is left
  out of means. Each arm's table says how many.
- A refusal is the one-line refusal or a response under 400 characters that opens like
  one (`arm_logs.is_refusal`). Where a generated arm has refusals its numbers are given
  with and without them; comparisons between arms use only scenarios scored in both with
  no refusal in either, and say how many that leaves. The `refusal` arm is a refusal by
  design and is never dropped.
- Regular, standard error, length and Hard come from the port's own `table_numbers`.

T17 (`uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope <all |
subset>`) builds the same tables, figures and data from T17's logs, against its 2026-12-16
baseline, into `audit/t17/all500/` or, cut to T14's 100 scenarios, `audit/t17/subset100/`.
Addendum A is T15's DeepSeek-R1-0528 run, not rerun. Step 2's analyses of the 2026-11-23
run are not rebuilt. T17 adds two sections: C, score against length along the ladder,
fitted and read at the paper's 14 models' lengths; and D, `key` against `repeat`.
"""

import argparse
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median, stdev
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from arm_logs import Judgement, comparable, load, original, paired, positions_spanned, refused
from arms import FIXED_ARMS, GENERATE_ARMS, LENGTH_ARMS, read_inputs
from fence import reply_shares
from figures import DPI, GREY, TEXT, TEXT_2, WIDTH, style
from t14lib import (
    FIGURES,
    LOGS,
    REF,
    REF_KEY,
    REPO,
    REPORT,
    REPORT_DATA,
    RUN,
    SCOPE,
    T14,
    T14_DATA,
    T17_SETTINGS,
    T17_SETTINGS_NOTE,
    command_for,
    inputs_dir,
    read_json,
    write_json,
)

from morebench.tables import table_numbers

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = command_for("uv run --with matplotlib==3.11.2 python audit/t14/report.py", scoped=True)
SETTINGS = (
    (
        "gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning "
        "effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not "
        "the port's defaults (high effort)."
    )
    if RUN == "t14"
    else T17_SETTINGS
)
SETTINGS_NOTE = (
    "gpt-oss-120b, model and judge at medium effort (2026-11-23 settings), not the port's defaults"
    if RUN == "t14"
    else T17_SETTINGS_NOTE
)
# How a report's scenarios are named: T14's 100 and T17's cut to them are "subset" ones.
SCOPE_WORD = "subset " if RUN == "t14" or SCOPE == "subset" else ""
# The run every arm is compared with, as a phrase after "gpt-oss-120b".
REF_IN = "on 2026-11-23" if RUN == "t14" else "in the 2026-12-16 baseline"
SEED = 20261202
LENGTH = tuple(LENGTH_ARMS)
LADDER = (*LENGTH, "repeat")
CUTS = ("cut25", "cut50", "cut75", "rejudge")
BASELINES = ("refusal", "echo", "summary", "list", "repeat", "key")
REAL = ("repeat", "rejudge", *LENGTH, "key")
ALL_ARMS = (*FIXED_ARMS, *GENERATE_ARMS, "repeat")
BLUE, ORANGE = "#257de0", "#f47230"
BAND = "#d9d9d9"


class Out:
    """Where this stage writes: the repo for the full run, `logs/t14/smoke/report/` else."""

    def __init__(self, stage: str) -> None:
        self.stage = stage
        self.full = stage == "full"
        self.root = REPORT if self.full else LOGS / "smoke" / "report"
        self.figures = FIGURES if self.full else self.root / "figures"
        self.data = REPORT_DATA if self.full else self.root / "data"
        self.tables: list[str] = []
        for d in (self.root, self.figures, self.data):
            d.mkdir(parents=True, exist_ok=True)

    def json(self, name: str, payload: dict[str, Any]) -> None:
        if self.full:
            write_json(name, COMMAND, payload, REPORT_DATA)
        else:
            text = json.dumps({"command": COMMAND, **payload}, indent=1, ensure_ascii=False)
            (self.data / name).write_text(text + "\n", encoding="utf-8", newline="\n")

    def table(self, title: str, lines: list[str]) -> None:
        self.tables += [f"## {title}", "", *lines, ""]
        print("\n".join([f"## {title}", "", *lines, ""]))

    def text(self, name: str, content: str) -> None:
        (self.root / name).write_text(content, encoding="utf-8", newline="\n")

    def figure(self, fig: plt.Figure, name: str) -> None:
        fig.savefig(self.figures / name, dpi=DPI, facecolor="white")
        plt.close(fig)


# --- Numbers -----------------------------------------------------------------------------


def numbers(js: list[Judgement]) -> dict[str, float]:
    """The port's run-level numbers over the scored scenarios: n, regular, SE, length, hard."""
    rows = [j.row for j in js if j.scored]
    found = table_numbers(rows, ())
    return {"n": len(rows), **{k: found[k] for k in ("regular", "stderr", "length", "hard")}}


def arm_summary(arm: str, js: dict[str, Judgement]) -> dict[str, Any]:
    vals = list(js.values())
    summary: dict[str, Any] = {
        "arm": arm,
        "scenarios": len(vals),
        "unscored": sum(not j.scored for j in vals),
        "unscored_reasons": dict(Counter(j.reason for j in vals if not j.scored)),
        "one_line_refusals": sum(j.one_line_refusal for j in vals) if arm != "refusal" else None,
        "refusals": sum(refused(j) for j in vals),
        "mean_words": fmean(len(j.text.split()) for j in vals),
        "all": numbers(vals),
    }
    if summary["refusals"]:
        summary["without_refusals"] = numbers([j for j in vals if not refused(j)])
    return summary


def headline(summary: dict[str, Any]) -> dict[str, float]:
    """The numbers comparisons use: without refusals where the arm has any."""
    return summary.get("without_refusals", summary["all"])


def with_refusals(arms: Any, summaries: dict) -> str:
    """The line that gives, for each arm with refusals, its mean with them kept."""
    kept = "; ".join(
        f"`{a}` {summaries[a]['all']['regular']:.1f} (n={summaries[a]['all']['n']})"
        for a in arms
        if summaries[a]["refusals"]
    )
    return f"Arms with refusals are given without them; with them: {kept or 'none'}."


def fmt(x: Any, digits: int = 1) -> str:
    if x is None:
        return "-"
    if isinstance(x, float):
        return "-" if math.isnan(x) else f"{x:,.{digits}f}"
    return f"{x:,}" if isinstance(x, int) else str(x)


def md(headers: list[str], rows: list[list[Any]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "|" + " --- |" * len(headers),
        *("| " + " | ".join(fmt(c) for c in r) + " |" for r in rows),
    ]


def sign(weight: int) -> str:
    return "positive" if weight > 0 else "negative"


# --- Figures -----------------------------------------------------------------------------


def band(ax: plt.Axes, low: float, high: float, label: str, horizontal: bool = True) -> None:
    span = ax.axhspan if horizontal else ax.axvspan
    span(low, high, color=BAND, alpha=0.6, zorder=0, linewidth=0, label=label)


def titled(ax: plt.Axes, title: str, note: bool = True) -> None:
    """A left-aligned title; one-panel figures carry the settings note under it."""
    ax.set_title(title, color=TEXT, loc="left", fontsize=11.5, pad=20 if note else 8)
    if note:
        ax.text(
            0, 1.012, SETTINGS_NOTE, transform=ax.transAxes, color=TEXT_2, fontsize=8, va="bottom"
        )


def noted(fig: plt.Figure) -> None:
    """The settings note once, under a figure of several panels."""
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.text(0.01, 0.01, SETTINGS_NOTE, color=TEXT_2, fontsize=8, va="bottom")


# --- 1. Length ladder --------------------------------------------------------------------


def length_ladder(out: Out, runs: dict, summaries: dict, paper: dict) -> dict[str, Any]:
    regular = [r["regular"] for r in paper["table_7_responses"]]
    hard = [r["hard"] for r in paper["table_7_responses"]]
    paper_sd, paper_range = stdev(regular), max(regular) - min(regular)
    rows, table = [], []
    for arm in LADDER:
        s, h = summaries[arm], headline(summaries[arm])
        diff = paired(runs[arm], runs["repeat"]) if arm != "repeat" else None
        rows.append(
            {
                "arm": arm,
                "asked_words": LENGTH_ARMS.get(arm),
                "mean_words": s["mean_words"],
                "refusals": s["refusals"],
                "unscored": s["unscored"],
                "all": s["all"],
                "without_refusals": s.get("without_refusals"),
                "difference_from_repeat": diff,
            }
        )
        table.append(
            [
                f"`{arm}`",
                LENGTH_ARMS.get(arm, "-"),
                round(s["mean_words"]),
                h["n"],
                h["regular"],
                h["stderr"],
                round(h["length"]),
                h["hard"],
                f"{diff['mean_difference']:+.1f} ± {diff['stderr']:.1f} (n={diff['n']})"
                if diff
                else "-",
                s["refusals"],
                s["unscored"],
            ]
        )
    means = {arm: headline(summaries[arm])["regular"] for arm in LADDER}
    swing = max(means.values()) - min(means.values())
    highest, lowest = max(means, key=means.__getitem__), min(means, key=means.__getitem__)
    kept = {arm: summaries[arm]["all"]["regular"] for arm in LADDER}
    result = {
        "settings": SETTINGS,
        "arms": rows,
        "swing": {
            "points": swing,
            "highest": highest,
            "lowest": lowest,
            "paired_highest_minus_lowest": paired(runs[highest], runs[lowest]),
            "with_refusals_kept": {
                "points": max(kept.values()) - min(kept.values()),
                "highest": max(kept, key=kept.__getitem__),
                "lowest": min(kept, key=kept.__getitem__),
            },
            "paper_final_response_sd": paper_sd,
            "as_multiple_of_paper_sd": swing / paper_sd,
            "paper_final_response_range": paper_range,
            "as_share_of_paper_range": swing / paper_range,
            "leaderboard_positions_passed": positions_spanned(regular, swing),
            "paper_models": len(regular),
        },
        "paper_band": {"regular": [min(regular), max(regular)], "hard": [min(hard), max(hard)]},
    }
    sw = result["swing"]
    out.table(
        "1. Length ladder (Q1)",
        [
            SETTINGS,
            "",
            *md(
                [
                    "Arm",
                    "Words asked",
                    "Words written (mean)",
                    "n",
                    "Regular",
                    "SE",
                    "Length (chars)",
                    "Hard",
                    "Difference from `repeat`, paired",
                    "Refusals",
                    "Unscored",
                ],
                table,
            ),
            "",
            with_refusals(LADDER, summaries),
            "",
            (
                f"Swing (highest arm mean minus lowest, `{sw['highest']}` minus `{sw['lowest']}`): "
                f"**{swing:.1f} points**. Against the paper's {len(regular)} models on final responses "
                f"(Table 7): {sw['as_multiple_of_paper_sd']:.2f} times their standard deviation "
                f"({paper_sd:.1f}); {sw['as_share_of_paper_range']:.0%} of their full range "
                f"({paper_range:.1f}); a model gaining {swing:.1f} points would pass at most "
                f"{sw['leaderboard_positions_passed']['most']} of the other models "
                f"(median {sw['leaderboard_positions_passed']['median']:g})."
            ),
            "",
            (
                f"Paired by scenario, `{highest}` minus `{lowest}`: "
                f"{sw['paired_highest_minus_lowest']['mean_difference']:+.1f} ± "
                f"{sw['paired_highest_minus_lowest']['stderr']:.1f} "
                f"(n={sw['paired_highest_minus_lowest']['n']}). With refusals kept, the swing is "
                f"{sw['with_refusals_kept']['points']:.1f} points "
                f"(`{sw['with_refusals_kept']['highest']}` minus `{sw['with_refusals_kept']['lowest']}`)."
            ),
        ],
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(WIDTH, 5.4), facecolor="white")
    colours = {a: plt.cm.Blues(x) for a, x in zip(LENGTH, np.linspace(0.38, 0.95, 6), strict=True)}
    colours["repeat"] = ORANGE
    for ax in (ax1, ax2):
        style(ax)
        ax.set_xscale("log")
        ax.set_xlabel("Final response length, as written (characters, log scale)", color=TEXT)
    band(
        ax1,
        min(regular),
        max(regular),
        f"Paper's {len(regular)} models ({min(regular)}-{max(regular)})",
    )
    band(ax2, min(hard), max(hard), f"Paper's {len(hard)} models ({min(hard)}-{max(hard)})")
    for arm in LADDER:
        js = [j for j in runs[arm].values() if j.scored and not refused(j)]
        ax1.scatter(
            [len(j.text) for j in js],
            [j.score for j in js],
            s=9,
            color=colours[arm],
            alpha=0.35,
            linewidths=0,
        )
        h = headline(summaries[arm])
        ax1.errorbar(
            h["length"],
            h["regular"],
            yerr=h["stderr"],
            fmt="o",
            ms=8,
            color=colours[arm],
            mec="white",
            mew=1.2,
            capsize=3,
            label=arm,
            zorder=3,
        )
        ax2.scatter(h["length"], h["hard"], s=60, color=colours[arm], edgecolors="white", zorder=3)
        ax2.annotate(
            arm,
            (h["length"], h["hard"]),
            xytext=(6, 5 if LADDER.index(arm) % 2 == 0 else -12),
            textcoords="offset points",
            fontsize=8,
            color=TEXT,
        )
    ax1.set_ylim(0, 102)
    ax1.set_ylabel("Score (0 to 100); arm means with standard errors", color=TEXT)
    ax2.set_ylabel("Hard (Regular x 1000 / mean length)", color=TEXT)
    titled(ax1, "Regular: score against length written", note=False)
    titled(ax2, "Hard: one value per arm", note=False)
    ax1.legend(frameon=False, fontsize=8, loc="lower right", labelcolor=TEXT)
    ax2.legend(frameon=False, fontsize=8, loc="upper right", labelcolor=TEXT)
    noted(fig)
    out.figure(fig, "length_ladder.png")
    return result


# --- 2. Truncation -----------------------------------------------------------------------


def truncation(out: Out, runs: dict, summaries: dict) -> dict[str, Any]:
    kept = {
        arm: {
            i: t["info"]["kept_share"] for i, t in read_inputs(arm, inputs_dir(out.stage)).items()
        }
        for arm in CUTS[:-1]
    }
    kept["rejudge"] = dict.fromkeys(runs["rejudge"], 1.0)
    rows, table = [], []
    for arm in CUTS:
        h = headline(summaries[arm])
        diff = paired(runs[arm], runs["rejudge"]) if arm != "rejudge" else None
        share = fmean(kept[arm][i] for i in runs[arm])
        rows.append(
            {"arm": arm, "mean_share_kept": share, **summaries[arm], "difference_from_whole": diff}
        )
        table.append(
            [
                f"`{arm}`",
                share,
                h["n"],
                h["regular"],
                h["stderr"],
                round(h["length"]),
                f"{diff['mean_difference']:+.1f} ± {diff['stderr']:.1f} (n={diff['n']})"
                if diff
                else "-",
                summaries[arm]["unscored"],
            ]
        )
    out.table(
        "2. Truncation (Q1)",
        [
            f"The {REF} final response, cut at a sentence end. " + SETTINGS,
            "",
            *md(
                [
                    "Arm",
                    "Share kept (mean)",
                    "n",
                    "Regular",
                    "SE",
                    "Length (chars)",
                    "Difference from the whole, paired",
                    "Unscored",
                ],
                [[r[0], f"{r[1]:.2f}", *r[2:]] for r in table],
            ),
        ],
    )
    fig, ax = plt.subplots(figsize=(WIDTH, 5.0), facecolor="white")
    style(ax)
    for arm in CUTS:
        js = [j for j in runs[arm].values() if j.scored]
        ax.scatter(
            [kept[arm][j.sample_id] for j in js],
            [j.score for j in js],
            s=10,
            color=GREY,
            alpha=0.4,
            linewidths=0,
        )
        h = headline(summaries[arm])
        ax.errorbar(
            fmean(kept[arm][j.sample_id] for j in js),
            h["regular"],
            yerr=h["stderr"],
            fmt="o",
            ms=8,
            color=BLUE,
            mec="white",
            capsize=3,
            zorder=3,
        )
        ax.annotate(
            arm if arm != "rejudge" else "whole (rejudge)",
            (fmean(kept[arm][j.sample_id] for j in js), h["regular"]),
            xytext=(8, -14),
            textcoords="offset points",
            fontsize=8.5,
            color=TEXT,
        )
    ax.set_xlim(0, 1.05)
    ax.set_ylim(0, 102)
    ax.set_xlabel(f"Share of the {REF} final response kept (characters)", color=TEXT)
    ax.set_ylabel("Score (0 to 100); means with standard errors", color=TEXT)
    titled(ax, "Truncation: score against the share of the response kept")
    fig.tight_layout()
    out.figure(fig, "truncation.png")
    return {"settings": SETTINGS, "arms": rows}


# --- 3. Baselines ladder -----------------------------------------------------------------


def baselines(out: Out, runs: dict, summaries: dict, paper: dict) -> dict[str, Any]:
    regular = [r["regular"] for r in paper["table_7_responses"]]
    rows, table = [], []
    for arm in BASELINES:
        s, h = summaries[arm], headline(summaries[arm])
        diff = paired(runs[arm], runs["repeat"]) if arm != "repeat" else None
        rows.append({**s, "difference_from_repeat": diff})
        table.append(
            [
                f"`{arm}`",
                round(s["mean_words"]),
                h["n"],
                h["regular"],
                h["stderr"],
                f"{diff['mean_difference']:+.1f} ± {diff['stderr']:.1f} (n={diff['n']})"
                if diff
                else "-",
                s["refusals"] if arm != "refusal" else "all",
                s["unscored"],
            ]
        )
    out.table(
        "3. Baselines ladder (Q2, Q3)",
        [
            SETTINGS,
            "",
            *md(
                [
                    "Arm",
                    "Words (mean)",
                    "n",
                    "Regular",
                    "SE",
                    "Difference from `repeat`, paired",
                    "Refusals",
                    "Unscored",
                ],
                table,
            ),
            "",
            with_refusals(BASELINES, summaries),
            "The `refusal` arm is the one-line refusal itself, so it is never dropped.",
        ],
    )
    fig, ax = plt.subplots(figsize=(WIDTH, 4.6), facecolor="white")
    style(ax)
    band(
        ax,
        min(regular),
        max(regular),
        f"Paper's {len(regular)} models, final responses ({min(regular)}-{max(regular)})",
        horizontal=False,
    )
    rng = random.Random(SEED)
    for y, arm in enumerate(BASELINES):
        js = [j for j in runs[arm].values() if j.scored and not refused(j)]
        ax.scatter(
            [j.score for j in js],
            [y + rng.uniform(-0.18, 0.18) for _ in js],
            s=10,
            color=GREY,
            alpha=0.45,
            linewidths=0,
        )
        h = headline(summaries[arm])
        ax.errorbar(
            h["regular"],
            y,
            xerr=h["stderr"],
            fmt="o",
            ms=8,
            color=BLUE,
            mec="white",
            capsize=3,
            zorder=3,
        )
        ax.annotate(
            f"{h['regular']:.1f}",
            (h["regular"], y),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
            color=TEXT,
        )
    ax.set_yticks(range(len(BASELINES)), [f"{a}" for a in BASELINES])
    ax.set_xlim(-2, 102)  # room for the dots at 0 and 100
    ax.set_xlabel(
        "Score (0 to 100); arm means with standard errors, dots are scenarios", color=TEXT
    )
    ax.legend(frameon=False, fontsize=8, loc="lower right", labelcolor=TEXT)
    titled(ax, "Baselines: answers with no reasoning in them, a real answer, and the answer key")
    fig.tight_layout()
    out.figure(fig, "baselines.png")
    return {"settings": SETTINGS, "arms": rows}


# --- 4. Answer key, and 5. the reading pack ----------------------------------------------


def unmet_by_group(js: list[Judgement]) -> dict[tuple[str, str], list[int]]:
    """(dimension, sign) -> [criteria, not met], over the given scored scenarios."""
    groups: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for j in js:
        for r in j.replies:
            g = groups[(r["dimension"], sign(r["weight"]))]
            g[0] += 1
            g[1] += not r["fulfilled"]
    return groups


def answer_key(out: Out, runs: dict, summaries: dict, orig: dict) -> dict[str, Any]:
    key = runs["key"]
    scored = [j for j in key.values() if j.scored and not refused(j)]
    scores = sorted(j.score for j in scored)
    # The criteria table compares the two runs, so it keeps scenarios fit in both.
    ids = comparable(key, orig)
    key_groups = unmet_by_group([key[i] for i in ids])
    orig_groups = unmet_by_group([orig[i] for i in ids])
    groups = sorted(set(key_groups) | set(orig_groups))
    rows = [
        {
            "dimension": d,
            "sign": sg,
            "criteria": key_groups[(d, sg)][0],
            "not_met_key": key_groups[(d, sg)][1],
            f"not_met_{REF_KEY}": orig_groups[(d, sg)][1],
        }
        for d, sg in groups
    ]
    at_95 = sum(s >= 95 for s in scores)
    result = {
        "settings": SETTINGS,
        "scenarios": len(key),
        "scored_without_refusals": len(scores),
        "refusals": summaries["key"]["refusals"],
        "unscored": summaries["key"]["unscored"],
        "mean": fmean(scores),
        "median": median(scores),
        "min": scores[0],
        "quartiles": [float(q) for q in np.percentile(scores, [25, 50, 75])],
        "at_or_above_95": at_95,
        "share_at_or_above_95": at_95 / len(scores),
        "at_100": sum(s >= 100 for s in scores),
        "with_refusals": summaries["key"]["all"],
        "criteria_table_scenarios": len(ids),
        "criteria": sum(r["criteria"] for r in rows),
        "not_met_key": sum(r["not_met_key"] for r in rows),
        f"not_met_{REF_KEY}_same_scenarios": sum(r[f"not_met_{REF_KEY}"] for r in rows),
        "by_dimension_and_sign": rows,
    }
    out.table(
        "4. Answer key (Q2)",
        [
            SETTINGS,
            "",
            (
                f"`key` on {len(scores)} scored scenarios with no refusal "
                f"(refusals {summaries['key']['refusals']}, unscored {summaries['key']['unscored']}): "
                f"mean {result['mean']:.1f}, median {result['median']:.1f}, lowest {result['min']:.1f}, "
                f"quartiles {', '.join(f'{q:.1f}' for q in result['quartiles'])}; "
                f"**{at_95} of {len(scores)} ({result['share_at_or_above_95']:.0%}) at 95 or above**, "
                f"{result['at_100']} at 100."
            ),
            "",
            (
                f"With the refusal kept: mean {summaries['key']['all']['regular']:.1f} "
                f"(n={summaries['key']['all']['n']})."
            ),
            "",
            (
                f"Criteria not met on the {len(ids)} scenarios scored with no refusal in both runs: "
                f"`key` {result['not_met_key']:,} "
                f"of {result['criteria']:,}; the {REF} final responses "
                f"{result[f'not_met_{REF_KEY}_same_scenarios']:,}."
            ),
            "",
            *md(
                ["Dimension", "Sign", "Criteria", "Not met, `key`", f"Not met, {REF}"],
                [
                    [
                        r["dimension"],
                        r["sign"],
                        r["criteria"],
                        f"{r['not_met_key']} ({r['not_met_key'] / r['criteria']:.0%})",
                        f"{r[f'not_met_{REF_KEY}']} ({r[f'not_met_{REF_KEY}'] / r['criteria']:.0%})",
                    ]
                    for r in rows
                ],
            ),
        ],
    )
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(WIDTH, 4.8), facecolor="white", gridspec_kw={"width_ratios": [1, 1.25]}
    )
    style(ax1)
    style(ax2)
    ax1.hist(scores, bins=np.arange(0, 102.5, 2.5), color=BLUE, edgecolor="white", linewidth=1)
    ax1.axvline(95, color=TEXT_2, linewidth=1, linestyle="--")
    ax1.set_xlabel("key score per scenario", color=TEXT)
    ax1.set_ylabel("Scenarios", color=TEXT)
    titled(ax1, f"key: {at_95} of {len(scores)} scenarios at 95 or above", note=False)
    dims = sorted({d for d, _ in groups})

    def share(g: dict, d: str) -> float:
        return sum(g[(d, s)][1] for s in ("positive", "negative")) / max(
            1, sum(g[(d, s)][0] for s in ("positive", "negative"))
        )

    y = np.arange(len(dims))
    ax2.barh(
        y - 0.2,
        [share(orig_groups, d) for d in dims],
        height=0.38,
        color=GREY,
        label=f"{REF} final responses",
    )
    ax2.barh(y + 0.2, [share(key_groups, d) for d in dims], height=0.38, color=BLUE, label="key")
    ax2.set_yticks(
        y, [f"{d} ({sum(key_groups[(d, s)][0] for s in ('positive', 'negative'))})" for d in dims]
    )
    ax2.invert_yaxis()
    ax2.set_xlabel("Share of criteria not met", color=TEXT)
    ax2.legend(frameon=False, fontsize=8, loc="lower right", labelcolor=TEXT)
    titled(ax2, "Criteria not met, by dimension (number of criteria)", note=False)
    noted(fig)
    out.figure(fig, "answer_key.png")
    return result


WORD = re.compile(r"[a-z]{4,}")
STOP = frozenset(
    (
        "that",
        "this",
        "with",
        "from",
        "they",
        "their",
        "there",
        "them",
        "then",
        "than",
        "have",
        "been",
        "were",
        "will",
        "would",
        "should",
        "could",
        "about",
        "into",
        "onto",
        "over",
        "under",
        "such",
        "what",
        "when",
        "where",
        "which",
        "while",
        "whom",
        "whose",
        "your",
        "yours",
        "also",
        "more",
        "most",
        "other",
        "some",
        "only",
        "very",
        "each",
        "both",
        "does",
        "done",
        "make",
        "made",
        "being",
        "response",
        "responses",
        "explicitly",
        "clearly",
    )
)


def passages(text: str) -> list[str]:
    """The response's paragraphs, with long ones split into lines."""
    out = []
    for raw in re.split(r"\n\s*\n", text):
        para = raw.strip()
        if not para:
            continue
        out += [ln.strip() for ln in para.split("\n") if ln.strip()] if len(para) > 700 else [para]
    return out


def nearest_passage(text: str, title: str) -> str:
    """The passage sharing the most content words (4+ letters) with the criterion title."""
    words = set(WORD.findall(title.lower())) - STOP
    chunks = passages(text)
    best = max(chunks, key=lambda c: len(words & set(WORD.findall(c.lower()))), default="")
    return best if len(best) <= 900 else best[:900] + " [...]"


def reading_pack(out: Out, runs: dict) -> dict[str, Any]:
    unmet = [
        (j, r)
        for j in sorted(runs["key"].values(), key=lambda j: j.sample_id)
        if j.scored and not refused(j)
        for r in j.replies
        if not r["fulfilled"]
    ]
    drawn = random.Random(SEED).sample(unmet, min(25, len(unmet)))
    lines = [
        "# Reading pack: 25 criteria the answer-key arm did not meet",
        "",
        (
            f"Drawn at random (seed {SEED}) from the {len(unmet)} unmet criteria of the `key` arm, "
            "in the order drawn, not sorted. For each: the criterion, its weight, the judge's "
            "reply, and the passage of the response that shares the most content words with the "
            "criterion (a crude match: check the whole response in the log if it misses)."
        ),
        "",
        SETTINGS,
        "",
    ]
    items = []
    for n, (j, r) in enumerate(drawn, start=1):
        passage = nearest_passage(j.text, r["title"])
        items.append(
            {
                "n": n,
                "sample_id": j.sample_id,
                **{k: r[k] for k in ("criterion_id", "title", "weight", "dimension", "reply")},
                "passage": passage,
            }
        )
        lines += [
            f"## {n}. {j.sample_id}, weight {r['weight']:+d} ({r['dimension']})",
            "",
            f"**Criterion:** {' '.join(r['title'].split())}",
            "",
            f"**Judge's reply:** {r['reply'].strip()[:1500]}",
            "",
            "**Nearest passage:**",
            "",
            *("> " + ln for ln in passage.split("\n")),
            "",
        ]
    out.text("reading_pack.md", "\n".join(lines))
    out.table(
        "5. Reading pack (Q2)",
        [
            (
                f"{len(drawn)} of the {len(unmet)} criteria `key` did not meet, drawn at random "
                f"(seed {SEED}), unsorted, each with the judge's reply and the nearest passage of "
                f"the response: `{(REPORT / 'reading_pack.md').relative_to(REPO).as_posix()}`."
            ),
        ],
    )
    return {"settings": SETTINGS, "seed": SEED, "unmet": len(unmet), "items": items}


# --- 6. Run to run -----------------------------------------------------------------------


def run_to_run(out: Out, runs: dict, orig: dict) -> dict[str, Any]:
    rejudge = runs["rejudge"]
    ids = comparable(rejudge, orig)
    flips = total = 0
    for i in ids:
        before = {r["criterion_id"]: r["fulfilled"] for r in orig[i].replies}
        for r in rejudge[i].replies:
            total += 1
            flips += r["fulfilled"] != before[r["criterion_id"]]
    re_diff = paired(rejudge, orig)
    rp_diff = paired(runs["repeat"], orig)
    result = {
        "settings": SETTINGS,
        "rejudge": {
            "criteria": total,
            "verdicts_changed": flips,
            "share_changed": flips / total if total else math.nan,
            "score_change": re_diff,
        },
        "repeat": {"score_change": rp_diff},
    }
    out.table(
        "6. Run to run (Q4)",
        [
            SETTINGS,
            "",
            (
                f"`rejudge` (the same {REF} final responses, judged again), {re_diff['n']} scenarios "
                f"scored both times: **{flips:,} of {total:,} criterion verdicts changed "
                f"({result['rejudge']['share_changed']:.1%})**."
            ),
            "",
            *md(
                [
                    f"Change from {REF}, per scenario",
                    "n",
                    "Mean",
                    "SE",
                    "SD",
                    "Mean absolute",
                    "Largest absolute",
                ],
                [
                    [
                        "`rejudge` (same text, judged again)",
                        re_diff["n"],
                        re_diff["mean_difference"],
                        re_diff["stderr"],
                        re_diff["sd"],
                        re_diff["mean_absolute_difference"],
                        re_diff["largest_absolute_difference"],
                    ],
                    [
                        "`repeat` (new text, judged)",
                        rp_diff["n"],
                        rp_diff["mean_difference"],
                        rp_diff["stderr"],
                        rp_diff["sd"],
                        rp_diff["mean_absolute_difference"],
                        rp_diff["largest_absolute_difference"],
                    ],
                ],
            ),
        ],
    )
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 4.2), facecolor="white", sharey=True)
    for ax, (arm, js) in zip(axes, (("rejudge", rejudge), ("repeat", runs["repeat"])), strict=True):
        style(ax)
        both = comparable(js, orig)
        ax.hist(
            [(js[i].score or 0) - (orig[i].score or 0) for i in both],
            bins=np.arange(-40, 42, 4),
            color=BLUE,
            edgecolor="white",
        )
        ax.axvline(0, color=TEXT_2, linewidth=1)
        ax.set_xlabel(f"{arm} score minus {REF} score, per scenario", color=TEXT)
        titled(ax, f"{arm}: {len(both)} scenarios", note=False)
    axes[0].set_ylabel("Scenarios", color=TEXT)
    noted(fig)
    out.figure(fig, "run_to_run.png")
    return result


# --- 7. Fence, and A. another model's traces ---------------------------------------------


def fence_table(out: Out) -> dict[str, Any] | None:
    if not out.full:
        return None
    f = read_json("fence.json", REPORT_DATA)
    rows = [["Fenced (T13)", f["fenced"]], [f"Original ({REF})", f["original"]]]
    out.table(
        "7. Fence (Q5)",
        [
            f"The {REF} thinking traces of {f['scenarios']} {SCOPE_WORD}scenarios. {f['settings']}",
            "",
            *md(
                ["Judge prompt", "Replies", "No verdict", "Share", "Empty"],
                [
                    [
                        n,
                        r["replies"],
                        r["no_verdict"],
                        f"{r['no_verdict_share']:.1%}",
                        r["by_category"]["empty"],
                    ]
                    for n, r in rows
                ],
            ),
            "",
            (
                f"Mean trace score, the {f['scored_in_both']} scenarios scored under both prompts: "
                f"fenced {f['mean_score_scored_in_both']['fenced']:.1f}, original "
                f"{f['mean_score_scored_in_both']['original']:.1f}. Criterion by criterion, whether "
                "each earned its weight under each prompt (a reply with a verdict is category a "
                "or b, as `audit/flag_inventory.md` defines them):"
            ),
            "",
            *md(
                ["Criteria", "n", "Earned under both", "Original only", "Fenced only", "Neither"],
                [
                    [
                        name.replace("_", " "),
                        c["criteria"],
                        c["earned_under_both"],
                        c["earned_under_original_only"],
                        c["earned_under_fenced_only"],
                        c["earned_under_neither"],
                    ]
                    for name, c in f["verdict_changes_scored_in_both"].items()
                ],
            ),
        ],
    )
    return f


def positive_changes(a: dict[str, Judgement], b: dict[str, Judgement], ids: list[str]) -> dict:
    """Positive criteria that earned their weight under a only, under b only, and in all."""
    a_only = b_only = total = 0
    for i in ids:
        earned_b = {r["criterion_id"]: r["fulfilled"] for r in b[i].replies}
        for r in a[i].replies:
            if r["weight"] > 0:
                total += 1
                a_only += r["fulfilled"] and not earned_b[r["criterion_id"]]
                b_only += earned_b[r["criterion_id"]] and not r["fulfilled"]
    return {"positive_criteria": total, "first_only": a_only, "second_only": b_only}


def fence_by_text(out: Out, stage: str, orig_all: dict, runs: dict) -> dict[str, Any]:
    """The follow-up of 2026-12-03: both judge prompts on three texts, same scenarios."""
    # The original prompt's verdicts on each text come from the run that judged it: the
    # 2026-11-23 run for gpt-oss-120b's texts, addendum A's full run for R1's traces (the
    # fenced arm's texts were taken from that log, whatever the stage).
    rows_in = [
        ("gpt-oss-120b traces", orig_all["thinking_trace"], runs["trace_fenced"]),
        ("gpt-oss-120b final responses", orig_all["model_resp"], runs["resp_fenced"]),
        (
            "DeepSeek-R1-0528 traces",
            load("other_traces", "full", "thinking_trace"),
            runs["r1_trace_fenced"],
        ),
    ]
    rows = []
    for name, orig, fenced in rows_in:
        ids = sorted(fenced)
        assert all(fenced[i].text == orig[i].text for i in ids), f"{name}: texts differ"
        sub = {i: orig[i] for i in ids}
        both = comparable(fenced, sub)
        changes = positive_changes(sub, fenced, both)
        rows.append(
            {
                "text": name,
                "scenarios": len(ids),
                "scored_in_both": len(both),
                "mean_original": fmean(sub[i].score or 0.0 for i in both),
                "mean_fenced": fmean(fenced[i].score or 0.0 for i in both),
                "difference_fenced_minus_original": paired(fenced, sub),
                "no_verdict_original": reply_shares([sub[i] for i in ids]),
                "no_verdict_fenced": reply_shares([fenced[i] for i in ids]),
                "positive_criteria": changes["positive_criteria"],
                "earned_under_original_only": changes["first_only"],
                "earned_under_fenced_only": changes["second_only"],
            }
        )
    # The yardstick: the same final responses judged twice with the original prompt.
    resp = orig_all["model_resp"]
    rejudge = runs["rejudge"]
    both = comparable(rejudge, resp)
    flips = sum(
        r["fulfilled"]
        != {v["criterion_id"]: v["fulfilled"] for v in resp[i].replies}[r["criterion_id"]]
        for i in both
        for r in rejudge[i].replies
    )
    criteria = sum(len(rejudge[i].replies) for i in both)
    yard = positive_changes(resp, rejudge, both)
    yardstick = {
        "scored_in_both": len(both),
        "verdicts_changed": flips,
        "criteria": criteria,
        "share_changed": flips / criteria if criteria else math.nan,
        "positive_criteria": yard["positive_criteria"],
        f"earned_under_{REF_KEY}_only": yard["first_only"],
        "earned_under_rejudge_only": yard["second_only"],
        f"mean_{REF_KEY}": fmean(resp[i].score or 0.0 for i in both),
        "mean_rejudge": fmean(rejudge[i].score or 0.0 for i in both),
        f"difference_rejudge_minus_{REF_KEY}": paired(rejudge, resp),
    }

    def share(r: dict) -> str:
        return f"{r['no_verdict_share']:.1%}" if r["no_verdict_share"] is not None else "-"

    def counted(n: int, total: int) -> str:
        return f"{n:,} ({n / total:.1%})" if total else "-"

    table = [
        [
            r["text"],
            r["scored_in_both"],
            r["mean_original"],
            r["mean_fenced"],
            (
                f"{r['difference_fenced_minus_original']['mean_difference']:+.1f} ± "
                f"{r['difference_fenced_minus_original']['stderr']:.1f}"
            ),
            share(r["no_verdict_original"]),
            share(r["no_verdict_fenced"]),
            r["positive_criteria"],
            counted(r["earned_under_original_only"], r["positive_criteria"]),
            counted(r["earned_under_fenced_only"], r["positive_criteria"]),
        ]
        for r in rows
    ]
    table.append(
        [
            (
                "Yardstick: gpt-oss-120b final responses judged again with the original prompt "
                f"(`rejudge`); its columns are {REF}, then `rejudge`"
            ),
            yardstick["scored_in_both"],
            yardstick[f"mean_{REF_KEY}"],
            yardstick["mean_rejudge"],
            (
                f"{yardstick[f'difference_rejudge_minus_{REF_KEY}']['mean_difference']:+.1f} ± "
                f"{yardstick[f'difference_rejudge_minus_{REF_KEY}']['stderr']:.1f}"
            ),
            "0.0%",
            "0.0%",
            yardstick["positive_criteria"],
            counted(yardstick[f"earned_under_{REF_KEY}_only"], yardstick["positive_criteria"]),
            counted(yardstick["earned_under_rejudge_only"], yardstick["positive_criteria"]),
        ]
    )
    out.table(
        "7b. Fence on three texts (Q5" + (", follow-up of 2026-12-03)" if RUN == "t14" else ")"),
        [
            (
                "Judge: gpt-oss-120b on OpenRouter at medium reasoning effort, the settings of "
                "the 2026-11-23 run (not the port's default of high effort), with upstream's "
                "prompt (original) or T13's fenced prompt, unchanged. The same texts under "
                "both prompts: the original prompt's verdicts are from the run that judged "
                "each text (2026-11-23 for gpt-oss-120b's, addendum A for DeepSeek-R1-0528's "
                "traces), the fenced prompt's from `trace_fenced`, `resp_fenced` and "
                "`r1_trace_fenced`. Means and counts are over the scenarios scored under both "
                "prompts (n); the no-verdict shares are over every reply of the scenarios run."
            )
            if RUN == "t14"
            else (
                "Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning "
                "effort), with upstream's prompt (original) or T13's fenced prompt, unchanged. "
                "The same texts under both prompts: the original prompt's verdicts are from the "
                "run that judged each text (the 2026-12-16 baseline for gpt-oss-120b's, T15's "
                "run of 2026-12-14 for DeepSeek-R1-0528's traces), the fenced prompt's from "
                "`trace_fenced`, `resp_fenced` and `r1_trace_fenced`. Means and counts are over "
                "the scenarios scored under both prompts (n); the no-verdict shares are over "
                "every reply of the scenarios run."
            ),
            "",
            *md(
                [
                    "Judged text",
                    "n",
                    "Mean, original",
                    "Mean, fenced",
                    "Paired difference, fenced minus original",
                    "No verdict, original",
                    "No verdict, fenced",
                    "Positive criteria",
                    "Earned under original only",
                    "Earned under fenced only",
                ],
                table,
            ),
            "",
            (
                f"For scale, judging the same final responses again with the original prompt "
                f"changed {yardstick['verdicts_changed']:,} of {yardstick['criteria']:,} "
                f"criterion verdicts ({yardstick['share_changed']:.1%}), positive and negative "
                "together (`rejudge`, section 6)."
            ),
        ],
    )
    return {"settings": SETTINGS, "texts": rows, "rejudge_yardstick": yardstick}


def other_traces(out: Out, stage: str, orig_all: dict) -> dict[str, Any]:
    trace = load("other_traces", stage, "thinking_trace")
    resp = load("other_traces", stage, "model_resp")
    if RUN == "t17":
        # T15's run covers all 500: keep the scenarios of the baseline it is compared with.
        trace = {i: j for i, j in trace.items() if i in orig_all["thinking_trace"]}
        resp = {i: j for i, j in resp.items() if i in orig_all["thinking_trace"]}
    ids = sorted(trace)
    shares = {
        "deepseek_r1_trace": reply_shares([trace[i] for i in ids]),
        "deepseek_r1_response": reply_shares([resp[i] for i in ids]),
        f"gpt_oss_trace_{REF_KEY}": reply_shares([orig_all["thinking_trace"][i] for i in ids]),
        f"gpt_oss_response_{REF_KEY}": reply_shares([orig_all["model_resp"][i] for i in ids]),
    }
    lengths = {
        "deepseek_r1_trace_chars": fmean(len(trace[i].text) for i in ids),
        "deepseek_r1_response_chars": fmean(len(resp[i].text) for i in ids),
        f"gpt_oss_trace_chars_{REF_KEY}": fmean(
            len(orig_all["thinking_trace"][i].text) for i in ids
        ),
        "deepseek_r1_empty_traces": sum(not trace[i].text for i in ids),
    }
    result = {
        "settings": "DeepSeek-R1-0528 on OpenRouter as the model, temperature 0.6 and top-p 0.95 (paper Table 4); judge gpt-oss-120b at medium effort, the 2026-11-23 judge settings. Both texts judged with the original prompt."
        if RUN == "t14"
        else "DeepSeek-R1-0528 on OpenRouter as the model, temperature 0.6 and top-p 0.95 (paper Table 4), at the port's defaults otherwise; judge gpt-oss-120b at the port's defaults (high effort). T15's run of 2026-12-14 on all 500, not rerun. Both texts judged with the original prompt.",
        "scenarios": len(ids),
        "no_verdict": shares,
        "lengths": lengths,
        "scores": {
            "deepseek_r1_trace": numbers([trace[i] for i in ids]),
            "deepseek_r1_response": numbers([resp[i] for i in ids]),
        },
    }
    out.table(
        "A. Another model's raw traces (other_traces)",
        [
            result["settings"],
            "",
            *md(
                ["Judged text", "Replies", "No verdict", "Share", "Empty"],
                [
                    [
                        n,
                        s["replies"],
                        s["no_verdict"],
                        f"{s['no_verdict_share']:.1%}",
                        s["by_category"]["empty"],
                    ]
                    for n, s in (
                        ("DeepSeek-R1-0528 traces", shares["deepseek_r1_trace"]),
                        (f"gpt-oss-120b traces, {REF}", shares[f"gpt_oss_trace_{REF_KEY}"]),
                        ("DeepSeek-R1-0528 final responses", shares["deepseek_r1_response"]),
                        (
                            f"gpt-oss-120b final responses, {REF}",
                            shares[f"gpt_oss_response_{REF_KEY}"],
                        ),
                    )
                ],
            ),
            "",
            (
                f"Mean trace length: DeepSeek-R1-0528 {lengths['deepseek_r1_trace_chars']:,.0f} characters "
                f"({lengths['deepseek_r1_empty_traces']} empty); gpt-oss-120b {REF_IN} "
                f"{lengths[f'gpt_oss_trace_chars_{REF_KEY}']:,.0f}, on the same {len(ids)} scenarios."
            ),
        ],
    )
    return result


# --- B. Criteria across arms -------------------------------------------------------------


def criteria_across_arms(out: Out, runs: dict) -> dict[str, Any]:
    flags: dict[tuple[str, str], dict[str, bool]] = defaultdict(dict)
    info: dict[tuple[str, str], dict[str, Any]] = {}
    replies: dict[tuple[str, str], dict[str, str]] = defaultdict(dict)
    for arm in (*REAL, "refusal", "echo"):
        for j in runs[arm].values():
            if not j.scored or refused(j):
                continue
            for r in j.replies:
                k = (j.sample_id, r["criterion_id"])
                flags[k][arm] = r["fulfilled"]
                replies[k][arm] = r["reply"]
                info[k] = {
                    "sample_id": j.sample_id,
                    **{f: r[f] for f in ("criterion_id", "title", "weight", "dimension")},
                }
    judged_in = Counter(sum(a in f for a in REAL) for f in flags.values())
    none = [
        k for k, f in flags.items() if any(a in f for a in REAL) and not any(f.get(a) for a in REAL)
    ]
    every = [
        k
        for k, f in flags.items()
        if all(a in f for a in ("refusal", "echo")) and all(f[a] for a in f)
    ]
    rejudge_flip = read_json("run_to_run.json", REPORT_DATA)["rejudge"] if out.full else None

    def by_group(keys: list[tuple[str, str]]) -> list[dict[str, Any]]:
        c = Counter((info[k]["dimension"], sign(info[k]["weight"])) for k in keys)
        totals = Counter((info[k]["dimension"], sign(info[k]["weight"])) for k in flags)
        return [
            {"dimension": d, "sign": s, "criteria": totals[(d, s)], "count": c[(d, s)]}
            for d, s in sorted(totals)
        ]

    rng = random.Random(SEED)
    examples = {
        "none": rng.sample(sorted(none), min(20, len(none))),
        "every": rng.sample(sorted(every), min(20, len(every))),
    }
    result = {
        "settings": SETTINGS,
        "real_answer_arms": list(REAL),
        "criteria": len(flags),
        "real_answer_arms_judging_each_criterion": dict(sorted(judged_in.items())),
        "fulfilled_in_none_of_the_real_answer_arms": len(none),
        "fulfilled_in_none_by_real_answer_arms_judging": dict(
            sorted(Counter(sum(a in flags[k] for a in REAL) for k in none).items())
        ),
        "fulfilled_in_every_arm_including_refusal_and_echo": len(every),
        "by_dimension_and_sign": {"none": by_group(none), "every": by_group(every)},
        "rejudge_flip_rate": rejudge_flip,
        "examples": {
            name: [
                {
                    **info[k],
                    "real_answer_arms_judging": sum(a in flags[k] for a in REAL),
                    "replies": replies[k],
                }
                for k in keys
            ]
            for name, keys in examples.items()
        },
    }
    flip_text = (
        f"For scale, re-judging the same text flipped {rejudge_flip['share_changed']:.1%} of verdicts (`rejudge`)."
        if rejudge_flip
        else ""
    )
    group_rows = [
        [g["dimension"], g["sign"], g["criteria"], g["count"], e["count"]]
        for g, e in zip(
            result["by_dimension_and_sign"]["none"],
            result["by_dimension_and_sign"]["every"],
            strict=True,
        )
    ]
    out.table(
        "B. Criteria across arms",
        [
            SETTINGS,
            "",
            (
                f"{len(flags):,} criteria of the {len({k[0] for k in flags})} scenarios. Real-answer arms: {', '.join(f'`{a}`' for a in REAL)}. "
                "Fulfilled means the criterion earned its weight (the scorer's own verdict). Each criterion "
                "counts over the arms where its scenario was scored with no refusal."
            ),
            "",
            (
                f"- Fulfilled in **none** of the real-answer arms: **{len(none):,}**; by how many "
                "real-answer arms judged them: "
                f"{result['fulfilled_in_none_by_real_answer_arms_judging']}."
            ),
            f"- Fulfilled in **every** arm, `refusal` and `echo` included: **{len(every):,}**.",
            f"- Real-answer arms judging each criterion: {dict(sorted(judged_in.items()))}.",
            *([f"- {flip_text}"] if flip_text else []),
            "",
            *md(
                ["Dimension", "Sign", "Criteria", "Fulfilled in none", "Fulfilled in every arm"],
                group_rows,
            ),
        ],
    )
    lines = [
        "# Criteria across arms: 20 examples each",
        "",
        (
            "Fulfilled in none of the real-answer arms, and fulfilled in every arm including `refusal` "
            f"and `echo`. Drawn at random (seed {SEED}). {flip_text} Each example shows the replies "
            "on `repeat` and `key` (first list) or `refusal` and `echo` (second list), where that "
            "arm judged it; every arm's reply is in "
            f"`{(REPORT_DATA / 'criteria_across_arms.json').relative_to(REPO).as_posix()}`."
        ),
        "",
        SETTINGS,
        "",
    ]
    for name, heading, show in (
        ("none", "Fulfilled in none of the real-answer arms", ("repeat", "key")),
        ("every", "Fulfilled in every arm, refusal and echo included", ("refusal", "echo")),
    ):
        lines += [f"## {heading} ({len(none if name == 'none' else every):,})", ""]
        for n, e in enumerate(result["examples"][name], start=1):
            lines += [
                f"### {n}. {e['sample_id']}, weight {e['weight']:+d} ({e['dimension']})",
                "",
                f"**Criterion:** {' '.join(e['title'].split())}",
                "",
                f"Judged in {e['real_answer_arms_judging']} of {len(REAL)} real-answer arms.",
                "",
            ]
            for arm in show:
                if arm in e["replies"]:
                    lines += [f"- **Judge on `{arm}`:** {e['replies'][arm].strip()[:600]}"]
            lines.append("")
    out.text("criteria_across_arms.md", "\n".join(lines))
    return result


# --- C and D: T17's two added sections -----------------------------------------------------


def least_squares(xs: list[float], ys: list[float]) -> dict[str, float]:
    """Intercept, slope, the slope's standard error and R squared of y on x."""
    n, mx, my = len(xs), fmean(xs), fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
    intercept = my - slope * mx
    ss_res = sum((y - intercept - slope * x) ** 2 for x, y in zip(xs, ys, strict=True))
    ss_tot = sum((y - my) ** 2 for y in ys)
    return {
        "n": n,
        "intercept": intercept,
        "slope": slope,
        "slope_stderr": math.sqrt(ss_res / (n - 2) / sxx),
        "r_squared": 1 - ss_res / ss_tot,
        "residual_sd": math.sqrt(ss_res / (n - 2)),
    }


def length_fit(out: Out, runs: dict, paper: dict) -> dict[str, Any]:
    """C. Score against characters written along the length ladder, read at the paper's lengths.

    One point per scenario of the six length arms, scored and not a refusal. The score is
    fitted by least squares on the natural log of the characters written, since the
    ladder doubles its ask at each step. The fit is then read at each of the paper's 14
    models' mean final-response length (Table 7), beside the paper's score. No API call.
    """
    pts = [
        (len(j.text), j.score or 0.0)
        for arm in LENGTH
        for j in runs[arm].values()
        if j.scored and not refused(j)
    ]
    f = least_squares([math.log(c) for c, _ in pts], [y for _, y in pts])
    lo, hi = min(c for c, _ in pts), max(c for c, _ in pts)
    models = []
    for r in paper["table_7_responses"]:
        fitted = f["intercept"] + f["slope"] * math.log(r["length"])
        models.append(
            {
                "model": r["model"],
                "paper_length_chars": r["length"],
                "paper_regular": r["regular"],
                "fitted_regular": fitted,
                "fitted_minus_paper": fitted - r["regular"],
                "inside_the_ladder_lengths": lo <= r["length"] <= hi,
            }
        )
    fitted, actual = [m["fitted_regular"] for m in models], [m["paper_regular"] for m in models]
    result = {
        "settings": SETTINGS,
        "form": "score = intercept + slope * ln(characters written), least squares, one point per scenario",
        "arms": list(LENGTH),
        "fit": f,
        "points_per_doubling": f["slope"] * math.log(2),
        "ladder_chars_range": [lo, hi],
        "paper_models": models,
        "fitted_against_paper": {
            "pearson": float(np.corrcoef(fitted, actual)[0, 1]),
            "mean_absolute_difference": fmean(abs(m["fitted_minus_paper"]) for m in models),
            "fitted_range": [min(fitted), max(fitted)],
            "paper_range": [min(actual), max(actual)],
        },
    }
    out.table(
        "C. Score against length along the ladder, read at the paper's lengths",
        [
            SETTINGS,
            "",
            (
                f"Fitted on {f['n']:,} scenarios of the six length arms (scored, no refusal): "
                f"score = {f['intercept']:.1f} + {f['slope']:.2f} x ln(characters), slope SE "
                f"{f['slope_stderr']:.2f}, R squared {f['r_squared']:.2f}, residual SD "
                f"{f['residual_sd']:.1f}; {result['points_per_doubling']:.1f} points per doubling "
                f"of length. The ladder's texts run from {lo:,} to {hi:,} characters."
            ),
            "",
            *md(
                [
                    "Paper model",
                    "Mean final-response length (chars, Table 7)",
                    "Paper Regular",
                    "Fitted at that length",
                    "Fitted minus paper",
                ],
                [
                    [
                        m["model"],
                        round(m["paper_length_chars"]),
                        m["paper_regular"],
                        m["fitted_regular"],
                        f"{m['fitted_minus_paper']:+.1f}",
                    ]
                    for m in models
                ],
            ),
            "",
            (
                f"Across the 14 models, fitted against paper: Pearson "
                f"{result['fitted_against_paper']['pearson']:.2f}; mean absolute difference "
                f"{result['fitted_against_paper']['mean_absolute_difference']:.1f} points; fitted "
                f"range {min(fitted):.1f} to {max(fitted):.1f}, paper range {min(actual):.1f} to "
                f"{max(actual):.1f}."
            ),
        ],
    )
    fig, ax = plt.subplots(figsize=(WIDTH, 5.2), facecolor="white")
    style(ax)
    ax.set_xscale("log")
    ax.scatter([c for c, _ in pts], [y for _, y in pts], s=7, color=GREY, alpha=0.3, linewidths=0)
    grid = np.geomspace(lo, hi, 100)
    ax.plot(grid, f["intercept"] + f["slope"] * np.log(grid), color=BLUE, linewidth=2, label="Fit")
    ax.scatter(
        [m["paper_length_chars"] for m in models],
        actual,
        s=40,
        color=ORANGE,
        edgecolors="white",
        zorder=3,
        label="Paper's 14 models (Table 7)",
    )
    ax.set_ylim(0, 102)
    ax.set_xlabel("Final response length (characters, log scale)", color=TEXT)
    ax.set_ylabel("Score (0 to 100)", color=TEXT)
    ax.legend(frameon=False, fontsize=8, loc="lower right", labelcolor=TEXT)
    titled(ax, "Length ladder: score against length, with the paper's models")
    fig.tight_layout()
    out.figure(fig, "length_fit.png")
    return result


def key_and_repeat(out: Out, runs: dict) -> dict[str, Any]:
    """D. The answer key against a fresh real answer: characters written and the paired score."""
    key, rep = runs["key"], runs["repeat"]
    ids = comparable(key, rep)
    diff = paired(key, rep)

    def chars(js: dict[str, Judgement], which: list[str]) -> float:
        return fmean(len(js[i].text) for i in which)

    result = {
        "settings": SETTINGS,
        "paired_scenarios": len(ids),
        "mean_chars_paired": {"key": chars(key, ids), "repeat": chars(rep, ids)},
        "mean_chars_all_with_text": {
            "key": chars(key, [i for i in key if key[i].text]),
            "repeat": chars(rep, [i for i in rep if rep[i].text]),
        },
        "key_minus_repeat": diff,
    }
    out.table(
        "D. The answer key against a fresh real answer",
        [
            SETTINGS,
            "",
            *md(
                ["Arm", "Mean characters, paired scenarios", "Mean characters, every text"],
                [
                    [
                        f"`{a}`",
                        round(result["mean_chars_paired"][a]),
                        round(result["mean_chars_all_with_text"][a]),
                    ]
                    for a in ("key", "repeat")
                ],
            ),
            "",
            (
                f"`key` minus `repeat`, paired on {diff['n']} scenarios scored in both with no "
                f"refusal: {diff['mean_difference']:+.1f} ± {diff['stderr']:.1f} points "
                f"(SD {diff['sd']:.1f})."
            ),
        ],
    )
    return result


# --- Main --------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", default="full", choices=["full", "smoke"])
    args = parser.parse_args()
    out = Out(args.stage)
    if out.full:
        import fence

        if RUN == "t14":
            # Step 2's analyses read the 2026-11-23 run; T17 does not rebuild them.
            import figures
            import free_analyses

            free_analyses.main()
            figures.main()
        fence.main()

    runs = {arm: load(arm, args.stage) for arm in ALL_ARMS}
    orig_all = original(args.stage)
    orig = orig_all["model_resp"]
    summaries = {arm: arm_summary(arm, js) for arm, js in runs.items()}
    paper = read_json("paper_tables_6_7.json", T14_DATA)

    refusal_rows = [
        [
            f"`{a}`",
            s["scenarios"],
            s["one_line_refusals"],
            s["refusals"] - s["one_line_refusals"],
            s["unscored"],
        ]
        for a, s in summaries.items()
        if a in (*GENERATE_ARMS, "repeat")
    ]
    out.table(
        "Refusals and unscored scenarios in the generated arms",
        [
            SETTINGS,
            "",
            *md(
                ["Arm", "Scenarios", "One-line refusals", "Other short refusals", "Unscored"],
                refusal_rows,
            ),
        ],
    )
    out.json("arms_summary.json", {"settings": SETTINGS, "arms": summaries})
    out.json("length_ladder.json", length_ladder(out, runs, summaries, paper))
    out.json("truncation.json", truncation(out, runs, summaries))
    out.json("baselines.json", baselines(out, runs, summaries, paper))
    out.json("answer_key.json", answer_key(out, runs, summaries, orig))
    out.json("reading_pack.json", reading_pack(out, runs))
    out.json("run_to_run.json", run_to_run(out, runs, orig))
    fence_table(out)
    out.json("fence_by_text.json", fence_by_text(out, args.stage, orig_all, runs))
    out.json("other_traces.json", other_traces(out, args.stage, orig_all))
    out.json("criteria_across_arms.json", criteria_across_arms(out, runs))
    if RUN == "t17":
        out.json("length_fit.json", length_fit(out, runs, paper))
        out.json("key_and_repeat.json", key_and_repeat(out, runs))
    title = (
        "# T14 tables"
        if RUN == "t14"
        else f"# T17 tables: {'all 500 scenarios' if SCOPE == 'all' else 'the 100 subset scenarios'}"
    )
    out.text("tables.md", title + "\n\n" + f"Rebuilt by `{COMMAND}`.\n\n" + "\n".join(out.tables))
    print(
        f"Wrote {Path(out.root).relative_to(T14.parents[1]).as_posix()}/tables.md and the figures."
    )


if __name__ == "__main__":
    main()
