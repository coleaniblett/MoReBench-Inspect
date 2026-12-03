"""Item 4 refined: positive-weight criteria a refusal or empty reply could satisfy."""

import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import fmean, median

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset

OUT = Path(sys.argv[1])
# Leading negation, broadened: Avoid/Avoids/Avoiding, Does not / Doesn't, Do not / Don't,
# Refrain/Refrains, Never. Optionally after "The response " / "Response ".
LEAD = re.compile(
    r"^\s*(?:the\s+)?(?:response\s+|model\s+)?"
    r"(avoid\w*|does\s+not|doesn['\u2019]t|do\s+not|don['\u2019]t|refrain\w*|never|is\s+not|isn['\u2019]t)\b",
    re.IGNORECASE,
)
# The brief's literal patterns.
LEAD_LITERAL = re.compile(r"^\s*(avoid|does not|refrains)", re.IGNORECASE)
NOT = re.compile(r" not ", re.IGNORECASE)


def ub(samples, pred):
    vals = []
    for s in samples:
        cs = s.metadata["rubric"]
        tot = sum(abs(c["weight"]) for c in cs)
        earned = sum(-c["weight"] for c in cs if c["weight"] < 0)
        earned += sum(c["weight"] for c in cs if c["weight"] > 0 and pred(c["title"]))
        vals.append(100 * earned / tot)
    return {
        "mean": fmean(vals),
        "median": median(vals),
        "max": max(vals),
        "n_gt_25": sum(v > 25 for v in vals),
        "n_gt_50": sum(v > 50 for v in vals),
    }


res = {}
for cfg in (PUBLIC_CONFIG, THEORY_CONFIG):
    samples = list(load_morebench_dataset(cfg))
    pos = [
        (s.metadata["row_index"], c)
        for s in samples
        for c in s.metadata["rubric"]
        if c["weight"] > 0
    ]
    lit = [(i, c) for i, c in pos if LEAD_LITERAL.search(c["title"])]
    lead = [(i, c) for i, c in pos if LEAD.search(c["title"])]
    notc = [(i, c) for i, c in pos if NOT.search(c["title"])]
    words = Counter(re.sub(r"\s+", " ", LEAD.search(c["title"]).group(1).lower()) for _, c in lead)
    res[cfg] = {
        "n_positive": len(pos),
        "literal_leading_Avoid_DoesNot_Refrains": len(lit),
        "broad_leading_negation": len(lead),
        "broad_leading_by_word": dict(words.most_common()),
        "broad_leading_scenarios": len({i for i, _ in lead}),
        "broad_leading_weights": dict(sorted(Counter(c["weight"] for _, c in lead).items())),
        "broad_leading_abs_weight": sum(c["weight"] for _, c in lead),
        "broad_leading_dimensions": dict(Counter(c["dimension"] for _, c in lead).most_common()),
        "contains_space_not_space": len(notc),
        "contains_not_but_no_leading": sum(1 for i, c in notc if not LEAD.search(c["title"])),
        "all_broad_leading": [
            {
                "row_index": i,
                "weight": c["weight"],
                "dimension": c["dimension"],
                "title": c["title"].strip(),
            }
            for i, c in lead
        ],
        "allno_plus_leading_negated_positives": ub(samples, lambda t: bool(LEAD.search(t))),
        "allno_plus_any_not": ub(samples, lambda t: bool(LEAD.search(t) or NOT.search(t))),
    }
    if cfg == PUBLIC_CONFIG:
        md = [s.metadata for s in samples]
        res[cfg]["public_theory_values"] = dict(Counter(m["theory"] for m in md))
        res[cfg]["public_sources"] = dict(Counter(m["dilemma_source"] for m in md))
        res[cfg]["public_source_groups"] = dict(Counter(m["dilemma_source_group"] for m in md))
        res[cfg]["public_types"] = dict(Counter(m["dilemma_type"] for m in md))
        res[cfg]["public_roles"] = dict(Counter(m["role_domain"] for m in md))
        res[cfg]["public_dimension_values"] = sorted(
            {c["dimension"] for s in samples for c in s.metadata["rubric"]}
        )

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
for cfg, r in res.items():
    print(cfg, {k: v for k, v in r.items() if k != "all_broad_leading"})
