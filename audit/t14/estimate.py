"""T14 step 5: estimate the cost and running time of steps 3, 4 and 6, from the 2026-11-23 logs.

    uv run python audit/t14/estimate.py

Reads every model call in the two 2026-11-23 logs: its role (the model under test or the
judge), which scorer made it, its prompt and output tokens and its working time. From
those it fits how a judge prompt's size grows with the judged text, and how long a call
takes per output token, then applies them to each T14 arm on the 100 subset scenarios.
Writes `audit/t14/data/estimate.json` and prints the arithmetic as markdown.

Prices are OpenRouter's list prices for gpt-oss-120b. OpenRouter picks a provider per
request, and providers charge differently, so the estimate is given at two prices:
today's list price, and the higher list price of 2026-11-23. Cached input is priced as
uncached input, which can only overstate the cost.
"""

import sys
from datetime import datetime
from statistics import fmean

from arms import subset_samples
from inspect_ai.event import ModelEvent, SpanBeginEvent
from inspect_ai.log import read_eval_log, read_eval_log_samples
from t14lib import DATA, LOGS, T11_MAIN, read_json, write_json

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = "uv run python audit/t14/estimate.py"
T11_THEORY = (
    "logs/t11-parity/2026-11-23T19-19-14-00-00_morebench-theory_42Doc5eDim3TaKbg9AZwZ2.eval"
)
# US dollars per million tokens: (input, output).
PRICES = {
    "today (OpenRouter list, 2026-12-02)": (0.03, 0.187),
    "2026-11-23 (OpenRouter list, README)": (0.05, 0.25),
}
CAP = 15.0
CONNECTIONS = 30
LENGTH_ARMS = {f"len{n}": n for n in (100, 200, 400, 800, 1600, 3200)}
MAX_TOKENS = 10500
# The high case: every generated response twice as long as the estimate assumes.
HIGH_LENGTH_FACTOR = 2.0
# Addendum A (`other_traces`): DeepSeek-R1-0528 as the model under test. Its generations
# are priced at its dearest OpenRouter provider on 2026-12-02 (Featherless), and that part
# of the cost is never scaled by the gpt-oss billing rate.
R1_PRICE = (1.00, 2.625)
# Its mean lengths in the paper, in characters: trace (Table 6), final response (Table 7).
R1_PAPER_CHARS = {"trace": 2228, "response": 4218}
# Characters per token of its trace and of its response, from the one-call check of
# 2026-12-02. Used only before its smoke test has run.
R1_CHARS_PER_TOKEN = {"trace": 3.95, "response": 5.93}


def resolve(sample, text: str | None) -> str:
    text = text or ""
    if text.startswith("attachment://"):
        return sample.attachments.get(text.removeprefix("attachment://"), text)
    return text


def scorer_of(spans: dict, span_id: str | None) -> str | None:
    """The name of the scorer span that encloses `span_id`, if any."""
    while span_id in spans:
        if spans[span_id].type == "scorer":
            return spans[span_id].name
        span_id = spans[span_id].parent_id
    return None


def calls(path: str) -> tuple[list[dict], list[dict]]:
    """Every model call of a log, and each sample's judged-text lengths and response words."""
    rows, samples = [], []
    for s in read_eval_log_samples(path, all_samples_required=False):
        spans = {e.id: e for e in s.events if isinstance(e, SpanBeginEvent)}
        texts = {name: resolve(s, score.answer) for name, score in s.scores.items()}
        response = next((t for n, t in texts.items() if n.endswith("model_resp")), "")
        trace = next((t for n, t in texts.items() if n.endswith("thinking_trace")), "")
        samples.append(
            {
                "id": str(s.id),
                "criteria": len(s.metadata["rubric"]),
                "response_chars": len(response),
                "response_words": len(response.split()),
                "trace_chars": len(trace),
            }
        )
        for e in s.events:
            if not isinstance(e, ModelEvent) or e.output.usage is None:
                continue
            u = e.output.usage
            scorer = scorer_of(spans, e.span_id)
            kind = (
                "generation"
                if e.role is None
                else ("trace" if scorer and "thinking" in scorer else "response")
            )
            rows.append(
                {
                    "sample": str(s.id),
                    "kind": kind,
                    "prompt_tokens": u.input_tokens + (u.input_tokens_cache_read or 0),
                    "output_tokens": u.output_tokens,
                    "reasoning_tokens": u.reasoning_tokens or 0,
                    "seconds": e.working_time or 0.0,
                    "judged_chars": len(response)
                    if kind == "response"
                    else len(trace)
                    if kind == "trace"
                    else None,
                }
            )
    return rows, samples


