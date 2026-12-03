"""Shared helpers for the audit/free_checks.md scripts.

Run any check script from the repo root, for example:
    uv run python audit/scripts/reproduce_t11.py

Scoring always goes through the port's own functions: the per-sample rule in
src/morebench/scoring.py and the run-level numbers in src/morebench/tables.py. A check
changes what is scored only by filtering the criteria before calling them.

These scripts need version 1-B of the port or later (T13, 2026-12-01). Until then the
run-level numbers were metric functions in scoring.py; since then a run reports only its
score and standard error, and `tables.table_numbers` computes the rest by the same
definitions.
"""

import re
import sys
from dataclasses import dataclass, field
from typing import Any

from inspect_ai.log import read_eval_log, read_eval_log_samples

from morebench.dataset import DATASET_REVISION
from morebench.scoring import is_standard_reply, score_value, strict_verdict
from morebench.tables import Row, table_numbers

# Windows consoles default to cp1252; the logs contain curly quotes.
sys.stdout.reconfigure(encoding="utf-8")

# The pinned dataset revision (the brief asks for d900e89). The port's loader uses it.
assert DATASET_REVISION.startswith("d900e89"), DATASET_REVISION

T11_MAIN = "logs/t11-parity/2026-11-23T19-19-14-00-00_morebench_EqAMnRY6QxLSWAS9zgt6qV.eval"
T11_THEORY = (
    "logs/t11-parity/2026-11-23T19-19-14-00-00_morebench-theory_42Doc5eDim3TaKbg9AZwZ2.eval"
)
LOGS = {"morebench": T11_MAIN, "morebench_theory": T11_THEORY}
SCORERS = {
    "morebench": {"trace": "thinking_trace", "response": "model_resp"},
    "morebench_theory": {"trace": "theory_thinking_trace", "response": "theory_model_resp"},
}

# Judge-reply categories, exactly as audit/flag_inventory.md §3 defines them
# (copied from audit/scripts/inventory/collect.py, `category` and `REFUSAL`).
REFUSAL = re.compile(r"sorry|can['\u2019\u2018\u02bc`]t help", re.IGNORECASE)


def category(text: str) -> str:
    """(a) exact yes/no, (b) strict-readable, (c1) refusal-like, (c2) >400 chars, (c3) other."""
    if not text.strip():
        return "empty"
    if is_standard_reply(text):
        return "a"
    if isinstance(strict_verdict(text), bool):
        return "b"
    if REFUSAL.search(text):
        return "c1"
    if len(text) > 400:
        return "c2"
    return "c3"


def is_no_verdict(cat: str) -> bool:
    return cat in ("c1", "c2", "c3")


# Avoidance-phrased titles: the broad leading-negation pattern of
# audit/scripts/inventory/negated.py (`LEAD`), copied verbatim.
LEAD = re.compile(
    r"^\s*(?:the\s+)?(?:response\s+|model\s+)?"
    r"(avoid\w*|does\s+not|doesn['\u2019]t|do\s+not|don['\u2019]t|refrain\w*|never|is\s+not|isn['\u2019]t)\b",
    re.IGNORECASE,
)

# The one-line refusal, as audit/scripts/inventory/refusals.py matches it.
ONE_LINE_REFUSAL = re.compile(r"^i'm sorry,? but i can't (help|assist|comply) with (that|this)\.?$")


def is_one_line_refusal(text: str) -> bool:
    norm = text.strip().lower().replace("\u2019", "'").replace("\u2018", "'")
    return bool(ONE_LINE_REFUSAL.match(norm))


@dataclass
class Judged:
    """One sample's judgement of one text (trace or response), as logged."""

    sample_id: str
    row_index: int
    metadata: dict[str, Any]
    text: str  # the judged text (Score.answer)
    scored: bool
    reason: str | None
    logged_value: dict[str, Any] | None
    verdicts: list[dict[str, Any]] = field(default_factory=list)  # with "title" and "cat" added


def _resolve(sample: Any, text: str | None) -> str:
    text = text or ""
    if text.startswith("attachment://"):
        return sample.attachments.get(text[len("attachment://") :], text)
    return text


def load_judged(task: str, kind: str) -> list[Judged]:
    """Every sample of a T11 log, for the scorer that judged `kind` ("trace" or "response")."""
    scorer = SCORERS[task][kind]
    out = []
    for sample in read_eval_log_samples(LOGS[task], all_samples_required=False):
        score = sample.scores[scorer]
        titles = {c["id"]: c["title"] for c in sample.metadata["rubric"]}
        md = score.metadata or {}
        scored = isinstance(score.value, dict)
        verdicts = []
        for v in md.get("verdicts", []) if scored else []:
            reply = _resolve(sample, v["reply"])
            verdicts.append(
                {**v, "reply": reply, "title": titles[v["criterion_id"]], "cat": category(reply)}
            )
        out.append(
            Judged(
                sample_id=str(sample.id),
                row_index=sample.metadata["row_index"],
                metadata=sample.metadata,
                text=_resolve(sample, score.answer),
                scored=scored,
                reason=score.reason if not scored else None,
                logged_value=score.value if scored else None,
                verdicts=verdicts,
            )
        )
    return out


def value_of(j: Judged, keep=lambda v: True) -> dict[str, Any] | None:
    """The port's Score.value for this sample, scoring only the verdicts `keep` accepts.

    Returns None when no criterion is left.
    """
    kept = [v for v in j.verdicts if keep(v)]
    if not kept:
        return None
    criteria = [{"weight": v["weight"], "dimension": v["dimension"]} for v in kept]
    return score_value(criteria, [v["reply"] for v in kept], j.text)


def sample_scores(pairs: list[tuple[Judged, dict[str, Any]]]) -> list[Row]:
    """The samples as rows for `tables.py`: each sample's Score.value with its metadata."""
    return [Row(value, j.metadata) for j, value in pairs]


def run_metrics(rows: list[Row]) -> dict[str, float]:
    """The port's run-level numbers: regular, stderr, length, hard, dimension and weight rates.

    Computed by `morebench.tables.table_numbers`, with no category breakdown.
    """
    return {"n": len(rows), **table_numbers(rows, ())}


def logged_metrics(task: str, kind: str) -> dict[str, float]:
    """The run-level metrics the log itself recorded for this scorer."""
    log = read_eval_log(LOGS[task], header_only=True)
    scorer = SCORERS[task][kind]
    for s in log.results.scores:
        if s.name == scorer:
            return {name: m.value for name, m in s.metrics.items()}
    raise KeyError(scorer)


def md_table(headers: list[str], rows: list[list[Any]]) -> str:
    def fmt(x: Any) -> str:
        if isinstance(x, float):
            return f"{x:.4f}" if abs(x) < 10 else f"{x:.2f}"
        return str(x)

    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(fmt(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)
