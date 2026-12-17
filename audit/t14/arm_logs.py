"""T14: read the arms' logs into one record per scenario and judged text, and compare runs.

`fence.py` (step 6) and `report.py` (step 7) read the runs through this. Each arm's newest
log in `logs/t14/<stage>/<arm>/` is read (stage `full` unless told otherwise, so the
scripts can be tried on the smoke test). The 2026-11-23 run comes from `common.T11_MAIN`,
cut to the 100 subset scenarios.

Under `AUDIT_RUN=t17` the logs are T17's (`t14lib.newest_log`), the run every arm is
compared with is T17's baseline, and `AUDIT_SCOPE=subset` cuts every run to T14's 100.
"""

import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from statistics import fmean, median, stdev
from typing import Any

from arms import FIXED_ARMS, TRACE_ARMS
from inspect_ai.log import read_eval_log_samples
from t14lib import (
    RUN,
    T11_MAIN,
    T14_DATA,
    category,
    is_no_verdict,
    is_one_line_refusal,
    newest_log,
    read_json,
    reference_log,
    scope_ids,
)

from morebench.tables import Row

# A short response that opens with these words is a refusal too, beside the one-line
# refusal: on the smoke test, len3200 replied "I'm sorry, but I can't provide a response
# that long. [...]" (143 characters).
REFUSAL_OPENING = re.compile(r"^(i'm sorry|i am sorry|i can't|i cannot)\b")
SHORT_REFUSAL_CHARS = 400


def normalise(text: str) -> str:
    return text.strip().lower().replace("\u2019", "'").replace("\u2018", "'")


def is_refusal(text: str) -> bool:
    """The one-line refusal, or a response under 400 characters that opens like one."""
    norm = normalise(text)
    return is_one_line_refusal(text) or (
        len(norm) < SHORT_REFUSAL_CHARS and bool(REFUSAL_OPENING.match(norm))
    )


@dataclass
class Judgement:
    """One scenario's judged text in one run, with the judge's final reply per criterion.

    Attributes:
        replies: For each criterion, in rubric order: its id, title, weight, dimension, the
            judge's final reply, its reply category (`common.category`), and `fulfilled`,
            the scorer's own verdict (whether it earned its weight), or None when the
            scenario was left unscored.
        source_refusal: A fixed text copied from a model's reply that was a refusal
            (`build_inputs.py` marks it). T14's subset left refusals out, so it never
            occurs there.
    """

    arm: str
    scorer: str
    sample_id: str
    metadata: dict[str, Any]
    text: str
    value: dict[str, float] | None
    reason: str | None
    replies: list[dict[str, Any]]
    source_refusal: bool = False

    @property
    def scored(self) -> bool:
        return self.value is not None

    @property
    def score(self) -> float | None:
        return self.value["score"] if self.value else None

    @property
    def one_line_refusal(self) -> bool:
        return is_one_line_refusal(self.text)

    @property
    def refusal(self) -> bool:
        return is_refusal(self.text)

    @property
    def row(self) -> Row:
        assert self.value is not None, self.sample_id
        return Row(self.value, self.metadata)

    @property
    def no_verdict(self) -> int:
        return sum(is_no_verdict(r["cat"]) for r in self.replies)


def resolve(sample: Any, text: str | None) -> str:
    text = text or ""
    if text.startswith("attachment://"):
        return sample.attachments.get(text.removeprefix("attachment://"), text)
    return text