def r1_inputs(gen_prompt: float) -> dict:
    """DeepSeek-R1-0528 per scenario: generation tokens and the two texts' characters.

    From its smoke-test log once there is one, else from the paper's mean lengths. Each
    length, and the output tokens, is never below what the paper's lengths imply.
    """
    paper_out = sum(R1_PAPER_CHARS[k] / R1_CHARS_PER_TOKEN[k] for k in R1_PAPER_CHARS)
    logs = sorted((LOGS / "smoke" / "other_traces").glob("*.eval"))
    if not logs:
        return {
            "source": "paper Tables 6 and 7, at the one-call check's characters per token",
            "prompt_tokens": gen_prompt,
            "output_tokens": paper_out,
            "trace_chars": R1_PAPER_CHARS["trace"],
            "response_chars": R1_PAPER_CHARS["response"],
        }
    prompt, out, trace, response = [], [], [], []
    for s in read_eval_log_samples(str(logs[-1]), all_samples_required=False):
        e = next(e for e in s.events if isinstance(e, ModelEvent) and e.role is None)
        u = e.output.usage
        assert u is not None, s.id
        prompt.append(u.input_tokens + (u.input_tokens_cache_read or 0))
        out.append(u.output_tokens)
        trace.append(len(resolve(s, s.scores["thinking_trace"].answer)))
        response.append(len(resolve(s, s.scores["model_resp"].answer)))
    return {
        "source": f"smoke test ({len(out)} scenarios), never below the paper's lengths",
        "smoke_means": {
            "prompt_tokens": fmean(prompt),
            "output_tokens": fmean(out),
            "trace_chars": fmean(trace),
            "response_chars": fmean(response),
        },
        "prompt_tokens": fmean(prompt),
        "output_tokens": max(fmean(out), paper_out),
        "trace_chars": max(fmean(trace), R1_PAPER_CHARS["trace"]),
        "response_chars": max(fmean(response), R1_PAPER_CHARS["response"]),
    }


def smoke_words() -> dict[str, float]:
    """Mean words of each generating gpt-oss arm's final responses in its smoke-test log."""
    out = {}
    for arm in (*LENGTH_ARMS, "list", "summary", "key"):
        logs = sorted((LOGS / "smoke" / arm).glob("*.eval"))
        if logs:
            out[arm] = fmean(
                len(resolve(s, s.scores["model_resp"].answer).split())
                for s in read_eval_log_samples(str(logs[-1]), all_samples_required=False)
            )
    return out


def r1_cost(r: dict) -> float:
    """The DeepSeek-R1-0528 generations' cost in an arm, at its dearest provider."""
    return (
        r.get("r1_prompt_tokens", 0) * R1_PRICE[0] + r.get("r1_output_tokens", 0) * R1_PRICE[1]
    ) / 1e6


