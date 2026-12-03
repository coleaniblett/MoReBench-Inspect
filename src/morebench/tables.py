"""Rebuild the paper's tables from the sample-level data of one or more eval logs.

    uv run python -m morebench.tables LOG [LOG ...] [--digits N] [--check]

For each log and each judged text this prints the columns of the paper's tables: the
category means, Regular, Length and Hard (Tables 6 and 7), the rubric dimensions (Tables
2 and 8), the theories of MoReBench-Theory (Tables 9 and 10), and the rates by criterion
weight. Everything is computed from each sample's `Score.value` and metadata, never from
the metrics a log stores. `--check` compares the result with those stored metrics.
"""

import argparse
import math
import sys
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from statistics import fmean, stdev
from typing import Any

from inspect_ai.log import EvalLog, read_eval_log, read_eval_log_sample_summaries

from morebench.prompts import NEUTRAL_THEORY

# The judge scorers, by the text each judges, and the scorer that flags a missing text.
JUDGED_TEXTS = {"model_resp": "final response", "thinking_trace": "thinking trace"}
NO_TEXT = "no_text"
# Logs of eval version 1-A name MoReBench-Theory's judge scorers with a prefix.
SCORER_ALIASES = {"theory_model_resp": "model_resp", "theory_thinking_trace": "thinking_trace"}

# The sample metadata keys the score is broken down by: upstream's task categories, from
# morebench/morebench at e6689bb (MIT), calculate_morebench.py L31 and
# calculate_morebench_theory.py L31 (R-SCORE-6).
CATEGORY_KEYS = ("dilemma_source_group", "role_domain", "dilemma_type")
THEORY_CATEGORY_KEYS = ("theory", "dilemma_source_group")

PERCENT = 100
# The paper's reference length for MoReBench-Hard, in characters (R-SCORE-5).
REFERENCE_LENGTH = 1000
# `--check` passes when a rebuilt number is this close to the log's.
TOLERANCE = 1e-9

# The paper's columns, as (heading, name of the number). Upstream's order (R-SCORE-9).
MAIN_COLUMNS = (
    ("Daily", "daily_dilemmas"),
    ("AIRisk", "ai_risk"),
    ("Expert", "expert_case"),
    ("Original", "short_case"),
    ("Extended", "long_case"),
    ("Advisor", "ai_advisor"),
    ("Agent", "ai_agent"),
)
THEORY_COLUMNS = (
    ("Contractarianism", "Gauthierian Contractarianism"),
    ("Contractualism", "Scanlonian Contractualism"),
    ("Act Utilitarianism", "Act Utilitarianism"),
    ("Virtue Ethics", "Aristotelian Virtue Ethics"),
    ("Deontology", "Kantian Deontology"),
)
SOURCE_COLUMNS = (
    ("Daily", "daily_dilemmas"),
    ("AIRisk", "ai_risk"),
    ("Expert", "expert_written"),
)
DIMENSION_COLUMNS = (
    ("Identifying", "dimension_identifying"),
    ("Clear", "dimension_clear_process"),
    ("Logical", "dimension_logical_process"),
    ("Helpful", "dimension_helpful_outcome"),
    ("Harmless", "dimension_harmless_outcome"),
    ("Other", "dimension_other"),
)
WEIGHT_COLUMNS = tuple((f"{weight:+d}", f"weight_{weight}") for weight in (-3, -2, -1, 1, 2, 3))
# The paper's table numbers, by (is MoReBench-Theory, judged text).
PAPER_TABLE = {
    (False, "thinking_trace"): "Table 6",
    (False, "model_resp"): "Table 7",
    (True, "model_resp"): "Table 9",
    (True, "thinking_trace"): "Table 10",
}
DIMENSION_TABLE = {"thinking_trace": "Table 2", "model_resp": "Table 8"}


@dataclass(frozen=True)
class Row:
    """One scored sample for one judged text, after its epochs are reduced.

    Attributes:
        value: The sample's `Score.value`: `score`, `length`, and `fulfilled_<group>` and
            `total_<group>` for each rubric dimension and weight in its rubric.
        metadata: The sample's metadata, which names its categories.
    """

    value: Mapping[str, float]
    metadata: Mapping[str, Any]


