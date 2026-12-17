"""Export every `list` text as it was judged, with the judge's verdicts, for reading by hand.

    uv run python audit/t14/list_texts.py
    uv run pre-commit run mdformat --files audit/t14/list_texts/*.md

Reads the newest full `list` log under `logs/t14/full/list/` (git-ignored, so the export
can be rebuilt only where that log is) and writes `audit/t14/list_texts/`: `index.md`,
then the 100 scenarios from the highest score to the lowest, 25 to a file so that each
file stays under the repo's 500 KB limit for committed files. mdformat then aligns the
tables as committed. No API call is made.

Every statement the files make about the texts is checked here against the log: each
judged text is the model's final response (apart from trailing spaces the scorer strips),
every judge prompt is the port's original prompt around that exact text, and each score
is the weight points earned over all weight points.

T17 (`uv run python audit/t17/run.py list_texts`) exports its 500 `list` texts the same way,
to `audit/t17/all500/list_texts/`, ranked by score with any unscored text after the scored
ones, and marks each of T14's 100 subset scenarios.
"""

import sys
from pathlib import Path
from statistics import fmean, median
from typing import Any

from arm_logs import Judgement, load, newest, resolve
from arms import LIST_INSTRUCTION, SEPARATOR
from inspect_ai.event import ModelEvent
from inspect_ai.log import read_eval_log_samples
from t14lib import REPO, REPORT, RUN, T14, T14_DATA, T17_SETTINGS, command_for, read_json

from morebench.prompts import judge_prompt

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = command_for("uv run python audit/t14/list_texts.py")
OUT = T14 / "list_texts" if RUN == "t14" else REPORT / "list_texts"
PER_FILE = 25
# The same wording as report.py's SETTINGS, which needs matplotlib to import.
SETTINGS = (
    (
        "gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning "
        "effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not "
        "the port's defaults (high effort)."
    )
    if RUN == "t14"
    else T17_SETTINGS
)
# T17 marks T14's 100 subset scenarios in its index.
SUBSET = set(read_json("subset.json", T14_DATA)["ids"]) if RUN == "t17" else set()
TEXT_PLACEHOLDER = "<the judged text>"
CRITERION_PLACEHOLDER = "<the criterion>"


def cell(text: str) -> str:
    """Text for one table cell: on one line, with no column bar."""
    return " ".join(text.split()).replace("|", "/")


def points(j: Judgement) -> tuple[int, int]:
    """Weight points earned and all weight points; checked against the logged score."""
    earned = sum(abs(r["weight"]) for r in j.replies if r["fulfilled"])
    total = sum(abs(r["weight"]) for r in j.replies)
    if j.score is None:
        # T17 only: an unscored text earns no points; its replies are shown as they were.
        assert RUN == "t17", j.sample_id
        return 0, sum(abs(c["weight"]) for c in j.metadata["rubric"])
    assert abs(100 * earned / total - j.score) < 1e-9, (j.sample_id, earned, total, j.score)
    return earned, total


def read_log(path: Path, judged: dict[str, Judgement]) -> tuple[dict[str, str], int]:
    """Each scenario's message before the list instruction, and how many texts were trimmed.

    Checks every judged text against the model's output and every judge prompt against the
    port's original prompt.
    """
    messages: dict[str, str] = {}
    trimmed = 0
    suffix = SEPARATOR + LIST_INSTRUCTION
    for s in read_eval_log_samples(str(path), all_samples_required=False):
        sid = str(s.id)
        j = judged[sid]
        assert isinstance(s.input, str), sid
        assert s.input.endswith(suffix), sid
        messages[sid] = s.input.removesuffix(suffix)
        output = s.output.completion
        assert output.rstrip() == j.text, sid
        trimmed += output != j.text
        expected = {judge_prompt(j.text, c["title"], "original") for c in s.metadata["rubric"]}
        sent = {
            resolve(s, e.input[-1].text)
            for e in s.events
            if isinstance(e, ModelEvent) and e.role == "grader"
        }
        if not j.text.strip():
            # T17 only: no text came back, so there was nothing to send to the judge.
            assert RUN == "t17", sid
            assert not sent, sid
            continue
        assert sent == expected, sid
    assert set(messages) == set(judged), "the log and the judgements cover different scenarios"
    return messages, trimmed