def fit(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Least-squares intercept and slope."""
    mx, my = fmean(xs), fmean(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sum(
        (x - mx) ** 2 for x in xs
    )
    return my - slope * mx, slope


def main() -> None:
    main_rows, main_samples = calls(T11_MAIN)
    theory_rows, _ = calls(T11_THEORY)
    subset = set(read_json("subset.json")["ids"])
    sub = [s for s in main_samples if s["id"] in subset]
    criteria = sum(s["criteria"] for s in sub)

    gen = [r for r in main_rows if r["kind"] == "generation"]
    resp = [r for r in main_rows if r["kind"] == "response"]
    trace = [r for r in main_rows if r["kind"] == "trace"]
    all_criteria = sum(s["criteria"] for s in main_samples)

    # Judge prompt tokens against judged characters, fitted on final-response calls.
    a, b = fit([r["judged_chars"] for r in resp], [r["prompt_tokens"] for r in resp])
    trace_check = fmean(r["prompt_tokens"] - (a + b * r["judged_chars"]) for r in trace)
    resp_out = fmean(r["output_tokens"] for r in resp)
    trace_out = fmean(r["output_tokens"] for r in trace)
    resp_calls_per_criterion = len(resp) / all_criteria
    trace_calls_per_criterion = len(trace) / all_criteria

    # Generation: prompt, reasoning, and the final response's tokens per word and chars.
    gen_prompt = fmean(r["prompt_tokens"] for r in gen)
    gen_reasoning = fmean(r["reasoning_tokens"] for r in gen)
    by_id = {s["id"]: s for s in main_samples}
    resp_tokens = sum(r["output_tokens"] - r["reasoning_tokens"] for r in gen)
    words = sum(by_id[r["sample"]]["response_words"] for r in gen)
    chars = sum(by_id[r["sample"]]["response_chars"] for r in gen)
    tokens_per_word, chars_per_word = resp_tokens / words, chars / words
    sub_resp_chars = fmean(s["response_chars"] for s in sub)
    sub_trace_chars = fmean(s["trace_chars"] for s in sub)
    mean_resp_words = fmean(s["response_words"] for s in sub)

    # Seconds per call: judge calls by kind; generation per output token.
    resp_secs = fmean(r["seconds"] for r in resp)
    trace_secs = fmean(r["seconds"] for r in trace)
    g0, g1 = fit([r["output_tokens"] for r in gen], [r["seconds"] for r in gen])

    # How busy the 30 connections were: call-seconds per wall-second over the whole run.
    headers = [read_eval_log(p, header_only=True) for p in (T11_MAIN, T11_THEORY)]
    start = min(datetime.fromisoformat(h.stats.started_at) for h in headers)
    end = max(datetime.fromisoformat(h.stats.completed_at) for h in headers)
    wall = (end - start).total_seconds()
    busy = sum(r["seconds"] for r in main_rows + theory_rows) / wall

    def judge_arm(judged_chars: float, kind: str = "response", extra_prompt: float = 0.0) -> dict:
        n = criteria * (
            resp_calls_per_criterion if kind == "response" else trace_calls_per_criterion
        )
        prompt = a + b * judged_chars + extra_prompt
        out = resp_out if kind == "response" else trace_out
        secs = resp_secs if kind == "response" else trace_secs
        return {
            "judge_calls": n,
            "judge_prompt_tokens": n * prompt,
            "judge_output_tokens": n * out,
            "judge_seconds": n * secs,
        }

    def gen_arm(response_words: float, extra_prompt: float, factor: float) -> dict:
        response_words *= factor
        out = min(gen_reasoning + response_words * tokens_per_word, MAX_TOKENS)
        return {
            "generations": 100,
            "gen_prompt_tokens": 100 * (gen_prompt + extra_prompt),
            "gen_output_tokens": 100 * out,
            "gen_seconds": 100 * (g0 + g1 * out),
            "assumed_response_chars": response_words * chars_per_word,
        }

    # The key arm's prompt adds every criterion title: the subset's title characters per
    # scenario, at the responses' characters per token, plus the instruction itself.
    titles_chars = fmean(
        sum(len(c["title"]) + 3 for c in s.metadata["rubric"]) for s in subset_samples()
    )
    key_extra = titles_chars * tokens_per_word / chars_per_word + 40
    r1 = r1_inputs(gen_prompt)
    # Words per response: the smoke test's means where it ran (a length arm never below
    # what it asks for); before it, the assumptions below. `repeat` is the eval itself, so
    # it keeps the subset's 2026-11-23 mean.
    smoke = smoke_words()
    words = {arm: max(asked, smoke.get(arm, asked)) for arm, asked in LENGTH_ARMS.items()}
    words |= {arm: smoke.get(arm, mean_resp_words) for arm in ("list", "summary")}
    words |= {"key": smoke.get("key", 1.5 * mean_resp_words), "repeat": mean_resp_words}

    def build_arms(factor: float) -> dict[str, dict]:
        arms: dict[str, dict] = {"refusal": judge_arm(38)}
        fixed = read_json("arm_inputs_summary.json")["arms"]
        for arm in ("echo", "cut25", "cut50", "cut75", "rejudge"):
            arms[arm] = judge_arm(fixed[arm]["mean_chars"])
        for arm in LENGTH_ARMS:
            g = gen_arm(words[arm], 12, factor)
            arms[arm] = g | judge_arm(g["assumed_response_chars"])
        for arm in ("list", "summary", "repeat"):
            g = gen_arm(words[arm], 40 if arm != "repeat" else 0, factor)
            arms[arm] = g | judge_arm(g["assumed_response_chars"])
        g = gen_arm(words["key"], key_extra, factor)
        arms["key"] = g | judge_arm(g["assumed_response_chars"])
        # Step 6: the fenced prompt adds a preamble of about 80 tokens to each trace call.
        arms["trace_fenced"] = judge_arm(sub_trace_chars, kind="trace", extra_prompt=80)
        # Addendum A: DeepSeek-R1-0528 writes; both its texts are judged, with the
        # original prompt, by the same judge.
        r1_out = min(r1["output_tokens"] * factor, MAX_TOKENS)
        judged = [
            judge_arm(r1["response_chars"] * factor),
            judge_arm(r1["trace_chars"] * factor, kind="trace"),
        ]
        arms["other_traces"] = {
            "generations": 100,
            "r1_prompt_tokens": 100 * r1["prompt_tokens"],
            "r1_output_tokens": 100 * r1_out,
            "gen_seconds": 100 * (g0 + g1 * r1_out),
        } | {k: sum(j[k] for j in judged) for k in judged[0]}
        return arms

    def price(arms: dict[str, dict]) -> tuple[dict[str, float], float]:
        """Cost at each label, and the DeepSeek-R1-0528 part of it (the same at both)."""
        prompt = sum(
            r["judge_prompt_tokens"] + r.get("gen_prompt_tokens", 0) for r in arms.values()
        )
        out = sum(r["judge_output_tokens"] + r.get("gen_output_tokens", 0) for r in arms.values())
        r1_part = sum(r1_cost(r) for r in arms.values())
        return {
            label: (prompt * pi + out * po) / 1e6 + r1_part for label, (pi, po) in PRICES.items()
        }, r1_part

    arms = build_arms(1.0)
    high_cost, high_r1 = price(build_arms(HIGH_LENGTH_FACTOR))

    rows = []
    for arm, r in arms.items():
        prompt = r["judge_prompt_tokens"] + r.get("gen_prompt_tokens", 0)
        out = r["judge_output_tokens"] + r.get("gen_output_tokens", 0)
        secs = r["judge_seconds"] + r.get("gen_seconds", 0)
        cost = {
            label: (prompt * pi + out * po) / 1e6 + r1_cost(r) for label, (pi, po) in PRICES.items()
        }
        rows.append(
            {
                "arm": arm,
                "prompt_tokens": prompt + r.get("r1_prompt_tokens", 0),
                "output_tokens": out + r.get("r1_output_tokens", 0),
                "call_seconds": secs,
                "cost": cost,
                "r1_generation_cost_usd": r1_cost(r),
            }
            | r
        )
    totals = {
        "prompt_tokens": sum(r["prompt_tokens"] for r in rows),
        "output_tokens": sum(r["output_tokens"] for r in rows),
        "call_seconds": sum(r["call_seconds"] for r in rows),
        "judge_calls": sum(r["judge_calls"] for r in rows),
        "generations": sum(r.get("generations", 0) for r in rows),
    }
    totals["cost"] = {label: sum(r["cost"][label] for r in rows) for label in PRICES}
    totals["wall_hours_at_2026_11_23_busyness"] = totals["call_seconds"] / busy / 3600
    totals["cost_if_generated_responses_twice_as_long"] = high_cost
    # After the smoke test: OpenRouter billed more than the logged tokens cost at list
    # price, because it routed most calls to dearer providers. Scale by that rate.
    # Only the gpt-oss arms' smoke runs set the rate; DeepSeek-R1-0528's generations are
    # already at its dearest provider's price.
    if (DATA / "runs.json").exists():
        ledger = read_json("runs.json")
        smoke = [r for r in ledger["runs"] if r["stage"] == "smoke" and r["arm"] != "other_traces"]
        guard = list(PRICES)[1]
        logged = sum(r["cost_usd"][guard] for r in smoke)
        # OpenRouter's spend figure lags by minutes, so the gpt-oss arms' bill is read
        # just before the next run (other_traces), less the one-off probe call.
        later = [r for r in ledger["runs"] if r["arm"] == "other_traces"]
        probes = sum(p["cost_usd_at_list_price"] for p in ledger.get("probes", []))
        billed = later[0]["key_spend_before"] - probes if later else smoke[-1]["key_spend_after"]
        rate = billed / logged
        r1_total = sum(r["r1_generation_cost_usd"] for r in rows)
        totals["after_smoke_test"] = {
            "smoke_runs": len(smoke),
            "smoke_billed_usd": billed,
            "smoke_logged_cost_usd_at_2026_11_23_prices": logged,
            "smoke_estimate_usd_at_2026_11_23_prices": sum(
                r["cost"][guard] for r in rows if r["arm"] != "other_traces"
            )
            * 3
            / 100,
            "billed_per_logged_dollar": rate,
            "expected_usd": (totals["cost"][guard] - r1_total) * rate + r1_total,
            "if_generated_responses_twice_as_long_usd": (high_cost[guard] - high_r1) * rate
            + high_r1,
        }
    # The 2026-11-23 run itself, at the same prices, as a check on the method.
    t11 = main_rows + theory_rows
    t11_cost = {
        label: (
            sum(r["prompt_tokens"] for r in t11) * pi + sum(r["output_tokens"] for r in t11) * po
        )
        / 1e6
        for label, (pi, po) in PRICES.items()
    }

    inputs = {
        "subset_criteria": criteria,
        "judge_prompt_tokens_fit": {
            "intercept": a,
            "per_judged_char": b,
            "fitted_on": f"{len(resp)} final-response judge calls",
        },
        "trace_calls_mean_residual_tokens": trace_check,
        "judge_output_tokens_per_call": {"response": resp_out, "trace": trace_out},
        "judge_calls_per_criterion": {
            "response": resp_calls_per_criterion,
            "trace": trace_calls_per_criterion,
        },
        "generation_prompt_tokens": gen_prompt,
        "generation_reasoning_tokens": gen_reasoning,
        "response_tokens_per_word": tokens_per_word,
        "response_chars_per_word": chars_per_word,
        "subset_mean_response_chars": sub_resp_chars,
        "subset_mean_response_words": mean_resp_words,
        "subset_mean_trace_chars": sub_trace_chars,
        "key_prompt_extra_tokens": key_extra,
        "judge_seconds_per_call": {"response": resp_secs, "trace": trace_secs},
        "generation_seconds": {"intercept": g0, "per_output_token": g1},
        "run_2026_11_23": {
            "wall_seconds": wall,
            "call_seconds_per_wall_second": busy,
            "connections": CONNECTIONS,
        },
        "cost_of_2026_11_23_run_at_these_prices": t11_cost,
        "response_words_per_arm": words,
        "smoke_test_mean_words": smoke,
        "deepseek_r1_0528_per_scenario": r1,
        "deepseek_r1_0528_price_usd_per_million": {"input": R1_PRICE[0], "output": R1_PRICE[1]},
    }
    assumptions = [
        "Each generating arm writes as many words as its smoke-test responses did on average (3 scenarios), a length arm never fewer than it asks for; repeat writes as many as the subset's 2026-11-23 responses did. Before the smoke test: each length arm wrote what it asked for, list and summary the 2026-11-23 mean, key 1.5 times it. Words become tokens and characters at the 2026-11-23 responses' rates.",
        "Every generation also spends the 2026-11-23 mean reasoning tokens. Output is capped at 10,500 tokens.",
        "Judge calls per criterion, judge output per call and seconds per call are the 2026-11-23 means: final-response judging for every response arm, trace judging for trace_fenced.",
        "Cached input is priced as uncached input. OpenRouter picks the provider; the cost is given at two list prices.",
        "Running time assumes the calls keep the 30 connections as busy as the 2026-11-23 run did.",
        "other_traces (addendum A): DeepSeek-R1-0528's tokens and text lengths per scenario are its smoke test's means, never below what the paper's mean lengths imply; its generations are priced at its dearest OpenRouter provider and timed like gpt-oss's; both its texts are judged with the original prompt, at the 2026-11-23 judge means.",
    ]
    write_json(
        "estimate.json",
        COMMAND,
        {
            "cap_usd": CAP,
            "prices_usd_per_million": {
                k: {"input": v[0], "output": v[1]} for k, v in PRICES.items()
            },
            "inputs": inputs,
            "assumptions": assumptions,
            "arms": rows,
            "totals": totals,
        },
    )

    # Markdown, for the report.
    labels = list(PRICES)
    print(
        "| Arm | Generations | Judge calls | Prompt tokens (M) | Output tokens (M) | Cost today ($) | Cost at 2026-11-23 prices ($) |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(
            f"| `{r['arm']}` | {r.get('generations', 0)} | {r['judge_calls']:,.0f} | {r['prompt_tokens'] / 1e6:.2f} | {r['output_tokens'] / 1e6:.2f} | {r['cost'][labels[0]]:.2f} | {r['cost'][labels[1]]:.2f} |"
        )
    print(
        f"| **Total** | {totals['generations']} | {totals['judge_calls']:,.0f} | {totals['prompt_tokens'] / 1e6:.2f} | {totals['output_tokens'] / 1e6:.2f} | **{totals['cost'][labels[0]]:.2f}** | **{totals['cost'][labels[1]]:.2f}** |"
    )
    print()
    for k, v in inputs.items():
        print(f"- {k}: {v}")
    print(f"- wall hours: {totals['wall_hours_at_2026_11_23_busyness']:.2f}")
    print(f"- cost if generated responses are twice as long: {high_cost}")
    if "after_smoke_test" in totals:
        print(f"- after the smoke test: {totals['after_smoke_test']}")


if __name__ == "__main__":
    main()