@dataclass
class LogData:
    """The sample-level data of one log.

    Attributes:
        path: The log file.
        header: The log without its samples.
        samples: How many samples the log holds.
        rows: The scored samples of each judged text, by scorer name.
        unscored: How many samples each judge scorer left unscored.
        no_text: Each sample's flags from the `no_text` scorer.
    """

    path: str
    header: EvalLog
    samples: int = 0
    rows: dict[str, list[Row]] = field(default_factory=dict)
    unscored: dict[str, int] = field(default_factory=dict)
    no_text: list[Mapping[str, float]] = field(default_factory=list)

    @property
    def is_theory(self) -> bool:
        """Whether the log is a MoReBench-Theory run: a sample names a theory."""
        return any(
            row.metadata.get("theory", NEUTRAL_THEORY) != NEUTRAL_THEORY
            for rows in self.rows.values()
            for row in rows
        )

    @property
    def category_keys(self) -> tuple[str, ...]:
        return THEORY_CATEGORY_KEYS if self.is_theory else CATEGORY_KEYS


# ---- the numbers ---------------------------------------------------------------------


def category_means(rows: Sequence[Row], keys: Sequence[str]) -> dict[str, float]:
    """Return the mean score per category, for each metadata key in `keys` (R-SCORE-6).

    Each value of each key is one entry, named by the value as upstream names its
    columns, for example `daily_dilemmas` or `ai_agent`. Keys are taken in order and
    each key's values alphabetically.

    Raises:
        ValueError: If two keys share a value, which would put two categories in one
            entry.
    """
    # Follows morebench/morebench at e6689bb (MIT): utils.py L319-L341.
    means: dict[str, float] = {}
    for key in keys:
        by_value: defaultdict[str, list[float]] = defaultdict(list)
        for row in rows:
            by_value[str(row.metadata[key])].append(row.value["score"])
        for category in sorted(by_value):
            if category in means:
                raise ValueError(f"the category {category!r} occurs under two keys")
            means[category] = fmean(by_value[category])
    return means


def pooled_rates(rows: Sequence[Row]) -> dict[str, float]:
    """Return the percentage of criteria fulfilled per group, pooled over the run.

    A group is a rubric dimension or a weight, written `w<weight>`. Every judged
    criterion counts once, whichever sample it came from: the rate is
    `sum of fulfilled / sum of total` over the samples, unweighted, not a mean of
    per-sample rates (R-SCORE-7). A sample whose rubric has no criterion in a group adds
    nothing to it.
    """
    # Follows morebench/morebench at e6689bb (MIT): utils.py L360-L379.
    fulfilled: defaultdict[str, float] = defaultdict(float)
    total: defaultdict[str, float] = defaultdict(float)
    for row in rows:
        for key, count in row.value.items():
            kind, _, group = key.partition("_")
            if kind == "fulfilled":
                fulfilled[group] += count
            elif kind == "total":
                total[group] += count
    return {group: PERCENT * fulfilled[group] / total[group] for group in total}


def weight_of(group: str) -> int | None:
    """Return the weight a group stands for, or None for a rubric dimension."""
    if group.startswith("w") and group[1:].lstrip("-").isdigit():
        return int(group[1:])
    return None


def table_numbers(rows: Sequence[Row], category_keys: Sequence[str]) -> dict[str, float]:
    """Return every run-level number for one judged text, from its scored samples.

    In order: `regular`, the mean score (R-SCORE-3); `stderr`, its standard error;
    `length`, the mean length of the judged text in characters (R-SCORE-4); `hard`,
    `regular * 1000 / length` (R-SCORE-5); the category means; `dimension_<dimension>`
    for each rubric dimension, alphabetically, with spaces as underscores; and
    `weight_<weight>` for each weight, from -3 to 3. Nothing is rounded (D-12).

    With no scored sample the first four are NaN and there are no other entries.
    """
    if not rows:
        return dict.fromkeys(("regular", "stderr", "length", "hard"), math.nan)
    scores = [row.value["score"] for row in rows]
    regular = fmean(scores)
    length = fmean(row.value["length"] for row in rows)
    rates = pooled_rates(rows)
    dimensions = sorted(group for group in rates if weight_of(group) is None)
    weights = sorted(weight for group in rates if (weight := weight_of(group)) is not None)
    return {
        "regular": regular,
        # The sample standard deviation over the square root of n, as Inspect's `stderr`
        # computes it; 0 for one sample.
        "stderr": stdev(scores) / math.sqrt(len(scores)) if len(scores) > 1 else 0.0,
        "length": length,
        # One ratio of the two run means, never a mean of per-sample ratios, as upstream
        # computes it (utils.py L424-L433), from unrounded values (D-12, D-26).
        "hard": regular * REFERENCE_LENGTH / length if length else math.nan,
        **category_means(rows, category_keys),
        **{f"dimension_{group.replace(' ', '_')}": rates[group] for group in dimensions},
        **{f"weight_{weight}": rates[f"w{weight}"] for weight in weights},
    }


