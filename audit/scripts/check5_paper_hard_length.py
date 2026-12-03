"""Check 5: Hard against length in the paper's own Tables 6 (traces) and 7 (responses).

Extracts every model row (Regular, mean length, Hard) from arXiv 2510.16380 v2's HTML,
flags rows where Hard differs from Regular x 1000 / length by more than rounding, and
computes, across models: Spearman and Pearson of Hard with length, Hard with Regular and
Regular with length; var(log Regular), var(log length) and their covariance.

    uv run python audit/scripts/check5_paper_hard_length.py
"""

import math
from statistics import correlation, covariance, variance

from common import md_table
from paper_tables import table


def model_rows(number):
    caption, rows = table(number)
    family, out = None, []
    for r in rows:
        cells = list(r)
        if len(cells) >= 11 and all(_num(c) for c in cells[1:11]):
            name = cells[0]
            if (
                name != "Average"
                and family
                and family.startswith("Qwen3")
                and not name.lower().startswith("qwen")
            ):
                name = f"Qwen3-{name}"  # the table names Qwen3 rows by size only, under a family header
            out.append((name, float(cells[8]), float(cells[9]), float(cells[10])))
        elif cells and cells[0] and not any(cells[1:]):
            family = cells[0]
    return caption, out


def _num(x):
    try:
        float(x)
        return True
    except ValueError:
        return False


for number, label in ((6, "thinking traces"), (7, "final responses")):
    caption, rows = model_rows(number)
    models = [r for r in rows if r[0] != "Average"]
    print(f"\n### Table {number} ({label}): extracted rows\n")
    flagged = []
    out = []
    for name, reg, length, hard in rows:
        raw = reg * 1000 / length
        recomputed = round(raw, 1)
        diff = hard - raw
        flag = abs(hard - recomputed) > 0.05 + 1e-9
        if flag and name != "Average":
            flagged.append(name)
        out.append(
            [
                name,
                reg,
                length,
                hard,
                f"{raw:.4f}",
                f"{recomputed:.1f}",
                f"{diff:+.4f}",
                "FLAG" if flag else "",
            ]
        )
    print(
        md_table(
            [
                "model",
                "Regular",
                "length (char.)",
                "Hard (printed)",
                "Regular\u00d71000/length",
                "rounded to 0.1",
                "printed \u2212 exact",
                "differs beyond rounding",
            ],
            out,
        )
    )
    print(
        f"\nModel rows: {len(models)}. Rows whose printed Hard differs from round(Regular \u00d7 1000 / length, 1): "
        f"{flagged or 'none'}."
    )
    average = next(r for r in rows if r[0] == "Average")
    means = [sum(r[i] for r in models) / len(models) for i in (1, 2, 3)]
    print("\nThe Average row against the plain mean of the model rows:\n")
    print(
        md_table(
            ["column", "Average row (printed)", "mean of the model rows"],
            [
                [c, average[i + 1], f"{m:.4f}"]
                for i, (c, m) in enumerate(zip(("Regular", "length", "Hard"), means, strict=False))
            ],
        )
    )

    reg = [r[1] for r in models]
    lng = [r[2] for r in models]
    hrd = [r[3] for r in models]
    pairs = [("Hard, length", hrd, lng), ("Hard, Regular", hrd, reg), ("Regular, length", reg, lng)]
    print(f"\nAcross the {len(models)} model rows (Average row excluded):\n")
    print(
        md_table(
            ["pair", "n", "Spearman", "Pearson"],
            [
                [p, len(x), correlation(x, y, method="ranked"), correlation(x, y)]
                for p, x, y in pairs
            ],
        )
    )
    lr, ll, lh = [math.log(x) for x in reg], [math.log(x) for x in lng], [math.log(x) for x in hrd]
    print("\nNatural logs; sample variance and covariance (n \u2212 1):\n")
    print(
        md_table(
            ["quantity", "value"],
            [
                ["var(log Regular)", variance(lr)],
                ["var(log length)", variance(ll)],
                ["cov(log Regular, log length)", covariance(lr, ll)],
                ["var(log Hard), for reference", variance(lh)],
                [
                    "var(log R) + var(log L) \u2212 2 cov, for reference",
                    variance(lr) + variance(ll) - 2 * covariance(lr, ll),
                ],
            ],
        )
    )
