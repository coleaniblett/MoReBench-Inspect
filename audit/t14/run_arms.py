"""T14 step 5: run the arms with the 2026-11-23 run's flags, under a $15 running cap.

From the repo root:

    uv run python audit/t14/run_arms.py smoke            # every arm on 3 scenarios
    uv run python audit/t14/run_arms.py full fixed       # the full run, one batch at a time
    uv run python audit/t14/run_arms.py full generate
    uv run python audit/t14/run_arms.py full trace
    uv run python audit/t14/run_arms.py full other       # addendum A, DeepSeek-R1-0528
    uv run python audit/t14/run_arms.py full fence2      # follow-up of 2026-12-03

Each arm is one `inspect eval` call, one after another, with exactly the flags of the
2026-11-23 run (`FLAGS`; `other_traces` changes only the model and its temperature),
logging to `logs/t14/<stage>/<arm>/`. Before each arm the running total is the larger of:

- the OpenRouter key's spend since T14's first run, as OpenRouter reports it; and
- the cost of every T14 log so far, from its logged tokens at the 2026-11-23 list price,
  the higher of the two prices in `estimate.json`, with cached input priced as uncached
  (DeepSeek-R1-0528's tokens at its own list price).

The arm's estimate is scaled by what the key has been billed per dollar of logged cost so
far, since OpenRouter's providers can charge more than the list price. If the total plus
twice that estimate would pass the cap, the run stops before the arm. It also stops at the first log that does not end in success. Every arm run is
recorded in `audit/t14/data/runs.json`. The key's value is read from `.env` and sent only
to OpenRouter; it is never printed or written.
"""

import argparse
import json
import shutil
import subprocess
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from arms import FIXED_ARMS, FOLLOWUP_ARMS, GENERATE_ARMS, STEP_ARMS, TRACE_ARMS, subset_samples
from dotenv import dotenv_values
from inspect_ai.log import read_eval_log
from t14lib import DATA, LOGS, REPO, read_json, write_json

sys.stdout.reconfigure(encoding="utf-8")

CAP = 15.0
GUARD_PRICE = "2026-11-23 (OpenRouter list, README)"
MODEL = "openrouter/openai/gpt-oss-120b"
# The 2026-11-23 run's flags, from the README's Evaluation Report and that log's header.
FLAGS = [
    "--model", MODEL,
    "--reasoning-effort", "medium",
    "--temperature", "1.0",
    "--top-p", "0.95",
    "--model-role", f"grader={{model: {MODEL}, reasoning_effort: medium}}",
    "--max-connections", "30",
    "--retry-on-error", "3",
    "--fail-on-error", "0.05",
]  # fmt: skip
# Addendum A (`other_traces`): another open model's raw traces, both texts judged.
# DeepSeek-R1-0528 at the paper's Table 4 sampling values for its family (temperature
# 0.6, top-p 0.95). Every other flag, the judge's included, is the 2026-11-23 run's.
OTHER_MODEL = "openrouter/deepseek/deepseek-r1-0528"
OTHER_TEMPERATURE = "0.6"
# Its OpenRouter list price on 2026-12-02, dollars per million tokens, used at both labels.
OTHER_PRICE = {"input": 0.5, "output": 2.15}
# Progress display only; it changes nothing in a run.
DISPLAY = ["--display", "plain"]
BATCHES = {
    "fixed": tuple(a for a in STEP_ARMS if a not in TRACE_ARMS),
    "generate": (*GENERATE_ARMS, "repeat"),
    "trace": ("trace_fenced",),
    "other": ("other_traces",),
    # The follow-up of 2026-12-03: the fenced prompt on two more texts.
    "fence2": FOLLOWUP_ARMS,
}
# Arms that run the eval itself, so need the 100 scenarios named with `--sample-id`.
EVAL_ARMS = ("repeat", "other_traces")
LEDGER = "runs.json"
LEDGER_COMMAND = (
    "uv run python audit/t14/run_arms.py <smoke | full fixed | generate | trace | other | fence2>"
)


def task_args(arm: str) -> list[str]:
    """What `inspect eval` runs for the arm.

    `repeat` is the eval itself, unchanged; `other_traces` is the eval with both texts judged.
    """
    if arm == "repeat":
        return ["morebench/morebench"]
    if arm == "other_traces":
        return ["morebench/morebench", "-T", "scorer=both"]
    if arm in FIXED_ARMS:
        return ["audit/t14/arms.py@t14_fixed", "-T", f"arm={arm}"]
    if arm in GENERATE_ARMS:
        return ["audit/t14/arms.py@t14_generate", "-T", f"arm={arm}"]
    raise ValueError(f"unknown arm {arm!r}")


