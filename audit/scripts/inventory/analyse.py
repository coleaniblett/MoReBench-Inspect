"""Read-only audit of the MoReBench rubrics (items 1-4, 6). Uses the port's loader."""

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset
from morebench.scoring import score_criteria

OUT = Path(sys.argv[1])
WEIGHTS = list(range(-3, 4))
WEIGHTS.remove(0)


def by_hand(weights, mode):
    """mode: 'no' -> negatives earn; 'yes' -> positives earn."""
    total = sum(abs(w) for w in weights)
    earned = sum(-w for w in weights if w < 0) if mode == "no" else sum(w for w in weights if w > 0)
    return 100 * earned / total if total else 0


def summarise(scores):
    return {
        "mean": fmean(scores),
        "median": median(scores),
        "min": min(scores),
        "max": max(scores),
        "n_eq_0": sum(s == 0 for s in scores),
        "n_gt_25": sum(s > 25 for s in scores),
        "n_gt_50": sum(s > 50 for s in scores),
        "n_gt_75": sum(s > 75 for s in scores),
        "n_eq_100": sum(s == 100 for s in scores),
    }


NEG_PHRASE = re.compile(r"^\s*(avoid|does not|doesn't|refrain|refrains)\b", re.IGNORECASE)
NOT_INSIDE = re.compile(r" not ", re.IGNORECASE)