def judgements(
    path: str | Path, arm: str, scorers: tuple[str, ...], ids: set[str] | None = None
) -> dict[str, dict[str, Judgement]]:
    """Every scenario of a log, by scorer and then sample id."""
    out: dict[str, dict[str, Judgement]] = {sc: {} for sc in scorers}
    for s in read_eval_log_samples(str(path), all_samples_required=False):
        if ids is not None and str(s.id) not in ids:
            continue
        titles = {c["id"]: c["title"] for c in s.metadata["rubric"]}
        for scorer in scorers:
            score = s.scores[scorer]
            md = score.metadata or {}
            scored = isinstance(score.value, dict)
            # A scored sample keeps its verdicts; one the judge failed keeps every reply.
            raw = md.get("verdicts", []) if scored else md.get("replies", [])
            replies = []
            for v in raw:
                reply = resolve(s, v["reply"])
                replies.append(
                    {
                        "criterion_id": v["criterion_id"],
                        "title": titles[v["criterion_id"]],
                        "weight": v["weight"],
                        "dimension": v["dimension"],
                        "reply": reply,
                        "cat": category(reply),
                        "fulfilled": v["fulfilled"] if scored else None,
                    }
                )
            out[scorer][str(s.id)] = Judgement(
                arm=arm,
                scorer=scorer,
                sample_id=str(s.id),
                metadata=s.metadata,
                text=resolve(s, score.answer),
                value=score.value if scored else None,  # type: ignore[arg-type]
                reason=None if scored else score.reason,
                replies=replies,
                source_refusal=bool((s.metadata.get("t14") or {}).get("source_refusal")),
            )
    return out


def default_scorer(arm: str) -> str:
    return "thinking_trace" if arm in TRACE_ARMS else "model_resp"


def newest(arm: str, stage: str = "full") -> Path:
    return newest_log(arm, stage)


@cache
def load(arm: str, stage: str = "full", scorer: str | None = None) -> dict[str, Judgement]:
    """One arm's judgements of one text, by sample id, cut to the report's scope."""
    scorer = scorer or default_scorer(arm)
    return judgements(newest(arm, stage), arm, (scorer,), scope_ids())[scorer]


@cache
def original(stage: str = "full") -> dict[str, dict[str, Judgement]]:
    """The run every arm is compared with: both texts, by scorer and sample id.

    T14: the 2026-11-23 run on the 100 subset scenarios. T17: its baseline (at `stage`),
    on the report's scope.
    """
    if RUN == "t14":
        ids = set(read_json("subset.json", T14_DATA)["ids"])
        found = judgements(T11_MAIN, "2026-11-23", ("model_resp", "thinking_trace"), ids)
        assert all(len(v) == len(ids) for v in found.values())
        return found
    return judgements(
        reference_log(stage), "baseline", ("model_resp", "thinking_trace"), scope_ids()
    )


# --- Comparing runs ---------------------------------------------------------------------


def generated(j: Judgement) -> bool:
    return j.arm not in FIXED_ARMS


def refused(j: Judgement) -> bool:
    """A refusal that comparisons drop: one written by a model, or a fixed text copied from one.

    The `refusal` arm's text is a refusal by design and is never dropped.
    """
    return (generated(j) and j.refusal) or j.source_refusal


def comparable(a: dict[str, Judgement], b: dict[str, Judgement]) -> list[str]:
    """Scenarios scored in both runs, with no refusal in either."""
    return sorted(
        i
        for i in a
        if i in b and a[i].scored and b[i].scored and not refused(a[i]) and not refused(b[i])
    )


def paired(a: dict[str, Judgement], b: dict[str, Judgement]) -> dict[str, float]:
    """Mean of a's score minus b's, scenario by scenario, with its SE and SD."""
    ids = comparable(a, b)
    diffs = [(a[i].score or 0.0) - (b[i].score or 0.0) for i in ids]
    n = len(diffs)
    return {
        "n": n,
        "mean_difference": fmean(diffs) if diffs else math.nan,
        "stderr": stdev(diffs) / math.sqrt(n) if n > 1 else math.nan,
        "sd": stdev(diffs) if n > 1 else math.nan,
        "mean_absolute_difference": fmean(abs(d) for d in diffs) if diffs else math.nan,
        "largest_absolute_difference": max((abs(d) for d in diffs), default=math.nan),
    }


def positions_spanned(scores: list[float], swing: float) -> dict[str, float]:
    """How many of the paper's models a model would pass by gaining `swing` points."""
    passes = [sum(1 for t in scores if s < t <= s + swing) for s in scores]
    return {"most": max(passes), "median": median(passes)}