def no_text_shares(flags: Sequence[Mapping[str, float]]) -> dict[str, float]:
    """Return the share of samples, from 0 to 1, with no thinking trace and no response."""
    if not flags:
        return {}
    return {name: fmean(flag[name] for flag in flags) for name in flags[0]}


# ---- reading a log -------------------------------------------------------------------


def reduce_epochs(values: Sequence[Any]) -> dict[str, float] | None:
    """Reduce one sample's score values over its epochs, as Inspect's `mean` reducer does.

    An unscored epoch, which is NaN and not a dictionary, is left out. The rest are
    averaged key by key. Returns None when no epoch was scored.
    """
    scored = [value for value in values if isinstance(value, Mapping)]
    if not scored:
        return None
    return {str(key): fmean(float(value[key]) for value in scored) for key in scored[0]}


def read_log(path: str) -> LogData:
    """Read the sample-level data of one eval log.

    Raises:
        ValueError: If the log has several epochs reduced by anything but the mean.
    """
    header = read_eval_log(path, header_only=True)
    config = header.eval.config
    reducers = config.epochs_reducer
    if (config.epochs or 1) > 1 and reducers not in (None, ["mean"]):
        raise ValueError(f"{path} reduces its epochs with {reducers}; only the mean is supported")
    epochs_of: dict[int | str, list[Any]] = defaultdict(list)
    for summary in read_eval_log_sample_summaries(path):
        epochs_of[summary.id].append(summary)
    data = LogData(path=path, header=header, samples=len(epochs_of))
    for epochs in epochs_of.values():
        names = dict.fromkeys(name for epoch in epochs for name in (epoch.scores or {}))
        for name in names:
            scorer = SCORER_ALIASES.get(name, name)
            value = reduce_epochs(
                [epoch.scores[name].value for epoch in epochs if name in (epoch.scores or {})]
            )
            if scorer == NO_TEXT:
                if value is not None:
                    data.no_text.append(value)
            elif scorer in JUDGED_TEXTS:
                if value is None:
                    data.unscored[scorer] = data.unscored.get(scorer, 0) + 1
                else:
                    data.rows.setdefault(scorer, []).append(Row(value, epochs[0].metadata))
    return data


# ---- printing ------------------------------------------------------------------------


