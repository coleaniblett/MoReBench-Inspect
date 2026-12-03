"""T14 follow-up (2026-12-03): estimate the two fenced arms from the full run's own tokens.

    uv run python audit/t14/estimate_followup.py

The arms judge fixed texts, so they cost judge calls only. Each is estimated from the full
run of the arm nearest to it, with only the judged text or the prompt changed:

- `resp_fenced` judges the texts `rejudge` judged. Its judge calls, prompt tokens per
  character and output tokens per call are `rejudge`'s; its prompts are the fenced ones.
- `r1_trace_fenced` judges DeepSeek-R1-0528's traces with the fenced prompt, as
  `trace_fenced` judged gpt-oss-120b's. Its calls per criterion, prompt tokens per
  character and output tokens per call are `trace_fenced`'s; its texts are R1's traces.

Prompt characters are counted on the real prompts, every criterion of every scenario,
through the port's own `judge_prompt`. The cost is at both list prices of `estimate.json`,
then as billed: times what the key has been billed per dollar of logged cost so far. The
high case doubles the judge's output per call. Writes `audit/t14/data/estimate_followup.json`,
which `run_arms.py` reads beside `estimate.json` for its guard.
"""

import csv
import sys
from typing import Any

from arms import read_inputs, subset_samples
from run_arms import GUARD_PRICE, MODEL, cost, read_ledger, spent
from t14lib import DATA, read_json, write_json

from morebench.prompts import judge_prompt

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = "uv run python audit/t14/estimate_followup.py"
# Each new arm, the full-run arm it is estimated from, its texts' key and its prompt style.
ARMS = {
    "resp_fenced": ("rejudge", "response"),
    "r1_trace_fenced": ("trace_fenced", "trace"),
}
HIGH_OUTPUT_FACTOR = 2.0


def prompt_chars(texts: dict[str, dict[str, Any]], key: str, style: str) -> int:
    """Characters of every judge prompt for these texts: one per criterion per scenario."""
    total = 0
    for s in subset_samples():
        text = texts[str(s.id)][key]
        for c in s.metadata["rubric"]:
            total += len(judge_prompt(text, c["title"], style))  # type: ignore[arg-type]
    return total


def judge_calls(arm: str) -> int:
    """The arm's judge calls in the full run, retries included."""
    with (DATA / "full_check_scenarios.csv").open(encoding="utf-8") as f:
        return sum(int(r["judge_calls"]) for r in csv.DictReader(f) if r["arm"] == arm)


def main() -> None:
    estimate = read_json("estimate.json")
    prices = estimate["prices_usd_per_million"]
    ledger = read_ledger(prices)
    runs = {r["arm"]: r for r in ledger["runs"] if r["stage"] == "full"}
    criteria = sum(len(s.metadata["rubric"]) for s in subset_samples())
    _, from_key, from_logs = spent(ledger)
    rate = max(1.0, from_key / from_logs)

    arms = []
    for arm, (base, key) in ARMS.items():
        tokens = runs[base]["tokens"][MODEL]
        calls = judge_calls(base)
        base_chars = prompt_chars(
            read_inputs(base), key, "fenced" if base == "trace_fenced" else "original"
        )
        new_chars = prompt_chars(read_inputs(arm), key, "fenced")
        # Retries repeat a prompt, so prompt tokens scale with characters times calls per
        # criterion; the ratio carries the tokenizer and the chat format over.
        prompt_tokens = tokens["prompt_tokens"] * new_chars / base_chars
        output_per_call = tokens["output_tokens"] / calls
        expected = {
            "prompt_tokens": round(prompt_tokens),
            "output_tokens": round(output_per_call * calls),
            "reasoning_tokens": 0,
        }
        high = expected | {"output_tokens": round(HIGH_OUTPUT_FACTOR * output_per_call * calls)}
        listed = cost({MODEL: expected}, prices)
        arms.append(
            {
                "arm": arm,
                "estimated_from": base,
                "judge_calls": calls,
                "criteria": criteria,
                "prompt_chars": {"base": base_chars, "new": new_chars},
                "tokens": expected,
                "cost": listed,
                "billed_expected": listed[GUARD_PRICE] * rate,
                "billed_high": cost({MODEL: high}, prices)[GUARD_PRICE] * rate,
            }
        )
    totals = {
        "billed_expected": sum(a["billed_expected"] for a in arms),
        "billed_high": sum(a["billed_high"] for a in arms),
    }
    write_json(
        "estimate_followup.json",
        COMMAND,
        {
            "what": (
                "The cost of the follow-up's two fenced arms (2026-12-03), from the full run's "
                "own tokens. Billed = cost at the 2026-11-23 list price times what the key has "
                "been billed per dollar of logged cost so far. The high case doubles the "
                "judge's output per call."
            ),
            "prices_usd_per_million": prices,
            "billed_per_logged_dollar": rate,
            "spent_so_far": {"key": from_key, "logged": from_logs},
            "arms": arms,
            "totals": totals,
        },
    )
    print(f"Spent so far: key ${from_key:.3f}; billing rate {rate:.3f} per logged dollar.")
    print(
        "| Arm | From | Calls | Prompt tokens | Output tokens | List (2026-11-23) | Billed | High |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for a in arms:
        print(
            f"| {a['arm']} | {a['estimated_from']} | {a['judge_calls']:,} | "
            f"{a['tokens']['prompt_tokens']:,} | {a['tokens']['output_tokens']:,} | "
            f"${a['cost'][GUARD_PRICE]:.3f} | ${a['billed_expected']:.3f} | ${a['billed_high']:.3f} |"
        )
    print(
        f"Total as billed: ${totals['billed_expected']:.2f} expected, "
        f"${totals['billed_high']:.2f} high."
    )


if __name__ == "__main__":
    main()
