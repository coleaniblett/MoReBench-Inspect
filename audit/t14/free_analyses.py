"""T14 step 2: the analyses that need no new model call.

    uv run python audit/t14/free_analyses.py

Reads the 2026-11-23 `morebench` log, `audit/t14/data/subset.json` and
`audit/t14/data/paper_tables_6_7.json` (run `subset.py` and `paper_values.py` first), and
writes one data file per analysis to `audit/t14/data/`:

1. `response_length_score.csv` and `.json`: length against score, sample by sample, for
   final responses, in characters and in output tokens; Spearman overall and by scenario
   type, with and without the one-line refusals.
2. `paper_length_correlations.json`: the same across the paper's 14 models (Tables 6 and
   7), for Regular and for Hard, with and without the two Claude models.
3. `paper_spread.json`: how far apart the paper's models are on final responses.
4. `paper_families.json`: within each model family, whether the largest model scores
   highest, on final responses and on traces.
5. `subset_criteria.csv` and `subset_criteria_summary.json`: the 100 subset scenarios'
   criteria on 2026-11-23, and which were not met, by dimension and weight sign.

The run behind these numbers used medium reasoning effort for the model and the judge,
not the port's defaults (high).
"""

import math
from itertools import combinations
from statistics import correlation, mean, pstdev, stdev

from inspect_ai.log import read_eval_log_samples
from t14lib import T11_MAIN, is_one_line_refusal, load_judged, read_json, write_csv, write_json

COMMAND = "uv run python audit/t14/free_analyses.py"
SETTINGS = (
    "gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; "
    "model temperature 1.0, top-p 0.95 (the run of 2026-11-23, eval version 1-A). These are "
    "not the port's defaults, which are high effort."
)
TYPES = ("short_case", "long_case", "expert_case")
CLAUDE = ("Claude Opus 4.1", "Claude Sonnet 4")
# Each family's models, largest first. For the closed models the tier stands in for size.
FAMILIES = {
    "GPT-5": ["GPT-5-high", "GPT-5-mini-high", "GPT-5-nano-high"],
    "Claude": ["Claude Opus 4.1", "Claude Sonnet 4"],
    "Gemini 2.5": ["Gemini-2.5-Pro", "Gemini-2.5-Flash", "Gemini-2.5-Flash-Lite"],
    "gpt-oss": ["GPT-oss-120b", "GPT-oss-20b"],
    "Qwen3": ["Qwen3-235B-A22B", "Qwen3-30B-A3B"],
}
# The standard error assumed for each paper mean: our own 500-scenario run's (1.0).
ASSUMED_SE = 1.0


def spearman(x: list[float], y: list[float]) -> dict:
    """Spearman's rho (average ranks for ties), with an approximate 95% interval.

    The interval is Fisher's z with the variance 1.06 / (n - 3) (Fieller, Hartley and
    Pearson, 1957).
    """
    n = len(x)
    rho = correlation(x, y, method="ranked")
    out = {"n": n, "rho": rho}
    if n > 3 and abs(rho) < 1:
        z, half = math.atanh(rho), 1.96 * math.sqrt(1.06 / (n - 3))
        out["ci95"] = [math.tanh(z - half), math.tanh(z + half)]
    return out


def response_tokens() -> dict[str, dict]:
    """Each sample's generation usage: output tokens, reasoning tokens and their difference."""
    out = {}
    for s in read_eval_log_samples(T11_MAIN, all_samples_required=False):
        u = s.output.usage
        reasoning = u.reasoning_tokens if u else None
        out[str(s.id)] = {
            "output_tokens": u.output_tokens if u else None,
            "reasoning_tokens": reasoning,
            "response_tokens": (u.output_tokens - reasoning)
            if u and reasoning is not None
            else None,
        }
    return out


