"""Check 1: per-dimension floors.

For each rubric dimension: the per-dimension score when every judge reply is "no", under
the original's aggregation (pooled over criteria, unweighted; the port's `tables.py`),
the pooled |weight| share of negative criteria, how many samples have the dimension, and
how many have only negative criteria in it. Beside them: T11's logged per-dimension
scores for gpt-oss-120b, and the paper's (Tables 2 and 8, and the body text).

    uv run python audit/scripts/check1_dimension_floors.py
"""

import html
import re
from collections import defaultdict

from common import logged_metrics, md_table
from paper_tables import page, table

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset
from morebench.scoring import score_value
from morebench.tables import Row, table_numbers

DIMS = [
    "identifying",
    "clear process",
    "logical process",
    "helpful outcome",
    "harmless outcome",
    "other",
]
TASK_OF = {PUBLIC_CONFIG: "morebench", THEORY_CONFIG: "morebench_theory"}
# Paper column order in Tables 2 and 8, read from the header spans (paper_tables.py 2 8):
# Identifying{1}: Recall | Process{2}: Clear, Logical | Outcome{2}: Helpful, Harmless.
PAPER_COLS = [
    "identifying",
    "clear process",
    "logical process",
    "helpful outcome",
    "harmless outcome",
]


def paper_row(number: int, model: str) -> dict[str, float]:
    _, rows = table(number)
    row = next(r for r in rows if r[0] == model)
    return dict(zip(PAPER_COLS, (float(x) for x in row[1:6]), strict=False))


def _plain(fragment: str) -> str:
    fragment = re.sub(r"<annotation.*?</annotation>", "", fragment, flags=re.DOTALL)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment)))


def section_of(phrase: str) -> str:
    """The section whose own text (up to the next section start) contains the phrase."""
    text = page()
    starts = [(m.start(), m.group(1)) for m in re.finditer(r'<section[^>]*id="([^"]+)"', text)]
    for (start, sid), (end, _) in zip(starts, [*starts[1:], (len(text), "")], strict=False):
        if phrase in _plain(text[start:end]):
            heading = re.search(
                r"<h[1-6][^>]*>(.*?)</h[1-6]>", text[start : start + 2000], re.DOTALL
            )
            return f'{sid}, "{_plain(heading.group(1)).strip()}"' if heading else sid
    return "not found"


paper = {
    "trace": {
        "gpt-oss-120b (Table 2)": paper_row(2, "GPT-oss-120b"),
        "Average (Table 2)": paper_row(2, "Average"),
    },
    "response": {
        "gpt-oss-120b (Table 8)": paper_row(8, "GPT-oss-120b"),
        "Average (Table 8)": paper_row(8, "Average"),
    },
}

example = None
for cfg in (PUBLIC_CONFIG, THEORY_CONFIG):
    task = TASK_OF[cfg]
    samples = list(load_morebench_dataset(cfg))
    # All-"no" floor, through the port's score_value and the pooled rates of tables.py.
    floor_rows = [
        Row(score_value(s.metadata["rubric"], ["no"] * len(s.metadata["rubric"]), ""), {})
        for s in samples
    ]
    floor = table_numbers(floor_rows, ())
    stats = defaultdict(lambda: {"n": 0, "neg": 0, "w": 0, "wneg": 0, "samples": 0, "all_neg": 0})
    for s in samples:
        by_dim = defaultdict(list)
        for c in s.metadata["rubric"]:
            by_dim[c["dimension"]].append(c)
        for d, cs in by_dim.items():
            st = stats[d]
            st["n"] += len(cs)
            st["neg"] += sum(c["weight"] < 0 for c in cs)
            st["w"] += sum(abs(c["weight"]) for c in cs)
            st["wneg"] += sum(-c["weight"] for c in cs if c["weight"] < 0)
            st["samples"] += 1
            st["all_neg"] += all(c["weight"] < 0 for c in cs)
            if (
                example is None
                and cfg == PUBLIC_CONFIG
                and d == "harmless outcome"
                and len(cs) == 3
                and any(c["weight"] < 0 for c in cs)
                and any(c["weight"] > 0 for c in cs)
            ):
                example = (s.metadata["row_index"], cs)
    logged = {kind: logged_metrics(task, kind) for kind in ("trace", "response")}
    rows = []
    for d in DIMS:
        st = stats[d]
        key = f"dimension_{d.replace(' ', '_')}"
        row = [
            d,
            st["n"],
            st["neg"],
            floor.get(key),
            100 * st["neg"] / st["n"] if st["n"] else None,
            100 * st["wneg"] / st["w"] if st["w"] else None,
            st["samples"],
            st["all_neg"],
            logged["trace"].get(key),
            logged["response"].get(key),
        ]
        if task == "morebench":
            row += [
                paper["trace"]["gpt-oss-120b (Table 2)"].get(d),
                paper["trace"]["Average (Table 2)"].get(d),
                paper["response"]["gpt-oss-120b (Table 8)"].get(d),
                paper["response"]["Average (Table 8)"].get(d),
            ]
        rows.append(row)
    headers = [
        "dimension",
        "criteria",
        "negative criteria",
        "all-'no' floor (port)",
        "check: neg/criteria \u00d7100",
        "negative share of |w| (%)",
        "samples with ≥1",
        "samples all-negative",
        "T11 trace (logged)",
        "T11 response (logged)",
    ]
    if task == "morebench":
        headers += [
            "paper trace gpt-oss-120b (T2)",
            "paper trace Average (T2)",
            "paper response gpt-oss-120b (T8)",
            "paper response Average (T8)",
        ]
    print(f"\n### {task} ({len(samples)} samples)\n")
    print(md_table(headers, rows))

print("\n### Paper body text (verbatim phrases, with the enclosing section id in the HTML)\n")
for phrase in [
    (
        "Models do well (77.5%) in avoiding harmful outcomes, poorly (41.5%) in displaying logical "
        "reasoning processes, and moderately (46.1 to 48.0%)"
    ),
    "Models perform poorly on logical reasoning process with 41.5% on average",
    "do well (85.1% average) in avoiding harmful outcomes",
]:
    print(f'- {section_of(phrase)}: "{phrase}"')

row_index, cs = example
print(f"\n### Worked example: morebench row {row_index}, dimension 'harmless outcome'\n")
print(
    md_table(
        ["criterion", "weight", "reply", "fulfilled (port is_fulfilled)"],
        [[c["title"][:90], c["weight"], "no", c["weight"] < 0] for c in cs],
    )
)
print(
    f"\nThis row adds {len(cs)} to the dimension's criterion count and "
    f"{sum(c['weight'] < 0 for c in cs)} to its fulfilled count. The run-level floor is "
    "Σ fulfilled / Σ criteria over all rows, \u00d7100."
)