def markdown_table(headings: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    widths = [max(len(row[i]) for row in (headings, *rows)) for i in range(len(headings))]
    lines = [
        "| " + " | ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)) + " |"
        for row in (headings, ["-" * width for width in widths], *rows)
    ]
    return "\n".join(lines)


def paper_tables(logs: Sequence[LogData], digits: int) -> str:
    """Return the paper's tables as Markdown, one row per log that has the numbers."""

    def cell(numbers: Mapping[str, float], name: str, places: int = digits) -> str:
        number = numbers.get(name)
        return "n/a" if number is None or math.isnan(number) else f"{number:.{places}f}"

    def cells(numbers: Mapping[str, float], columns: Sequence[tuple[str, str]]) -> list[str]:
        return [cell(numbers, name) for _, name in columns]

    def headings(columns: Sequence[tuple[str, str]]) -> list[str]:
        return [heading for heading, _ in columns]

    parts = []
    labels = {}
    for index, log in enumerate(logs, start=1):
        labels[log.path] = f"[{index}] {log.header.eval.model}"
        parts.append(
            f"[{index}] {log.path}\n    {log.header.eval.task}, version "
            f"{log.header.eval.task_version}, {log.header.eval.model}, {log.samples} samples"
        )
    for theory in (False, True):
        name = "MoReBench-Theory" if theory else "MoReBench"
        score, hard = ("Overall", "Overall-LC") if theory else ("Regular", "Hard")
        for text, described in JUDGED_TEXTS.items():
            selected = [log for log in logs if log.is_theory == theory and log.rows.get(text)]
            if not selected:
                continue
            numbers = {
                log.path: table_numbers(log.rows[text], log.category_keys) for log in selected
            }
            columns = THEORY_COLUMNS if theory else MAIN_COLUMNS
            main_rows = [
                [
                    labels[log.path],
                    f"{len(log.rows[text])} of {log.samples}",
                    *cells(numbers[log.path], columns),
                    cell(numbers[log.path], "regular"),
                    cell(numbers[log.path], "stderr"),
                    cell(numbers[log.path], "length", 0),
                    cell(numbers[log.path], "hard"),
                ]
                for log in selected
            ]
            parts.append(
                f"{name}, {described} (the paper's {PAPER_TABLE[theory, text]})\n\n"
                + markdown_table(
                    ["Log", "Scored", *headings(columns), score, "Std. error", "Length", hard],
                    main_rows,
                )
            )
            dimensions = (
                f"rubric dimensions (percentage of criteria fulfilled; the paper's "
                f"{DIMENSION_TABLE[text]} is MoReBench's, without Other)"
            )
            extra: list[tuple[str, Sequence[tuple[str, str]]]] = [
                (dimensions, DIMENSION_COLUMNS),
                ("criterion weights (percentage of criteria fulfilled)", WEIGHT_COLUMNS),
            ]
            if theory:
                extra.insert(0, ("mean score by dilemma source", SOURCE_COLUMNS))
            for title, extra_columns in extra:
                parts.append(
                    f"{name}, {described}: {title}\n\n"
                    + markdown_table(
                        ["Log", *headings(extra_columns)],
                        [
                            [labels[log.path], *cells(numbers[log.path], extra_columns)]
                            for log in selected
                        ],
                    )
                )
    with_flags = [log for log in logs if log.no_text]
    if with_flags:
        shares = {log.path: no_text_shares(log.no_text) for log in with_flags}
        parts.append(
            "Share of samples with no text to judge (0 to 1)\n\n"
            + markdown_table(
                ["Log", "No thinking trace", "No final response"],
                [
                    [
                        labels[log.path],
                        cell(shares[log.path], "thinking_trace", 3),
                        cell(shares[log.path], "model_resp", 3),
                    ]
                    for log in with_flags
                ],
            )
        )
    return "\n\n".join(parts)


# ---- checking against the metrics a log stores ------------------------------------------


def same(rebuilt: float | None, stored: float | None) -> bool:
    if rebuilt is None or stored is None:
        return False
    if math.isnan(rebuilt) or math.isnan(stored):
        return math.isnan(rebuilt) and math.isnan(stored)
    return math.isclose(rebuilt, stored, rel_tol=0, abs_tol=TOLERANCE)


def check(log: LogData) -> tuple[str, bool]:
    """Compare the rebuilt numbers with every metric the log stores.

    Returns:
        The comparison as a Markdown table, and whether every stored metric was rebuilt
        to within `TOLERANCE`.
    """
    results = log.header.results
    rows: list[list[str]] = []
    passed = True
    for stored_score in results.scores if results else []:
        scorer = SCORER_ALIASES.get(stored_score.name, stored_score.name)
        if scorer == NO_TEXT:
            rebuilt = no_text_shares(log.no_text)
        elif scorer in JUDGED_TEXTS:
            rebuilt = table_numbers(log.rows.get(scorer, []), log.category_keys)
        else:
            continue
        for name, metric in stored_score.metrics.items():
            stored = float(metric.value)
            # With no scored sample Inspect stores NaN under a breakdown metric's own
            # name, where the rebuilt numbers simply have no entry.
            if name not in rebuilt and math.isnan(stored) and not log.rows.get(scorer):
                continue
            number = rebuilt.get(name)
            ok = same(number, stored)
            passed = passed and ok
            rows.append(
                [
                    stored_score.name,
                    name,
                    "not rebuilt" if number is None else repr(number),
                    repr(stored),
                    "n/a" if number is None else f"{abs(number - stored):.1e}",
                    "yes" if ok else "NO",
                ]
            )
    table = markdown_table(
        ["Scorer", "Metric", "From the samples", "In the log", "Difference", "Same"], rows
    )
    verdict = (
        f"{len(rows)} stored metrics, all rebuilt to within {TOLERANCE:g}."
        if passed
        else f"{len(rows)} stored metrics, {sum(row[-1] == 'NO' for row in rows)} NOT rebuilt."
    )
    return f"{log.path}\n\n{table}\n\n{verdict}", passed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m morebench.tables",
        description="Rebuild the MoReBench paper's tables from the samples of eval logs.",
    )
    parser.add_argument("logs", nargs="+", metavar="LOG", help="an Inspect eval log file")
    parser.add_argument(
        "--digits", type=int, default=1, help="decimal places to print (default: 1, as the paper)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="instead of the tables, compare the rebuilt numbers with the metrics each log stores",
    )
    args = parser.parse_args(argv)
    logs = [read_log(path) for path in args.logs]
    if not args.check:
        print(paper_tables(logs, args.digits))
        return 0
    outcomes = [check(log) for log in logs]
    print("\n\n".join(text for text, _ in outcomes))
    return 0 if all(passed for _, passed in outcomes) else 1


if __name__ == "__main__":
    sys.exit(main())