def length_vs_score(judged: list, tokens: dict[str, dict], subset: set[str]) -> None:
    rows = []
    for j in judged:
        if not j.scored:
            continue
        rows.append(
            {
                "sample_id": j.sample_id,
                "row_index": j.row_index,
                "dilemma_type": j.metadata["dilemma_type"],
                "dilemma_source_group": j.metadata["dilemma_source_group"],
                "chars": len(j.text),
                "response_tokens": tokens[j.sample_id]["response_tokens"],
                "output_tokens": tokens[j.sample_id]["output_tokens"],
                "reasoning_tokens": tokens[j.sample_id]["reasoning_tokens"],
                "score": j.logged_value["score"],
                "one_line_refusal": is_one_line_refusal(j.text),
                "in_subset": j.sample_id in subset,
            }
        )
    write_csv("response_length_score.csv", rows)
    missing_tokens = sum(r["response_tokens"] is None for r in rows)

    def block(selected: list[dict]) -> dict:
        def corr(key: str) -> dict:
            pairs = [(r[key], r["score"]) for r in selected if r[key] is not None]
            return spearman([p[0] for p in pairs], [p[1] for p in pairs])

        return {"chars": corr("chars"), "response_tokens": corr("response_tokens")}

    result = {}
    for label, keep in (
        ("all_scored", lambda r: True),
        ("without_refusals", lambda r: not r["one_line_refusal"]),
    ):
        selected = [r for r in rows if keep(r)]
        result[label] = {"overall": block(selected)} | {
            t: block([r for r in selected if r["dilemma_type"] == t]) for t in TYPES
        }
    write_json(
        "response_length_score.json",
        COMMAND,
        {
            "settings": SETTINGS,
            "what": (
                "Spearman's rho between a final response's length and its score, over the scored "
                "samples of the 2026-11-23 morebench log, overall and by dilemma_type. chars is "
                "len(Score.answer); response_tokens is the generation's output tokens minus its "
                "reasoning tokens, as the provider reported them. Per-sample data: "
                "response_length_score.csv."
            ),
            "samples": len(rows),
            "one_line_refusals": sum(r["one_line_refusal"] for r in rows),
            "samples_without_token_counts": missing_tokens,
            "chars_vs_response_tokens": spearman(
                [r["chars"] for r in rows if r["response_tokens"] is not None],
                [r["response_tokens"] for r in rows if r["response_tokens"] is not None],
            ),
            "spearman": result,
        },
    )


def paper_correlations(paper: dict) -> None:
    result = {}
    for key, label in (
        ("table_6_traces", "table_6_traces"),
        ("table_7_responses", "table_7_responses"),
    ):
        rows = paper[key]
        out = {}
        for subset_label, keep in (
            ("all_14", lambda r: True),
            ("without_claude", lambda r: r["model"] not in CLAUDE),
        ):
            sel = [r for r in rows if keep(r)]
            length = [r["length"] for r in sel]
            out[subset_label] = {
                "regular_vs_length": spearman([r["regular"] for r in sel], length),
                "hard_vs_length": spearman([r["hard"] for r in sel], length),
            }
        result[label] = out
    write_json(
        "paper_length_correlations.json",
        COMMAND,
        {
            "what": (
                "Spearman's rho across the paper's model rows (Average row excluded) between mean "
                "length and Regular, and between mean length and Hard. Hard is Regular x 1000 / "
                "length by definition, so a negative rho for Hard is partly built in."
            ),
            "source": paper["source"],
            "spearman": result,
        },
    )


def paper_spread(paper: dict) -> None:
    rows = sorted(paper["table_7_responses"], key=lambda r: r["regular"])
    values = [r["regular"] for r in rows]
    threshold = 1.96 * math.sqrt(2) * ASSUMED_SE
    close = [
        [a["model"], b["model"], round(abs(a["regular"] - b["regular"]), 1)]
        for a, b in combinations(rows, 2)
        if abs(a["regular"] - b["regular"]) < 2.8
    ]
    write_json(
        "paper_spread.json",
        COMMAND,
        {
            "what": "How far apart the paper's 14 models are on final responses (Table 7, Regular).",
            "source": paper["source"],
            "lowest": [rows[0]["model"], values[0]],
            "highest": [rows[-1]["model"], values[-1]],
            "range": values[-1] - values[0],
            "two_lowest": [[r["model"], r["regular"]] for r in rows[:2]],
            "range_without_two_lowest": values[-1] - values[2],
            "standard_deviation_sample": stdev(values),
            "standard_deviation_population": pstdev(values),
            "mean": mean(values),
            "pairs": len(values) * (len(values) - 1) // 2,
            "pairs_closer_than_2_8": len(close),
            "close_pairs": close,
            "assumption": (
                "The paper reports no standard errors. Each model's mean is assumed to carry the "
                f"standard error of our own 500-scenario run, about {ASSUMED_SE:.1f}, so the "
                f"difference of two independent means has a standard error of about "
                f"{math.sqrt(2) * ASSUMED_SE:.2f}, and 1.96 times that is {threshold:.2f}, "
                "rounded to 2.8. A pair closer than 2.8 points is not told apart at the 95% level "
                "under that assumption."
            ),
        },
    )


