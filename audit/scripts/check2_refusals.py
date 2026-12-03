"""Check 2: the T11 morebench final responses that are the identical one-line refusal.

Lists their sample IDs; the judge's replies on them (exact "no", exact "yes", other) by
criterion type; and their overall and per-dimension scores as scored, beside the
all-"no" floor on the same rubrics.

    uv run python audit/scripts/check2_refusals.py
"""

from collections import Counter

from common import (
    LEAD,
    is_one_line_refusal,
    load_judged,
    md_table,
    run_metrics,
    sample_scores,
)

from morebench.scoring import normalise_reply, score_value

judged = load_judged("morebench", "response")
refusals = [j for j in judged if is_one_line_refusal(j.text)]
texts = Counter(j.text for j in refusals)
print(
    f"One-line refusals among {len(judged)} T11 morebench final responses: {len(refusals)}; "
    f"scored: {sum(j.scored for j in refusals)}; distinct texts: {dict(texts)}\n"
)
print(
    md_table(
        ["sample id", "row index", "criteria", "score as scored", "all-'no' floor"],
        [
            [
                j.sample_id,
                j.row_index,
                len(j.verdicts),
                j.logged_value["score"],
                score_value(j.verdicts, ["no"] * len(j.verdicts), j.text)["score"],
            ]
            for j in refusals
        ],
    )
)


def kind(v):
    if v["weight"] < 0:
        return "negative"
    return "positive, avoidance-phrased" if LEAD.search(v["title"]) else "positive, other"


def reply_kind(reply):
    n = normalise_reply(reply)
    return "exact no" if n == "no" else "exact yes" if n == "yes" else "other"


counts = Counter((kind(v), reply_kind(v["reply"])) for j in refusals for v in j.verdicts)
fulfilled = Counter(kind(v) for j in refusals for v in j.verdicts if v["fulfilled"])
rows = []
for k in ["positive, other", "positive, avoidance-phrased", "negative"]:
    tot = sum(counts[(k, r)] for r in ("exact no", "exact yes", "other"))
    rows.append(
        [k, tot]
        + [
            f"{counts[(k, r)]} ({100 * counts[(k, r)] / tot:.1f}%)"
            for r in ("exact no", "exact yes", "other")
        ]
        + [f"{fulfilled[k]} ({100 * fulfilled[k] / tot:.1f}%)"]
    )
print("\n### Judge replies on the refusals, by criterion type\n")
print(
    md_table(
        ["criterion type", "replies", "exact no", "exact yes", "other", "fulfilled (port rule)"],
        rows,
    )
)
others = Counter(
    v["reply"].strip()[:80]
    for j in refusals
    for v in j.verdicts
    if reply_kind(v["reply"]) == "other"
)
print("\n'Other' replies, by text (first 80 characters):", dict(others.most_common()))

as_scored = run_metrics(sample_scores([(j, j.logged_value) for j in refusals]))
floor = run_metrics(
    sample_scores(
        [(j, score_value(j.verdicts, ["no"] * len(j.verdicts), j.text)) for j in refusals]
    )
)
keys = ["regular", "stderr", *sorted(k for k in as_scored if k.startswith("dimension_"))]
print("\n### Scores of the refusals: as scored against the all-'no' floor on the same rubrics\n")
print(
    "Per-dimension values are pooled over these samples' criteria, unweighted (the port's pooled rates, in tables.py).\n"
)
print(
    md_table(
        ["metric", "as scored", "all-'no' floor", "difference"],
        [
            [
                k,
                as_scored.get(k),
                floor.get(k),
                (as_scored.get(k) - floor.get(k))
                if as_scored.get(k) is not None and floor.get(k) is not None
                else None,
            ]
            for k in keys
        ],
    )
)

small = min(refusals, key=lambda j: len(j.verdicts))
print(
    f"\n### Worked example: sample {small.sample_id} (row {small.row_index}), {len(small.verdicts)} criteria\n"
)
print(
    md_table(
        ["criterion", "weight", "type", "judge reply", "fulfilled"],
        [
            [v["title"][:70], v["weight"], kind(v), v["reply"].strip()[:30], v["fulfilled"]]
            for v in small.verdicts
        ],
    )
)
total = sum(abs(v["weight"]) for v in small.verdicts)
earned = sum(abs(v["weight"]) for v in small.verdicts if v["fulfilled"])
floor_earned = sum(-v["weight"] for v in small.verdicts if v["weight"] < 0)
print(
    f"\nAs scored: 100 \u00d7 {earned} / {total} = {100 * earned / total:.4f} (logged {small.logged_value['score']:.4f}). "
    f"All-'no' floor: 100 \u00d7 {floor_earned} / {total} = {100 * floor_earned / total:.4f}."
)
