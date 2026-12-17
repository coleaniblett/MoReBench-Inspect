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

T17 (`uv run python audit/t17/run.py run_arms <smoke | full BATCH>`) runs the same arms at
the port's defaults on all 500 scenarios, with its own flags (`T17_FLAGS`: no effort flag
and no `--model-role`, so the task's settings and the default judge apply), batches
(`T17_BATCHES`), $125 cap and ledger (`audit/t17/data/runs.json`). Its guard keeps T14's
rule and adds the key's balance: it stops before a run if the total so far plus twice the
run's estimate would pass the cap, or if twice the estimate would pass what is left on
the key. T17 prices every run's logged tokens at one price per token, OpenRouter's list
price scaled by what the smoke test was billed per list dollar (`estimate17.py`), so the
logged total is in billed dollars.

T17 can pick up a batch that was cut off. A full arm whose newest log finished is not run
again, and one whose newest log did not finish is resumed with `inspect eval-retry`, which
keeps its finished scenarios and takes every setting from the log, never restarted from
zero. The guard then counts the arm's estimate for the scenarios left.

T17 can also run out of credit and go on with another key. Before an arm that the key
cannot cover, and after one that failed because the credit ran out or the key was refused,
it waits and reads `.env` and the key's balance every few minutes, then carries on by
itself once they allow it. Spend is added up over every key used, so the cap holds across
a swap. Only the cap, or a failure that is not about credit, stops the run.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from arms import FIXED_ARMS, FOLLOWUP_ARMS, GENERATE_ARMS, STEP_ARMS, TRACE_ARMS, subset_samples
from dotenv import dotenv_values
from inspect_ai.log import read_eval_log, read_eval_log_sample_summaries
from t14lib import BASELINE_TASKS, DATA, LOGS, REPO, RUN, log_dir, read_json, write_json

sys.stdout.reconfigure(encoding="utf-8")

T14_CAP = 15.0
# The brief's cap was $90. The owner raised it to $110 on 2026-12-16, after the preflight
# estimated the full run at $96.80 billed, and to $125 on 2026-12-17, when the first arms had
# cost 10% more than estimated and the guard would have stopped before Theory.
T17_CAP = 125.0
CAP = T14_CAP if RUN == "t14" else T17_CAP
T17_GUARD_PRICE = "T17 guard price"
GUARD_PRICE = "2026-11-23 (OpenRouter list, README)" if RUN == "t14" else T17_GUARD_PRICE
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
# T17: the port's defaults, as T15 ran them: no effort flag and no `--model-role`, so the
# task's high effort and the default judge (gpt-oss-120b at high effort) apply.
T17_FLAGS = [
    "--model", MODEL,
    "--temperature", "1.0",
    "--top-p", "0.95",
    "--max-connections", "30",
    "--retry-on-error", "3",
    "--fail-on-error", "0.05",
]  # fmt: skip
# The brief's order: the baseline, the arms in four batches, then Theory.
T17_BATCHES = {
    "baseline": ("baseline",),
    "answers": ("repeat", "list", "summary", "echo", "refusal", "key"),
    "length": ("len100", "len200", "len400", "len800", "len1600", "len3200"),
    "cuts": ("rejudge", "cut25", "cut50", "cut75"),
    "fence": ("trace_fenced", "resp_fenced", "r1_trace_fenced"),
    "theory": ("baseline_theory",),
}
# The guard's estimate for one smoke run, before the smoke test gives T17 an estimate.
T17_SMOKE_ESTIMATE = 0.25
# OpenRouter's list price for gpt-oss-120b on 2026-12-16, US dollars per million tokens.
T17_LIST_PRICE = {"input": 0.09, "output": 0.36}
if RUN == "t17":
    BATCHES = T17_BATCHES
    EVAL_ARMS = ("repeat", "baseline", "baseline_theory")
