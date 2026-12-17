"""T17 preflight step 4: estimate each run's billed cost and wall time from the smoke test.

    uv run python audit/t17/run.py estimate17 [--connections 30 60] [--wait 90]

T14's `estimate.py` fitted the 2026-11-23 run's tokens, at medium effort; those figures do
not hold at high effort. This reads T17's own smoke logs instead (every arm on 3
scenarios, the Theory baseline on 3) and T17's ledger:

- Cost. Each smoke log's model calls are split into the model under test and the judge.
  The judge's cost per criterion is scaled to every criterion of the full task (all 500
  public scenarios, or the 150 Theory ones), and the model's cost per scenario to every
  scenario. Tokens are priced at OpenRouter's list price for gpt-oss-120b, cached input as
  uncached (T14's convention), then scaled by the smoke test's billed-to-list ratio: the
  key's billed spend since T17 began (probe and smoke runs) over their list cost. The key
  is read after `--wait` seconds, since OpenRouter reports usage minutes late.
- Wall time. The smoke logs' call-seconds (each call's working time), scaled the same
  way, over how many calls T15's full `morebench` runs kept busy at once per connection
  (call-seconds over wall seconds, at 30 connections, with the same judge at high effort).
  At more connections the same busyness per connection is assumed, which is optimistic.

Writes `audit/t17/data/estimate.json`. Its `prices_usd_per_million` is the guard's price:
the list price times the billed-to-list ratio, so `run_arms.py` counts every run in billed
dollars, and each arm's `cost` is what the guard checks before the arm runs.
"""

import argparse
import time
from datetime import datetime
from statistics import fmean

from inspect_ai.event import ModelEvent
from inspect_ai.log import read_eval_log, read_eval_log_samples
from run_arms import BATCHES, T17_GUARD_PRICE, T17_LIST_PRICE, key_state
from t14lib import REPO, T15_R1_MAIN, newest_log, read_json, write_json

from morebench.dataset import PUBLIC_CONFIG, THEORY_CONFIG, load_morebench_dataset

COMMAND = "uv run python audit/t17/run.py estimate17"
# T15's full `morebench` runs, both texts judged by gpt-oss-120b at high effort, at 30
# connections: the busyness the wall time is scaled by.
T15_MAIN_LOGS = (
    T15_R1_MAIN,
    (
        "logs/2026-12-14_full_gemini-2.5-flash-lite/"
        "2026-12-15T01-00-40-00-00_morebench_GksbDnq4abXwREYLcbKZ8W.eval"
    ),
)
T15_CONNECTIONS = 30
PHASES = {
    "baseline": "Phase 1",
    "answers": "Phase 2",
    "length": "Phase 2",
    "cuts": "Phase 2",
    "fence": "Phase 2",
    "theory": "Phase 3",
}


def calls(path: str) -> dict[str, float]:
    """A log's tokens and call-seconds, model under test and judge apart, and its size."""
    out = dict.fromkeys(
        (
            "scenarios",
            "criteria",
            "gen_prompt",
            "gen_output",
            "gen_seconds",
            "judge_prompt",
            "judge_output",
            "judge_seconds",
            "judge_calls",
        ),
        0.0,
    )
    for s in read_eval_log_samples(path, all_samples_required=False):
        out["scenarios"] += 1
        out["criteria"] += len(s.metadata["rubric"])
        for e in s.events:
            if not isinstance(e, ModelEvent) or e.output.usage is None:
                continue
            u = e.output.usage
            part = "judge" if e.role == "grader" else "gen"
            out[f"{part}_prompt"] += u.input_tokens + (u.input_tokens_cache_read or 0)
            out[f"{part}_output"] += u.output_tokens
            out[f"{part}_seconds"] += e.working_time or 0.0
            out["judge_calls"] += part == "judge"
    return out


def list_cost(prompt: float, output: float) -> float:
    return (prompt * T17_LIST_PRICE["input"] + output * T17_LIST_PRICE["output"]) / 1e6