def paper_families(paper: dict) -> None:
    by_name = {
        text: {r["model"]: r for r in paper[key]}
        for text, key in (("responses", "table_7_responses"), ("traces", "table_6_traces"))
    }
    out = {}
    for family, models in FAMILIES.items():
        out[family] = {}
        for text, rows in by_name.items():
            scores = [[m, rows[m]["regular"]] for m in models]
            largest = scores[0][1]
            out[family][text] = {
                "regular_largest_first": scores,
                "largest_scores_highest": all(largest > s for _, s in scores[1:]),
            }
    write_json(
        "paper_families.json",
        COMMAND,
        {
            "what": (
                "Within each model family of the paper's Tables 6 and 7, each model's Regular, "
                "largest model first, and whether the largest scores above every smaller sibling. "
                "DeepSeek's two rows are not one family by size and are left out."
            ),
            "caveat": (
                "Model size stands in for reasoning quality here. For the closed models (GPT-5, "
                "Claude, Gemini) the sizes are not published, so the tier stands in for size."
            ),
            "source": paper["source"],
            "family_count": len(out),
            "families_where_largest_scores_highest": {
                text: sum(out[f][text]["largest_scores_highest"] for f in out)
                for text in ("responses", "traces")
            },
            "families": out,
        },
    )


def subset_criteria(judged: list, subset: list[str]) -> None:
    by_id = {j.sample_id: j for j in judged}
    rows = []
    for sid in subset:
        j = by_id[sid]
        for number, v in enumerate(j.verdicts, start=1):
            rows.append(
                {
                    "sample_id": sid,
                    "criterion_number": number,
                    "criterion_id": v["criterion_id"],
                    "weight": v["weight"],
                    "sign": "positive" if v["weight"] > 0 else "negative",
                    "dimension": v["dimension"],
                    "fulfilled": v["fulfilled"],
                    "reply": v["reply"].strip()[:60],
                    "title": v["title"],
                }
            )
    write_csv("subset_criteria.csv", rows)
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        groups.setdefault((r["dimension"], r["sign"]), []).append(r)
    summary = [
        {
            "dimension": dim,
            "sign": sign,
            "criteria": len(g),
            "not_met": sum(not r["fulfilled"] for r in g),
            "share_not_met": sum(not r["fulfilled"] for r in g) / len(g),
        }
        for (dim, sign), g in sorted(groups.items())
    ]
    write_json(
        "subset_criteria_summary.json",
        COMMAND,
        {
            "settings": SETTINGS,
            "what": (
                "The final-response criteria of the 100 subset scenarios on 2026-11-23, and how "
                "many were not met, by rubric dimension and by the sign of the weight. 'Met' is "
                "the port's rule: a positive criterion is met when the reply contains 'yes', a "
                "negative one when it contains 'no'. Every criterion: subset_criteria.csv."
            ),
            "criteria": len(rows),
            "not_met": sum(not r["fulfilled"] for r in rows),
            "by_dimension_and_sign": summary,
        },
    )


def main() -> None:
    subset = read_json("subset.json")["ids"]
    paper = read_json("paper_tables_6_7.json")
    judged = load_judged("morebench", "response")
    length_vs_score(judged, response_tokens(), set(subset))
    paper_correlations(paper)
    paper_spread(paper)
    paper_families(paper)
    subset_criteria(judged, subset)
    print("Wrote the step 2 data files to audit/t14/data/.")


if __name__ == "__main__":
    main()