def smoke_ids() -> list[str]:
    """Three scenarios, the first subset scenario (dataset order) from each source."""
    first: dict[str, str] = {}
    for s in subset_samples():
        first.setdefault(s.metadata["dilemma_source_group"], str(s.id))
    return [first[g] for g in ("daily_dilemmas", "ai_risk", "expert_written")]


def flags(arm: str) -> list[str]:
    """The 2026-11-23 flags; for `other_traces`, its model and its Table 4 temperature."""
    out = list(FLAGS)
    if arm == "other_traces":
        out[out.index("--model") + 1] = OTHER_MODEL
        out[out.index("--temperature") + 1] = OTHER_TEMPERATURE
    return out


def command(arm: str, ids: list[str] | None, log_dir: Path) -> list[str]:
    """The arm's full `inspect eval` command. `ids` limits it to those scenarios."""
    cmd = ["inspect", "eval", *task_args(arm), *flags(arm)]
    if ids is not None:
        cmd += ["--sample-id", ",".join(ids)]
    return [*cmd, "--log-dir", log_dir.relative_to(REPO).as_posix()]


def key_usage() -> float:
    """The OpenRouter key's spend to date, in dollars, as OpenRouter reports it."""
    key = dotenv_values(REPO / ".env").get("OPENROUTER_API_KEY")
    assert key, "OPENROUTER_API_KEY is not set in .env"
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return float(json.load(response)["data"]["usage"])


def log_usage(path: Path) -> dict[str, dict[str, int]]:
    """A log's tokens by model, roles together: prompt (cached included), output, reasoning."""
    header = read_eval_log(str(path), header_only=True)
    return {
        model: {
            "prompt_tokens": u.input_tokens + (u.input_tokens_cache_read or 0),
            "output_tokens": u.output_tokens,
            "reasoning_tokens": u.reasoning_tokens or 0,
        }
        for model, u in header.stats.model_usage.items()
    }


def cost(
    tokens: dict[str, dict[str, int]], prices: dict[str, dict[str, float]]
) -> dict[str, float]:
    """Cost at each label's price; DeepSeek-R1-0528's tokens at its own list price."""
    return {
        label: sum(
            (t["prompt_tokens"] * q["input"] + t["output_tokens"] * q["output"]) / 1e6
            for model, t in tokens.items()
            for q in [OTHER_PRICE if model == OTHER_MODEL else p]
        )
        for label, p in prices.items()
    }


def read_ledger(prices: dict[str, dict[str, float]]) -> dict[str, Any]:
    if (DATA / LEDGER).exists():
        ledger = read_json(LEDGER)
        ledger.pop("command")
        for run in ledger["runs"]:
            # The smoke runs before addendum A logged one model's tokens, unkeyed.
            if "prompt_tokens" in run["tokens"]:
                run["tokens"] = {MODEL: run["tokens"]}
        return ledger
    return {
        "cap_usd": CAP,
        "guard_price": GUARD_PRICE,
        "prices_usd_per_million": prices,
        "flags": FLAGS,
        "key_usage_at_start": key_usage(),
        "probes": [],
        "runs": [],
    }


def save_ledger(ledger: dict[str, Any]) -> None:
    runs = ledger["runs"]
    ledger["totals"] = {
        "arm_runs": len(runs),
        "cost_from_logs": {
            label: sum(r["cost_usd"][label] for r in runs)
            for label in ledger["prices_usd_per_million"]
        },
        "key_spend": runs[-1]["key_spend_after"] if runs else 0.0,
    }
    write_json(LEDGER, LEDGER_COMMAND, ledger)


def spent(ledger: dict[str, Any]) -> tuple[float, float, float]:
    """The running total for the guard, and its two parts: key spend and logged cost."""
    from_key = key_usage() - ledger["key_usage_at_start"]
    from_logs = sum(r["cost_usd"][GUARD_PRICE] for r in ledger["runs"])
    return max(from_key, from_logs), from_key, from_logs


def guard(estimate: float, from_key: float, from_logs: float) -> tuple[float, float, bool]:
    """The arm's estimate as billed, the running total, and whether the arm may run.

    OpenRouter routes requests to providers that charge more than the list price, so the
    estimate, made at list price, is scaled by what the key has been billed per dollar of
    logged cost so far (never below 1).
    """
    billed_per_logged = max(1.0, from_key / from_logs) if from_logs > 0 else 1.0
    billed_estimate = estimate * billed_per_logged
    total = max(from_key, from_logs)
    return billed_estimate, total, total + 2 * billed_estimate <= CAP