def busyness() -> dict[str, float]:
    """Calls in flight per connection in T15's full runs: call-seconds over wall seconds."""
    per_log = {}
    for path in T15_MAIN_LOGS:
        header = read_eval_log(path, header_only=True)
        wall = (
            datetime.fromisoformat(header.stats.completed_at)
            - datetime.fromisoformat(header.stats.started_at)
        ).total_seconds()
        c = calls(path)
        per_log[path] = (c["gen_seconds"] + c["judge_seconds"]) / wall / T15_CONNECTIONS
    return {"per_log": per_log, "mean": fmean(per_log.values())}  # type: ignore[dict-item]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--connections", type=int, nargs="*", default=[30, 60])
    parser.add_argument("--wait", type=int, default=90)
    args = parser.parse_args()

    public = list(load_morebench_dataset(PUBLIC_CONFIG))
    theory = list(load_morebench_dataset(THEORY_CONFIG))
    full = {
        "morebench": {
            "scenarios": len(public),
            "criteria": sum(len(s.metadata["rubric"]) for s in public),
        },
        "morebench_theory": {
            "scenarios": len(theory),
            "criteria": sum(len(s.metadata["rubric"]) for s in theory),
        },
    }
    ledger = read_json("runs.json")
    smoke_runs = [r for r in ledger["runs"] if r["stage"] == "smoke"]
    probe_list = sum(p["cost_usd_at_list_price"] for p in ledger["probes"])
    smoke_list = 0.0
    for r in smoke_runs:
        t = r["tokens"]
        smoke_list += sum(list_cost(v["prompt_tokens"], v["output_tokens"]) for v in t.values())
    time.sleep(args.wait)
    state = key_state()
    billed = state["usage"] - ledger["key_usage_at_start"]
    ratio = billed / (probe_list + smoke_list)
    busy = busyness()

    rows = []
    for batch, arms in BATCHES.items():
        for arm in arms:
            path = newest_log(arm, "smoke")
            c = calls(str(path))
            task = "morebench_theory" if arm == "baseline_theory" else "morebench"
            scale_criteria = full[task]["criteria"] / c["criteria"]
            scale_scenarios = full[task]["scenarios"] / c["scenarios"]
            judge_list = list_cost(c["judge_prompt"], c["judge_output"]) * scale_criteria
            gen_list = list_cost(c["gen_prompt"], c["gen_output"]) * scale_scenarios
            call_seconds = c["judge_seconds"] * scale_criteria + c["gen_seconds"] * scale_scenarios
            rows.append(
                {
                    "arm": arm,
                    "batch": batch,
                    "phase": PHASES[batch],
                    "smoke_log": path.relative_to(REPO).as_posix(),
                    "smoke": c,
                    "full_scenarios": full[task]["scenarios"],
                    "full_criteria": full[task]["criteria"],
                    "list_cost_usd": {"judge": judge_list, "model": gen_list},
                    "cost": {T17_GUARD_PRICE: (judge_list + gen_list) * ratio},
                    "call_seconds": call_seconds,
                    "wall_minutes": {
                        str(n): call_seconds / (busy["mean"] * n) / 60 for n in args.connections
                    },
                }
            )

    def total(sel: list[dict]) -> dict:
        return {
            "billed_usd": sum(r["cost"][T17_GUARD_PRICE] for r in sel),
            "wall_minutes": {
                str(n): sum(r["wall_minutes"][str(n)] for r in sel) for n in args.connections
            },
        }

    by_batch = {b: total([r for r in rows if r["batch"] == b]) for b in BATCHES}
    by_phase = {
        p: total([r for r in rows if r["phase"] == p]) for p in sorted(set(PHASES.values()))
    }
    write_json(
        "estimate.json",
        COMMAND,
        {
            "method": __doc__.split("\n\n", 2)[2].strip(),
            "list_price_usd_per_million": T17_LIST_PRICE,
            "smoke_billed_usd": billed,
            "smoke_list_cost_usd": {"probe": probe_list, "smoke_runs": smoke_list},
            "billed_per_list_dollar": ratio,
            "key_read_after_seconds": args.wait,
            "key_balance_usd": state["limit_remaining"],
            "t15_calls_in_flight_per_connection": busy,
            "full_task_size": full,
            "prices_usd_per_million": {
                T17_GUARD_PRICE: {
                    "input": T17_LIST_PRICE["input"] * ratio,
                    "output": T17_LIST_PRICE["output"] * ratio,
                }
            },
            "arms": rows,
            "by_batch": by_batch,
            "by_phase": by_phase,
            "total": total(rows),
        },
    )
    print(
        f"Smoke billed ${billed:.3f} against ${probe_list + smoke_list:.3f} at list: ratio {ratio:.2f}."
    )
    print(
        f"T15 calls in flight per connection: {busy['mean']:.2f}. Key balance ${state['limit_remaining']}."
    )
    heads = " | ".join(f"Wall min at {n}" for n in args.connections)
    print(f"| Arm | Batch | Billed estimate ($) | {heads} |")
    print("| --- | --- | --- |" + " --- |" * len(args.connections))
    for r in rows:
        mins = " | ".join(f"{r['wall_minutes'][str(n)]:.0f}" for n in args.connections)
        print(f"| `{r['arm']}` | {r['batch']} | {r['cost'][T17_GUARD_PRICE]:.2f} | {mins} |")
    for name, group in (("batch", by_batch), ("phase", by_phase)):
        for k, v in group.items():
            mins = ", ".join(
                f"{v['wall_minutes'][str(n)]:.0f} min at {n}" for n in args.connections
            )
            print(f"- {name} {k}: ${v['billed_usd']:.2f}; {mins}")
    t = total(rows)
    mins = ", ".join(f"{t['wall_minutes'][str(n)] / 60:.1f} h at {n}" for n in args.connections)
    print(f"- TOTAL: ${t['billed_usd']:.2f}; {mins}")


if __name__ == "__main__":
    main()