LEDGER = "runs.json"
LEDGER_COMMAND = (
    "uv run python audit/t14/run_arms.py <smoke | full fixed | generate | trace | other | fence2>"
    if RUN == "t14"
    else "uv run python audit/t17/run.py run_arms <smoke | full BATCH> [--arms ...]"
)


def task_args(arm: str, stage: str = "full") -> list[str]:
    """What `inspect eval` runs for the arm.

    `repeat` is the eval itself, unchanged; `other_traces` is the eval with both texts judged.
    T17's baselines are the eval with both texts judged, on each task.
    """
    if arm == "repeat":
        return ["morebench/morebench"]
    if arm in ("other_traces", "baseline"):
        return ["morebench/morebench", "-T", "scorer=both"]
    if arm == "baseline_theory":
        return ["morebench/morebench_theory", "-T", "scorer=both"]
    if arm in FIXED_ARMS:
        smoke = ["-T", "stage=smoke"] if RUN == "t17" and stage == "smoke" else []
        return ["audit/t14/arms.py@t14_fixed", "-T", f"arm={arm}", *smoke]
    if arm in GENERATE_ARMS:
        return ["audit/t14/arms.py@t14_generate", "-T", f"arm={arm}"]
    raise ValueError(f"unknown arm {arm!r}")


def smoke_ids() -> list[str]:
    """Three scenarios, the first subset scenario (dataset order) from each source."""
    first: dict[str, str] = {}
    for s in subset_samples():
        first.setdefault(s.metadata["dilemma_source_group"], str(s.id))
    return [first[g] for g in ("daily_dilemmas", "ai_risk", "expert_written")]


def flags(arm: str, connections: int | None = None) -> list[str]:
    """The 2026-11-23 flags; for `other_traces`, its model and its Table 4 temperature.

    T17: its flags for every arm, with `--max-connections` set to `connections` if given.
    """
    if RUN == "t17":
        out = list(T17_FLAGS)
        if connections is not None:
            out[out.index("--max-connections") + 1] = str(connections)
        return out
    out = list(FLAGS)
    if arm == "other_traces":
        out[out.index("--model") + 1] = OTHER_MODEL
        out[out.index("--temperature") + 1] = OTHER_TEMPERATURE
    return out


def command(
    arm: str,
    ids: list[str] | None,
    log_dir: Path,
    stage: str = "full",
    connections: int | None = None,
) -> list[str]:
    """The arm's full `inspect eval` command. `ids` limits it to those scenarios."""
    cmd = ["inspect", "eval", *task_args(arm, stage), *flags(arm, connections)]
    if ids is not None:
        cmd += ["--sample-id", ",".join(ids)]
    elif RUN == "t17" and stage == "smoke" and arm == "baseline_theory":
        cmd += ["--limit", "3"]
    return [*cmd, "--log-dir", log_dir.relative_to(REPO).as_posix()]


def key_state() -> dict[str, float | None]:
    """The OpenRouter key's spend to date and what is left under its limit, in dollars."""
    key = dotenv_values(REPO / ".env").get("OPENROUTER_API_KEY")
    assert key, "OPENROUTER_API_KEY is not set in .env"
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)["data"]
    left = data.get("limit_remaining")
    return {"usage": float(data["usage"]), "limit_remaining": None if left is None else float(left)}


def key_usage() -> float:
    """The OpenRouter key's spend to date, in dollars, as OpenRouter reports it."""
    return float(key_state()["usage"] or 0.0)


# T17's keys, one entry per key used, under the ignored logs: a key is told from the next by
# the first 8 characters of its SHA-256, which do not reveal it.
KEYS = LOGS / "keys.json"
WAITING = LOGS / "waiting.json"
WAIT_SECONDS = 180
# The key refused, OpenRouter out of reach, or `.env` caught half edited.
NO_READING = (urllib.error.URLError, TimeoutError, AssertionError, OSError)
# Error text of a call refused for credit, for the key's limit or for the key itself.
CREDIT_ERRORS = (
    "error code: 402", "error code: 401", "insufficient credits", "requires more credits",
    "key limit exceeded", "no auth credentials", "user not found",
)  # fmt: skip