def run_arm(stage: str, arm: str, ids: list[str] | None, ledger: dict[str, Any]) -> bool:
    """Run one arm after the cost check. Returns False if the run must stop."""
    # The follow-up's arms are estimated in their own file, so the approved estimate stays as
    # it was approved.
    per_arm = {
        r["arm"]: r["cost"][GUARD_PRICE]
        for name in ("estimate.json", "estimate_followup.json")
        if (DATA / name).exists()
        for r in read_json(name)["arms"]
    }
    _, from_key, from_logs = spent(ledger)
    arm_estimate, total, ok = guard(
        per_arm[arm] * (len(ids) if ids else 100) / 100, from_key, from_logs
    )
    print(
        f"\n== {stage} {arm}: spent ${total:.3f} (key ${from_key:.3f}, logs ${from_logs:.3f}); "
        f"arm estimate as billed ${arm_estimate:.3f}",
        flush=True,
    )
    if not ok:
        print(f"STOP: ${total:.3f} + 2 x ${arm_estimate:.3f} would pass the ${CAP:.0f} cap.")
        return False

    log_dir = LOGS / stage / arm
    log_dir.mkdir(parents=True, exist_ok=True)
    before = set(log_dir.glob("*.eval"))
    cmd = command(arm, ids, log_dir)
    started = datetime.now(UTC).isoformat(timespec="seconds")
    inspect = shutil.which("inspect")
    assert inspect, "inspect is not on PATH; run this with `uv run`"
    result = subprocess.run([inspect, *cmd[1:], *DISPLAY], cwd=REPO, check=False)
    new = sorted(set(log_dir.glob("*.eval")) - before)
    if len(new) != 1:
        print(f"STOP: expected one new log in {log_dir}, found {len(new)}.")
        return False
    header = read_eval_log(str(new[0]), header_only=True)
    tokens = log_usage(new[0])
    prices = ledger["prices_usd_per_million"]
    ledger["runs"].append(
        {
            "stage": stage,
            "arm": arm,
            "command": cmd,
            "log": new[0].relative_to(REPO).as_posix(),
            "status": header.status,
            "exit_code": result.returncode,
            "samples": header.results.completed_samples if header.results else 0,
            "started": started,
            "finished": datetime.now(UTC).isoformat(timespec="seconds"),
            "tokens": tokens,
            "cost_usd": cost(tokens, prices),
            "estimate_usd_as_billed": arm_estimate,
            "key_spend_before": from_key,
            "key_spend_after": key_usage() - ledger["key_usage_at_start"],
        }
    )
    save_ledger(ledger)
    if header.status != "success":
        print(f"STOP: {arm} ended with status {header.status!r}.")
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=["smoke", "full"])
    parser.add_argument("batch", nargs="?", choices=list(BATCHES))
    parser.add_argument("--arms", nargs="*", help="only these arms of the stage or batch")
    args = parser.parse_args()
    if args.stage == "full" and args.batch is None:
        parser.error("the full run goes one batch at a time: give fixed, generate or trace")

    if args.stage == "smoke":
        arms = [a for b in BATCHES for a in BATCHES[b]]
        ids: list[str] | None = smoke_ids()
    else:
        arms = list(BATCHES[args.batch])
        ids = None
    if args.arms:
        unknown = set(args.arms) - set(arms)
        assert not unknown, f"not in this stage: {sorted(unknown)}"
        arms = [a for a in arms if a in args.arms]

    prices = read_json("estimate.json")["prices_usd_per_million"]
    ledger = read_ledger(prices)
    print(f"Scenarios: {ids or '100 subset scenarios'}; arms: {arms}", flush=True)
    for arm in arms:
        arm_ids = ids
        if arm in EVAL_ARMS and arm_ids is None:
            # The eval itself runs on every public scenario unless told which ones.
            arm_ids = [str(s.id) for s in subset_samples()]
        if not run_arm(args.stage, arm, arm_ids, ledger):
            sys.exit(1)
    total, from_key, from_logs = spent(ledger)
    print(f"\nDone. Spent ${total:.3f} (key ${from_key:.3f}, logs ${from_logs:.3f}).")


if __name__ == "__main__":
    main()
