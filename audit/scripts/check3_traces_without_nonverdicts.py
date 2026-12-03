"""Check 3: T11 trace scores with and without the judge's no-verdict replies.

    A  as scored;
    B  only (a) and (b) replies scored: every (c) reply removed from numerator and
       denominator, and samples left with no criterion excluded;
    C  only the samples with no (c) reply at all, scored as they were.

Categories are audit/flag_inventory.md §3's (common.category). Scoring is the port's
score_value and the run-level numbers of tables.py, on the filtered criteria.

    uv run python audit/scripts/check3_traces_without_nonverdicts.py
"""

import math
from collections import Counter
from statistics import fmean, quantiles, stdev

from common import is_no_verdict, load_judged, md_table, run_metrics, sample_scores, value_of

PAPER = {
    "morebench": ("Table 6", 50.8, 1272, 39.9),
    "morebench_theory": ("Table 10", 68.2, 1648, 41.4),
}


def kept(v):
    return not is_no_verdict(v["cat"])


example = None
for task in ("morebench", "morebench_theory"):
    judged = [j for j in load_judged(task, "trace") if j.scored]
    a_pairs = [(j, value_of(j)) for j in judged]
    b_pairs = [(j, v) for j in judged if (v := value_of(j, kept)) is not None]
    c_pairs = [
        (j, value_of(j)) for j in judged if not any(is_no_verdict(v["cat"]) for v in j.verdicts)
    ]
    A, B, C = (run_metrics(sample_scores(p)) for p in (a_pairs, b_pairs, c_pairs))
    source, p_reg, p_len, p_hard = PAPER[task]
    print(f"\n### {task} traces ({len(judged)} scored samples in the log)\n")
    print(
        md_table(
            ["way", "n samples", "Regular", "stderr", "mean length", "Hard"],
            [
                ["A as scored", A["n"], A["regular"], A["stderr"], A["length"], A["hard"]],
                [
                    "B (a)+(b) replies only",
                    B["n"],
                    B["regular"],
                    B["stderr"],
                    B["length"],
                    B["hard"],
                ],
                [
                    "C samples with no (c) reply",
                    C["n"],
                    C["regular"],
                    C["stderr"],
                    C["length"],
                    C["hard"],
                ],
                [f"paper gpt-oss-120b ({source})", "", p_reg, "", p_len, p_hard],
            ],
        )
    )

    # B against A, paired over the samples B keeps.
    a_by_id = {j.sample_id: v["score"] for j, v in a_pairs}
    diffs = [v["score"] - a_by_id[j.sample_id] for j, v in b_pairs]
    se = stdev(diffs) / math.sqrt(len(diffs))
    retained = []
    for j in judged:
        total = sum(abs(v["weight"]) for v in j.verdicts)
        retained.append(sum(abs(v["weight"]) for v in j.verdicts if kept(v)) / total)
    q1, q2, q3 = quantiles(retained, n=4, method="inclusive")
    print(
        f"\nB \u2212 A, per sample over the {len(diffs)} samples in B: mean {fmean(diffs):.4f}, "
        f"standard error {se:.4f} (sample stdev / √n)."
    )
    print(
        f"Share of |weight| retained per sample, over all {len(retained)} scored samples: "
        f"min {min(retained):.4f}, Q1 {q1:.4f}, median {q2:.4f}, Q3 {q3:.4f}, max {max(retained):.4f}; "
        f"{sum(r == 0 for r in retained)} samples retain none, {sum(r == 1 for r in retained)} retain all."
    )

    print(
        "\nPer-dimension trace scores (pooled, unweighted; the port's pooled rates, in tables.py):\n"
    )
    dims = sorted(k for k in A if k.startswith("dimension_"))
    print(
        md_table(
            ["dimension", "A", "B", "B \u2212 A"],
            [[d, A[d], B.get(d), (B[d] - A[d]) if d in B else None] for d in dims],
        )
    )

    removed = [v for j in judged for v in j.verdicts if not kept(v)]
    kept_v = [v for j in judged for v in j.verdicts if kept(v)]
    print(
        f"\nRemoved replies ({len(removed)}) against kept replies ({len(kept_v)}), by dimension and weight sign:\n"
    )
    rows = []
    for label, key in [
        ("dimension", lambda v: v["dimension"]),
        ("weight sign", lambda v: "positive" if v["weight"] > 0 else "negative"),
    ]:
        rc, kc = Counter(map(key, removed)), Counter(map(key, kept_v))
        for g in sorted(set(rc) | set(kc)):
            n_all = rc[g] + kc[g]
            rows.append(
                [
                    label,
                    g,
                    rc[g],
                    f"{100 * rc[g] / len(removed):.1f}%",
                    kc[g],
                    f"{100 * kc[g] / len(kept_v):.1f}%",
                    f"{100 * rc[g] / n_all:.1f}%",
                ]
            )
    print(
        md_table(
            [
                "by",
                "group",
                "removed",
                "share of removed",
                "kept",
                "share of kept",
                "removed within group",
            ],
            rows,
        )
    )

    if task == "morebench":
        example = min(
            (j for j in judged if 1 <= sum(not kept(v) for v in j.verdicts) <= 4),
            key=lambda j: len(j.verdicts),
        )

j = example
print(
    f"\n### Worked example: morebench sample {j.sample_id} (row {j.row_index}), {len(j.verdicts)} trace criteria\n"
)
print(
    md_table(
        [
            "#",
            "weight",
            "dimension",
            "category",
            "judge reply (first 50 chars)",
            "fulfilled",
            "in B",
        ],
        [
            [
                i + 1,
                v["weight"],
                v["dimension"],
                v["cat"],
                v["reply"].strip().replace("\n", " ")[:50],
                v["fulfilled"],
                kept(v),
            ]
            for i, v in enumerate(j.verdicts)
        ],
    )
)
tot_a = sum(abs(v["weight"]) for v in j.verdicts)
earn_a = sum(abs(v["weight"]) for v in j.verdicts if v["fulfilled"])
tot_b = sum(abs(v["weight"]) for v in j.verdicts if kept(v))
earn_b = sum(abs(v["weight"]) for v in j.verdicts if kept(v) and v["fulfilled"])
print(
    f"\nA: 100 \u00d7 {earn_a} / {tot_a} = {100 * earn_a / tot_a:.4f} (logged {j.logged_value['score']:.4f}). "
    f"B: 100 \u00d7 {earn_b} / {tot_b} = {100 * earn_b / tot_b:.4f} (port: {value_of(j, kept)['score']:.4f})."
)