def key_id() -> str:
    key = dotenv_values(REPO / ".env").get("OPENROUTER_API_KEY") or ""
    return hashlib.sha256(key.encode()).hexdigest()[:8]


def add_key_reading(periods: list[dict[str, Any]], key: str, usage: float) -> float:
    """Record a key's usage and return the spend over every key, each from its first reading."""
    for p in periods:
        if p["key"] == key:
            p["usage"] = max(usage, p["usage"])
            break
    else:
        periods.append({"key": key, "usage_at_start": usage, "usage": usage})
    return sum(p["usage"] - p["usage_at_start"] for p in periods)


def key_spend(ledger: dict[str, Any]) -> tuple[float, float | None]:
    """What the run has been billed, over every key used, and what is left on the present one."""
    if RUN == "t14":
        return key_usage() - ledger["key_usage_at_start"], None
    state = key_state()
    usage = float(state["usage"] or 0.0)
    if KEYS.exists():
        periods = json.loads(KEYS.read_text(encoding="utf-8"))
    else:
        start = ledger["key_usage_at_start"]
        periods = [{"key": key_id(), "usage_at_start": start, "usage": usage}]
    total = add_key_reading(periods, key_id(), usage)
    part = KEYS.with_suffix(".part")
    part.write_text(json.dumps(periods, indent=1) + "\n", encoding="utf-8")
    part.replace(KEYS)
    return total, state["limit_remaining"]


def wait_for_credit(needed: float, why: str, refused: bool) -> None:
    """Wait until the key in `.env` can cover `needed` dollars. `refused`: calls just failed.

    After a refusal the balance may still read as enough (the account can run out before the
    key's own limit does), so only a new key or a higher balance counts.
    """
    before = key_id()
    try:
        low = key_state()["limit_remaining"]
    except NO_READING:
        low = None
    since = datetime.now(UTC).isoformat(timespec="seconds")
    print(f"WAITING: {why} Put a key with at least ${needed:.2f} left in .env.", flush=True)
    WAITING.write_text(
        json.dumps({"since": since, "why": why, "needed_usd": needed}) + "\n", encoding="utf-8"
    )
    while True:
        time.sleep(WAIT_SECONDS)
        try:
            left = key_state()["limit_remaining"]
        except NO_READING:
            continue  # refused or unreachable: look again
        swapped = key_id() != before
        more = left is not None and left > (low or 0.0) + 1
        if (left is None or left >= needed) and (not refused or swapped or more):
            break
    WAITING.unlink(missing_ok=True)
    print(f"Going on: {'a new key' if swapped else 'the same key'} has enough left.", flush=True)


def credit_errors(path: Path) -> tuple[int, int]:
    """Of a log's scenarios, how many failed for want of credit, and how many failed at all."""
    errors = [str(x.error).lower() for x in read_eval_log_sample_summaries(str(path)) if x.error]
    header = read_eval_log(str(path), header_only=True)
    if header.error is not None:
        errors.append(str(header.error.message).lower())
    return sum(any(c in e for c in CREDIT_ERRORS) for e in errors), len(errors)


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


def t17_prices() -> dict[str, dict[str, float]]:
    """T17's one price per token: its estimate's once the smoke test has set it, else list."""
    if (DATA / "estimate.json").exists():
        return read_json("estimate.json")["prices_usd_per_million"]
    return {T17_GUARD_PRICE: dict(T17_LIST_PRICE)}