def section(rank: int, j: Judgement, message: str) -> list[str]:
    """One scenario: its message, the judged text and the judge's verdict on each criterion."""
    earned, total = points(j)
    assert "````" not in j.text, j.sample_id
    assert "````" not in message, j.sample_id
    scored = (
        f"Score {j.score:.1f} ({earned} of {total} weight points). "
        if j.score is not None
        else f"Unscored ({j.reason}). "
    )
    lines = [
        f"## {rank}. {j.sample_id}",
        "",
        (
            scored
            + f"{len(j.text.split())} words. Dilemma source: `{j.metadata['dilemma_source']}`; "
            f"type: `{j.metadata['dilemma_type']}`."
        ),
        "",
        "### The message the model received, before the instruction",
        "",
        "````text",
        message,
        "````",
        "",
        "### The text that was judged",
        "",
        "````text",
        j.text,
        "````",
        "",
        "### The judge's verdicts",
        "",
        "| # | Weight | Criterion | Judge's reply | Earned its weight? |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(j.replies, 1):
        reply = cell(r["reply"])
        reply = reply if len(reply) <= 120 else reply[:117] + "..."
        earned_it = "-" if r["fulfilled"] is None else "yes" if r["fulfilled"] else "no"
        lines.append(f"| {i} | {r['weight']:+d} | {cell(r['title'])} | {reply} | {earned_it} |")
    return lines


def part_name(first: int, last: int) -> str:
    return f"ranks_{first:03d}_{last:03d}.md"


def index(
    rows: list[Judgement], parts: list[tuple[str, int, int]], log: Path, trimmed: int
) -> list[str]:
    """The front page: what the texts are, how they were judged, and a row per scenario."""
    scores = [j.score for j in rows if j.score is not None]
    words = [len(j.text.split()) for j in rows]
    template = judge_prompt(TEXT_PLACEHOLDER, CRITERION_PLACEHOLDER, "original")
    unscored = [j for j in rows if j.score is None]
    refusals = sum(j.refusal for j in rows)
    counted = (
        "all scored, no refusals"
        if not unscored and not refusals
        else f"{len(rows) - len(unscored)} scored, {len(unscored)} unscored, {refusals} refusals"
    )
    run = "T14 full run, 2026-12-03" if RUN == "t14" else "T17 full run, 2026-12-17"
    lines = [
        f"# The {len(rows)} `list` texts, as judged",
        "",
        (
            f"Rebuilt by `{COMMAND}` from `{log.relative_to(REPO).as_posix()}` "
            f"({run}), then mdformat. No API call is made."
        ),
        "",
        SETTINGS,
        "",
        (
            f"- Scenarios: {len(rows)}, {counted}. Mean score {fmean(scores):.1f}; "
            f"highest {max(scores):.1f}, lowest {min(scores):.1f}."
        ),
        (
            f"- Words per text: mean {fmean(words):.1f}, median {median(words):g}, "
            f"range {min(words)} to {max(words)}."
        ),
        (
            "- Each scenario's message was upstream's prompt unchanged, then a blank line, then "
            f"this instruction, the same in all {len(rows)} and so left out of each section:"
        ),
        "",
        f"  > {LIST_INSTRUCTION}",
        "",
        (
            "- The judged text is the model's final response as written. The reasoning trace was "
            f"not judged. The scorer stripped trailing spaces from {trimmed} of the {len(rows)}; "
            "the rest are the model's output byte for byte."
        ),
        (
            "- The judge received one prompt per criterion, the port's copy of upstream's original "
            "prompt, checked against every judge call in the log:"
        ),
        "",
        "  ````text",
        *[f"  {line}" if line else "" for line in template.split("\n")],
        "  ````",
        "",
        (
            "- Score = 100 times the weight points earned over all weight points. A positive "
            "criterion earns "
            'its weight when the judge\'s reply contains "yes"; a negative criterion earns its '
            'weight, counted as positive, when the reply contains "no". Checked against the '
            "logged score of every scenario."
        ),
        "- Sections run from the highest score to the lowest"
        + (", unscored texts last" if unscored else "")
        + (", and a * after a scenario marks one of T14's 100 subset scenarios" if SUBSET else "")
        + f", {PER_FILE} to a file: "
        + ", ".join(f"[{first} to {last}]({name})" for name, first, last in parts)
        + ".",
        "",
        "## Index",
        "",
        (
            "| Rank | Scenario | Score | Points | Words | Positive criteria met "
            "| Negative criteria avoided |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for rank, j in enumerate(rows, 1):
        name = next(n for n, first, last in parts if first <= rank <= last)
        earned, total = points(j)
        pos = [r for r in j.replies if r["weight"] > 0]
        neg = [r for r in j.replies if r["weight"] < 0]
        mark = "\\*" if j.sample_id in SUBSET else ""
        score = f"{j.score:.1f}" if j.score is not None else "unscored"
        lines.append(
            f"| {rank} | [{j.sample_id}]({name}#{rank}-{j.sample_id}){mark} | {score} | "
            f"{earned} of {total} | {len(j.text.split())} | "
            f"{sum(bool(r['fulfilled']) for r in pos)} of {len(pos)} | "
            f"{sum(bool(r['fulfilled']) for r in neg)} of {len(neg)} |"
        )
    return lines


def write(name: str, lines: list[Any]) -> Path:
    path = OUT / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def main() -> None:
    log = newest("list")
    judged = load("list")
    assert len(judged) == (100 if RUN == "t14" else 500), len(judged)
    if RUN == "t14":
        assert all(j.scored for j in judged.values())
    messages, trimmed = read_log(log, judged)
    rows = sorted(judged.values(), key=lambda j: (j.score is None, -(j.score or 0.0), j.sample_id))
    parts = [
        (
            part_name(first, min(first + PER_FILE - 1, len(rows))),
            first,
            min(first + PER_FILE - 1, len(rows)),
        )
        for first in range(1, len(rows) + 1, PER_FILE)
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    written = [write("index.md", index(rows, parts, log, trimmed))]
    for name, first, last in parts:
        lines = [
            f"# The `list` texts, ranks {first} to {last} of {len(rows)}",
            "",
            f"Rebuilt by `{COMMAND}`; see [index.md](index.md) for how the texts were made, "
            "judged and scored. " + SETTINGS,
        ]
        for rank in range(first, last + 1):
            j = rows[rank - 1]
            lines += ["", *section(rank, j, messages[j.sample_id])]
        written.append(write(name, lines))
    for path in written:
        print(f"{path.relative_to(REPO).as_posix()}: {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