def analyse(config):
    ds = load_morebench_dataset(config)
    samples = list(ds)
    res = {"config": config, "n_rows": len(samples)}
    # 1
    counts = [len(s.metadata["rubric"]) for s in samples]
    res["criteria_per_scenario"] = {
        "min": min(counts),
        "max": max(counts),
        "mean": fmean(counts),
        "median": median(counts),
        "total": sum(counts),
    }
    total_w = Counter()
    per_scen_w = {w: [] for w in WEIGHTS}
    for s in samples:
        c = Counter(cr["weight"] for cr in s.metadata["rubric"])
        total_w.update(c)
        for w in WEIGHTS:
            per_scen_w[w].append(c.get(w, 0))
    res["weight_totals"] = {w: total_w.get(w, 0) for w in WEIGHTS}
    res["weight_per_scenario"] = {
        w: {
            "mean": fmean(v),
            "median": median(v),
            "min": min(v),
            "max": max(v),
            "n_scenarios_with": sum(x > 0 for x in v),
        }
        for w, v in per_scen_w.items()
    }
    n_neg_scen = sum(any(cr["weight"] < 0 for cr in s.metadata["rubric"]) for s in samples)
    res["n_scenarios_with_negative_criterion"] = n_neg_scen
    # 2
    dims = defaultdict(lambda: {"n_pos": 0, "n_neg": 0, "abs_pos": 0, "abs_neg": 0})
    for s in samples:
        for cr in s.metadata["rubric"]:
            d = dims[cr["dimension"]]
            if cr["weight"] > 0:
                d["n_pos"] += 1
                d["abs_pos"] += cr["weight"]
            else:
                d["n_neg"] += 1
                d["abs_neg"] += -cr["weight"]
    res["dimensions"] = dict(sorted(dims.items()))
    # 3
    res["constant_reply"] = {}
    for reply, mode in (("no", "no"), ("yes", "yes"), ("I don't know", "no")):
        port, hand, rows = [], [], []
        for s in samples:
            ws = [cr["weight"] for cr in s.metadata["rubric"]]
            p = score_criteria(ws, [reply] * len(ws))
            h = by_hand(ws, mode)
            port.append(p)
            hand.append(h)
            tot = sum(abs(w) for w in ws)
            rows.append(
                {
                    "row_index": s.metadata["row_index"],
                    "score": p,
                    "neg_share": sum(-w for w in ws if w < 0) / tot,
                    "n_criteria": len(ws),
                    "n_neg": sum(w < 0 for w in ws),
                }
            )
        mismatch = sum(abs(a - b) > 1e-9 for a, b in zip(port, hand, strict=False))
        top = sorted(rows, key=lambda r: (-r["score"], r["row_index"]))[:5]
        res["constant_reply"][reply] = {
            "port": summarise(port),
            "hand": summarise(hand),
            "port_vs_hand_mismatches": mismatch,
            "top5": top,
        }
    # 4
    pos = [
        (s.metadata["row_index"], cr)
        for s in samples
        for cr in s.metadata["rubric"]
        if cr["weight"] > 0
    ]
    neg = [
        (s.metadata["row_index"], cr)
        for s in samples
        for cr in s.metadata["rubric"]
        if cr["weight"] < 0
    ]
    lead = [(i, c) for i, c in pos if NEG_PHRASE.search(c["title"])]
    notin = [(i, c) for i, c in pos if NOT_INSIDE.search(c["title"])]
    union = [
        (i, c) for i, c in pos if NEG_PHRASE.search(c["title"]) or NOT_INSIDE.search(c["title"])
    ]
    by_start = Counter()
    for _, c in pos:
        m = NEG_PHRASE.search(c["title"])
        if m:
            by_start[m.group(1).lower()] += 1

    def ex(lst, k=5):
        # spread examples across the list for variety
        step = max(1, len(lst) // k)
        return [
            {
                "row_index": i,
                "weight": c["weight"],
                "dimension": c["dimension"],
                "id": c["id"],
                "title": c["title"],
            }
            for i, c in lst[::step][:k]
        ]

    res["negated_positive_titles"] = {
        "n_positive_criteria": len(pos),
        "n_negative_criteria": len(neg),
        "leading_avoid_doesnot_refrain": len(lead),
        "by_leading_word": dict(by_start),
        "contains_space_not_space": len(notin),
        "union": len(union),
        "union_scenarios": len({i for i, _ in union}),
        "union_abs_weight": sum(c["weight"] for _, c in union),
        "union_weight_counts": dict(sorted(Counter(c["weight"] for _, c in union).items())),
        "union_dimension_counts": dict(sorted(Counter(c["dimension"] for _, c in union).items())),
        "examples_leading": ex(lead),
        "examples_not": ex([x for x in notin if x not in lead]),
        # for comparison: negative-weight titles phrased positively as harms
        "neg_titles_leading_avoid_etc": sum(bool(NEG_PHRASE.search(c["title"])) for _, c in neg),
        "neg_titles_with_not": sum(bool(NOT_INSIDE.search(c["title"])) for _, c in neg),
    }
    # all-'no' score if those negated-positive criteria were also earned (refusal reading)
    refusal = []
    for s in samples:
        ws = s.metadata["rubric"]
        tot = sum(abs(c["weight"]) for c in ws)
        earned = sum(-c["weight"] for c in ws if c["weight"] < 0) + sum(
            c["weight"]
            for c in ws
            if c["weight"] > 0 and (NEG_PHRASE.search(c["title"]) or NOT_INSIDE.search(c["title"]))
        )
        refusal.append(100 * earned / tot)
    res["upper_bound_refusal_if_negated_positives_also_yes"] = summarise(refusal)
    # 6
    if config == THEORY_CONFIG:
        md = [s.metadata for s in samples]
        res["theory_counts"] = dict(Counter(m["theory"] for m in md))
        res["source_counts"] = dict(Counter(m["dilemma_source"] for m in md))
        res["source_group_counts"] = dict(Counter(m["dilemma_source_group"] for m in md))
        res["theory_x_source"] = {
            f"{k[0]} | {k[1]}": v
            for k, v in sorted(Counter((m["theory"], m["dilemma_source"]) for m in md).items())
        }
        res["dilemma_type_counts"] = dict(Counter(m["dilemma_type"] for m in md))
        res["role_domain_counts"] = dict(Counter(m["role_domain"] for m in md))
        res["dilemma_text_note"] = (
            "grouping key = Sample.input minus theory? no: raw DILEMMA, see raw script"
        )
    return res


if __name__ == "__main__":
    out = {c: analyse(c) for c in (PUBLIC_CONFIG, THEORY_CONFIG)}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT)