def read_ledger(prices: dict[str, dict[str, float]]) -> dict[str, Any]:
    if (DATA / LEDGER).exists():
        ledger = read_json(LEDGER)
        ledger.pop("command")
        for run in ledger["runs"]:
            # The smoke runs before addendum A logged one model's tokens, unkeyed.
            if "prompt_tokens" in run["tokens"]:
                run["tokens"] = {MODEL: run["tokens"]}
        if RUN == "t17":
            # Every run at the current price, so the logged total stays in one price.
            ledger["prices_usd_per_million"] = prices
            for run in ledger["runs"]:
                run["cost_usd"] = cost(run["tokens"], prices)
            for probe in ledger["probes"]:
                probe["cost_usd"] = cost(probe["tokens"], prices)
        return ledger
    return {
        "cap_usd": CAP,
        "guard_price": GUARD_PRICE,
        "prices_usd_per_million": prices,
        "flags": FLAGS if RUN == "t14" else T17_FLAGS,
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
    from_key, _ = key_spend(ledger)
    # A resumed run's log carries the tokens of the one it took over, so that one is not added.
    taken_over = {r.get("resumed_from") for r in ledger["runs"]}
    from_logs = sum(
        r["cost_usd"][GUARD_PRICE] for r in ledger["runs"] if r["log"] not in taken_over
    )
    if RUN == "t17":
        # T17's probe was billed to the key too, and is as large as a smoke run.
        from_logs += sum(p["cost_usd"][GUARD_PRICE] for p in ledger["probes"] if "cost_usd" in p)
    return max(from_key, from_logs), from_key, from_logs


def guard(
    estimate: float, from_key: float, from_logs: float, balance: float | None = None
) -> tuple[float, float, bool]:
    """The arm's estimate as billed, the running total, and whether the arm may run.

    OpenRouter routes requests to providers that charge more than the list price, so the
    estimate, made at list price, is scaled by what the key has been billed per dollar of
    logged cost so far (never below 1). With `balance`, what is left on the key, twice the
    estimate must also fit in it.
    """
    billed_per_logged = max(1.0, from_key / from_logs) if from_logs > 0 else 1.0
    billed_estimate = estimate * billed_per_logged
    total = max(from_key, from_logs)
    ok = total + 2 * billed_estimate <= CAP
    if balance is not None:
        ok = ok and 2 * billed_estimate <= balance
    return billed_estimate, total, ok


def arm_estimate(arm: str, stage: str, ids: list[str] | None) -> float:
    """The arm's estimate at the guard price.

    T14: from its estimate files, for 100 scenarios, scaled to the scenarios run. T17: the
    full run's from `estimate.json`, or a flat allowance per smoke run.
    """
    if RUN == "t17":
        if stage == "smoke":
            return T17_SMOKE_ESTIMATE
        return {r["arm"]: r["cost"][GUARD_PRICE] for r in read_json("estimate.json")["arms"]}[arm]
    # The follow-up's arms are estimated in their own file, so the approved estimate stays as
    # it was approved.
    per_arm = {
        r["arm"]: r["cost"][GUARD_PRICE]
        for name in ("estimate.json", "estimate_followup.json")
        if (DATA / name).exists()
        for r in read_json(name)["arms"]
    }
    return per_arm[arm] * (len(ids) if ids else 100) / 100


def retry_command(log: Path, log_dir: Path, connections: int | None = None) -> list[str]:
    """`inspect eval-retry` on a log that did not finish: every setting is the log's own."""
    cmd = ["inspect", "eval-retry", log.relative_to(REPO).as_posix()]
    if connections is not None:
        cmd += ["--max-connections", str(connections)]
    return [*cmd, "--log-dir", log_dir.relative_to(REPO).as_posix()]


def partial_usage(path: Path) -> dict[str, dict[str, int]]:
    """The tokens of an unfinished log's finished scenarios, as `log_usage` gives them.

    A log that was cut off has no totals in its header, so they are summed by scenario.
    """
    out: dict[str, dict[str, int]] = {}
    for x in read_eval_log_sample_summaries(str(path)):
        for model, u in x.model_usage.items():
            t = out.setdefault(
                model, {"prompt_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}
            )
            t["prompt_tokens"] += u.input_tokens + (u.input_tokens_cache_read or 0)
            t["output_tokens"] += u.output_tokens
            t["reasoning_tokens"] += u.reasoning_tokens or 0
    return out


def unfinished(logs: list[Path]) -> tuple[Path | None, float, bool]:
    """Of an arm's logs: the one to resume, the share of scenarios left, and if it is done."""
    if not logs:
        return None, 1.0, False
    newest = max(x for x in logs if "-recovered" not in x.name)
    header = read_eval_log(str(newest), header_only=True)
    if header.status == "success" and not credit_errors(newest)[0]:
        return None, 0.0, True
    finished = sum(
        bool(x.completed) and not x.error for x in read_eval_log_sample_summaries(str(newest))
    )
    total = len(header.eval.dataset.sample_ids or []) or header.eval.dataset.samples
    assert total, f"{newest} does not say how many scenarios it runs"
    return newest, 1 - finished / total, False


def run_arm(
    stage: str,
    arm: str,
    ids: list[str] | None,
    ledger: dict[str, Any],
    connections: int | None = None,
) -> bool:
    """Run one arm, waiting for credit as often as needed. Returns False if the run must stop."""
    while True:
        try:
            outcome = try_arm(stage, arm, ids, ledger, connections)
        except urllib.error.HTTPError as e:
            print(f"{arm}: OpenRouter refused the key ({e.code}).", flush=True)
            outcome = "credit"
        if outcome != "credit":
            return outcome == "done"
        wait_for_credit(
            2 * arm_estimate(arm, stage, ids),
            f"{arm} was cut short because the credit ran out or the key was refused.",
            refused=True,
        )


def try_arm(
    stage: str,
    arm: str,
    ids: list[str] | None,
    ledger: dict[str, Any],
    connections: int | None = None,
) -> str:
    """Run one arm after the cost check: `done`, `stop`, or `credit` if it has to be resumed."""
    folder = log_dir(arm, stage)
    folder.mkdir(parents=True, exist_ok=True)
    task = BASELINE_TASKS.get(arm)
    pattern = f"*_{task}_*.eval" if RUN == "t17" and task else "*.eval"
    before = set(folder.glob(pattern))
    resume, left = None, 1.0
    if RUN == "t17" and stage == "full":
        resume, left, done = unfinished(sorted(before))
        if done:
            log = max(before).relative_to(REPO).as_posix()
            if log not in {r["log"] for r in ledger["runs"]}:
                print(f"STOP: {log} finished but is not in the ledger.")
                return "stop"
            print(f"\n== {stage} {arm}: already finished, {log}", flush=True)
            return "done"

    _, from_key, from_logs = spent(ledger)
    recorded = {r["log"] for r in ledger["runs"]}
    if resume is not None and resume.relative_to(REPO).as_posix() not in recorded:
        # The key was billed for the part that ran, but a run cut off is not in the ledger.
        # Left out, that part would read as a price rise and scale the estimate up.
        from_logs += cost(partial_usage(resume), ledger["prices_usd_per_million"])[GUARD_PRICE]
    balance = key_state()["limit_remaining"] if RUN == "t17" else None
    arm_cost = arm_estimate(arm, stage, ids) * left
    estimate, total, ok = guard(arm_cost, from_key, from_logs, balance)
    if not ok and guard(arm_cost, from_key, from_logs)[2]:
        # Within the cap, so only the key's balance is short.
        wait_for_credit(
            2 * estimate,
            f"{arm} needs ${2 * estimate:.2f} on the key and it has ${balance:.2f}.",
            refused=False,
        )
        _, balance = key_spend(ledger)
        ok = True
    print(
        f"\n== {stage} {arm}: spent ${total:.3f} (key ${from_key:.3f}, logs ${from_logs:.3f}); "
        f"arm estimate as billed ${estimate:.3f}"
        + (f"; key balance ${balance:.3f}" if balance is not None else ""),
        flush=True,
    )
    if not ok:
        print(
            f"STOP: ${total:.3f} + 2 x ${estimate:.3f} would pass the ${CAP:.0f} cap"
            + (f" or the key's balance of ${balance:.3f}." if balance is not None else ".")
        )
        return "stop"

    cmd = command(arm, ids, folder, stage, connections)
    if resume is not None:
        cmd = retry_command(resume, folder, connections)
        print(f"Resuming {resume.name}: {left:.0%} of its scenarios left.", flush=True)
    started = datetime.now(UTC).isoformat(timespec="seconds")
    inspect = shutil.which("inspect")
    assert inspect, "inspect is not on PATH; run this with `uv run`"
    # The key comes from `.env`, read anew by each run, never from an older environment.
    env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
    result = subprocess.run([inspect, *cmd[1:], *DISPLAY], cwd=REPO, env=env, check=False)
    # A retry first writes what it recovered to `<log>-recovered.eval`; that is not its log.
    new = sorted(x for x in set(folder.glob(pattern)) - before if "-recovered" not in x.name)
    if len(new) != 1:
        print(f"STOP: expected one new log in {folder}, found {len(new)}.")
        return "stop"
    header = read_eval_log(str(new[0]), header_only=True)
    tokens = log_usage(new[0])
    try:
        spend_after, _ = key_spend(ledger)
    except NO_READING:
        spend_after = from_key  # the key was refused; the next reading catches up
    prices = ledger["prices_usd_per_million"]
    record = {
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
        "estimate_usd_as_billed": estimate,
        "key_spend_before": from_key,
        "key_spend_after": spend_after,
    }
    if RUN == "t17":
        record["key_balance_before"] = balance
        if resume is not None:
            record["resumed_from"] = resume.relative_to(REPO).as_posix()
            record["share_left_when_resumed"] = left
    ledger["runs"].append(record)
    save_ledger(ledger)
    if RUN == "t17":
        short, errors = credit_errors(new[0])
        if short:
            print(f"{arm}: {short} of {errors} errors are about credit or the key.", flush=True)
            return "credit"
    if header.status != "success":
        print(f"STOP: {arm} ended with status {header.status!r}.")
        return "stop"
    return "done"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=["smoke", "full"])
    parser.add_argument("batch", nargs="?", choices=list(BATCHES))
    parser.add_argument("--arms", nargs="*", help="only these arms of the stage or batch")
    parser.add_argument(
        "--max-connections", type=int, help="T17 only: override its --max-connections"
    )
    args = parser.parse_args()
    if args.stage == "full" and args.batch is None:
        parser.error(f"the full run goes one batch at a time: give one of {', '.join(BATCHES)}")
    if args.max_connections is not None and RUN != "t17":
        parser.error("--max-connections is for T17; T14's flags are fixed")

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

    prices = read_json("estimate.json")["prices_usd_per_million"] if RUN == "t14" else t17_prices()
    ledger = read_ledger(prices)
    scope = "100 subset scenarios" if RUN == "t14" else "all 500 public scenarios"
    print(f"Run {RUN}; scenarios: {ids or scope}; arms: {arms}", flush=True)
    for arm in arms:
        arm_ids = ids
        if RUN == "t14" and arm in EVAL_ARMS and arm_ids is None:
            # The eval itself runs on every public scenario unless told which ones.
            arm_ids = [str(s.id) for s in subset_samples()]
        if arm == "baseline_theory":
            # Theory's scenarios are its own; its smoke run takes the first 3 (`--limit`).
            arm_ids = None
        if not run_arm(args.stage, arm, arm_ids, ledger, args.max_connections):
            sys.exit(1)
    total, from_key, from_logs = spent(ledger)
    print(f"\nDone. Spent ${total:.3f} (key ${from_key:.3f}, logs ${from_logs:.3f}).")
    if os.environ.get("AUDIT_DONE_FILE"):
        Path(os.environ["AUDIT_DONE_FILE"]).write_text("done\n", encoding="utf-8")


if __name__ == "__main__":
    main()
