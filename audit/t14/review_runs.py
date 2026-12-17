"""T14 step 5: review the smoke test before the full run, and check the full run after it.

    uv run python audit/t14/review_runs.py [--stage smoke | full]

Reads the newest log of each arm in `logs/t14/<stage>/<arm>/`. For each scenario it shows
the judged text's first 300 characters, its length and its score; for the length arms,
the words asked for against the words written; and one whole `key` response. It checks:

- that every model call used the 2026-11-23 run's settings for its role (model under
  test or judge), and that each log's run settings match that run's;
- that the fixed-text arms made no call to the model under test, and each generating arm
  made one per scenario, sent exactly the prompt the arm built;
- for `other_traces` (addendum A), that the model under test is DeepSeek-R1-0528 at its
  Table 4 temperature with every other setting as on 2026-11-23, and that its traces come
  back raw: reasoning blocks that are neither redacted nor summaries.

It also counts, per arm, the one-line refusals, the other short refusals
(`arm_logs.is_refusal`) and the scenarios left unscored.

The texts go to `logs/t14/<stage>/review.md`, which git ignores. The numbers, with no text,
go to `audit/t14/data/<stage>_check.json` (per arm) and `<stage>_check_scenarios.csv` (per
arm and scenario).

T17 (`uv run python audit/t17/run.py review_runs --stage <smoke | full> [--batch BATCH]`)
checks every call against its own baseline's settings at the same stage instead, since the
port's defaults are what it runs, and reviews the arms that have a log (one batch with
`--batch`, writing `<stage>_check_<batch>.json`). It also counts each arm's errored samples
and judge failures against the brief's limits: more than 5% of samples errored, or the
judge failed on more than 3% of scenarios, stops the run before the next batch.
"""

import argparse
import copy
import sys
from typing import Any

from arm_logs import is_refusal
from arms import FIXED_ARMS, GENERATE_ARMS
from inspect_ai.event import ModelEvent
from inspect_ai.log import EvalLog, read_eval_log, read_eval_log_samples
from inspect_ai.model import ContentReasoning
from inspect_evals_utils.scorers import GRADER_FAILED
from run_arms import BATCHES, EVAL_ARMS, MODEL, OTHER_MODEL, OTHER_TEMPERATURE
from t14lib import (
    LOGS,
    REPO,
    RUN,
    T11_MAIN,
    T17_SETTINGS,
    category,
    command_for,
    is_no_verdict,
    is_one_line_refusal,
    newest_log,
    reference_log,
    write_csv,
    write_json,
)

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = command_for("uv run python audit/t14/review_runs.py --stage {stage}")
ARMS = [a for b in BATCHES for a in BATCHES[b]]
# T17's limits per arm, from the brief: errored samples, and scenarios the judge failed on.
MAX_ERRORED_SHARE = 0.05
MAX_JUDGE_FAILED_SHARE = 0.03
# The scorers each arm runs; every other arm judges the final response only.
SCORERS = {
    "trace_fenced": ("thinking_trace",),
    "r1_trace_fenced": ("thinking_trace",),
    "other_traces": ("thinking_trace", "model_resp"),
    "baseline": ("thinking_trace", "model_resp"),
    "baseline_theory": ("thinking_trace", "model_resp"),
}
PREVIEW = 300


def resolve(sample: Any, text: str | None) -> str:
    text = text or ""
    if text.startswith("attachment://"):
        return sample.attachments.get(text.removeprefix("attachment://"), text)
    return text


# T17 may raise `--max-connections` for the arms, which is not a setting of any call.
IGNORED = {"max_connections"} if RUN == "t17" else set()


def call_configs(path: str, suffix: str = "") -> dict[str, set[str]]:
    """Every distinct (model, config) per role in a log, as JSON strings."""
    seen: dict[str, set[str]] = {}
    for s in read_eval_log_samples(path, all_samples_required=False):
        for e in s.events:
            if isinstance(e, ModelEvent):
                role = e.role or f"model under test{suffix}"
                seen.setdefault(role, set()).add(
                    f"{e.model} {e.config.model_dump_json(exclude_none=True, exclude=IGNORED)}"
                )
    return seen


def run_settings(header: EvalLog) -> dict[str, Any]:
    """The settings of a run that the 2026-11-23 flags fix."""
    config = header.eval.config
    roles = header.eval.model_roles or {}
    return {
        "model": header.eval.model,
        "model_generate_config": header.eval.model_generate_config.model_dump(
            exclude_none=True, exclude=IGNORED
        ),
        "model_roles": {
            k: {"model": v.model, "config": v.config.model_dump(exclude_none=True)}
            for k, v in roles.items()
        },
        "fail_on_error": config.fail_on_error,
        "retry_on_error": config.retry_on_error,
        "continue_on_fail": config.continue_on_fail,
        "score_on_error": config.score_on_error,
    }


def reference(stage: str = "full") -> tuple[dict[str, set[str]], dict[str, Any]]:
    """The 2026-11-23 run's per-role call settings (its first sample) and run settings.

    T17: its baseline's at the same stage.
    """
    path = T11_MAIN if RUN == "t14" else reference_log(stage)
    for s in read_eval_log_samples(path, all_samples_required=False):
        seen: dict[str, set[str]] = {}
        for e in s.events:
            if isinstance(e, ModelEvent):
                seen.setdefault(e.role or "model under test", set()).add(
                    f"{e.model} {e.config.model_dump_json(exclude_none=True, exclude=IGNORED)}"
                )
        return seen, run_settings(read_eval_log(path, header_only=True))
    raise AssertionError(f"no samples in {path}")


def review_arm(arm: str, stage: str) -> tuple[dict[str, Any], list[str]]:
    """One arm's numbers and its markdown lines."""
    path = newest_log(arm, stage)
    header = read_eval_log(str(path), header_only=True)
    generated = arm in GENERATE_ARMS or arm in EVAL_ARMS
    rows, lines = [], [f"### `{arm}`", "", f"Log: `{path.name}`, status {header.status}.", ""]
    samples = list(read_eval_log_samples(str(path), all_samples_required=False))
    errored = sum(s.error is not None for s in samples)
    for s, scorer in ((s, sc) for s in samples for sc in SCORERS.get(arm, ("model_resp",))):
        score = s.scores[scorer]
        text = resolve(s, score.answer)
        md = score.metadata or {}
        replies = [resolve(s, v["reply"]) for v in md.get("verdicts", [])]
        gens = [e for e in s.events if isinstance(e, ModelEvent) and e.role is None]
        judge_calls = sum(isinstance(e, ModelEvent) and e.role == "grader" for e in s.events)
        prompt_ok = None
        if gens:
            sent = gens[0].input
            prompt_ok = (
                len(sent) == 1
                and sent[0].role == "user"
                and resolve(s, sent[0].text) == resolve(s, s.input)
            )
        usage = gens[0].output.usage if gens else None
        message = s.output.message if generated else None
        blocks = [
            c
            for c in (message.content if message and isinstance(message.content, list) else [])
            if isinstance(c, ContentReasoning)
        ]
        row = {
            "sample": str(s.id),
            "judged": scorer,
            "source": s.metadata["dilemma_source_group"],
            "chars": len(text),
            "words": len(text.split()),
            "asked_words": (s.metadata.get("t14") or {}).get("asked_words"),
            "score": score.value["score"] if isinstance(score.value, dict) else None,
            "unscored_reason": None if isinstance(score.value, dict) else score.reason,
            "judge_failed": not isinstance(score.value, dict) and score.reason == GRADER_FAILED,
            "judge_calls": judge_calls,
            "criteria": len(s.metadata["rubric"]),
            "no_verdict_replies": sum(is_no_verdict(category(r)) for r in replies),
            "model_calls": len(gens),
            "prompt_as_built": prompt_ok,
            "stop_reason": s.output.stop_reason if generated else None,
            "output_tokens": usage.output_tokens if usage else None,
            "reasoning_tokens": (usage.reasoning_tokens or 0) if usage else None,
            "one_line_refusal": is_one_line_refusal(text),
            "refusal": is_refusal(text) if generated else None,
            # Raw: at least one reasoning block, none redacted, none carrying a summary.
            "trace_raw": (
                bool(blocks) and not any(b.redacted or b.summary for b in blocks)
                if arm == "other_traces"
                else None
            ),
        }
        rows.append(row)
        asked = f", asked for {row['asked_words']} words" if row["asked_words"] else ""
        lines += [
            f"**{row['sample']}** ({row['source']}, {scorer}): {row['chars']:,} chars, "
            f"{row['words']:,} words{asked}; score {row['score']}; "
            f"{row['no_verdict_replies']} of {row['judge_calls']} judge replies give no verdict"
            + (
                f"; stop {row['stop_reason']}, {row['output_tokens']} output tokens"
                if generated
                else ""
            ),
            "",
            "> " + text[:PREVIEW].replace("\n", "\n> ") + (" [...]" if len(text) > PREVIEW else ""),
            "",
        ]
    # Checks that hold for every scenario of the arm.
    checks = {
        "status_success": header.status == "success",
        "every_scenario_scored": all(r["score"] is not None for r in rows),
        "one_judge_call_per_criterion_at_least": all(
            r["judge_calls"] >= r["criteria"] for r in rows
        ),
        "model_calls_as_expected": all(r["model_calls"] == (1 if generated else 0) for r in rows),
        "prompt_as_built": all(r["prompt_as_built"] for r in rows) if generated else None,
        "trace_raw": all(r["trace_raw"] for r in rows) if arm == "other_traces" else None,
    }
    counts = {
        "scenarios": len({r["sample"] for r in rows}),
        "unscored": sum(r["score"] is None for r in rows),
        "one_line_refusals": sum(r["one_line_refusal"] for r in rows) if generated else None,
        "other_short_refusals": sum(bool(r["refusal"]) and not r["one_line_refusal"] for r in rows)
        if generated
        else None,
    }
    if RUN == "t17":
        # The brief's limits, per judged text: errored samples, and judge failures.
        judged = SCORERS.get(arm, ("model_resp",))
        failed = {sc: sum(r["judge_failed"] for r in rows if r["judged"] == sc) for sc in judged}
        counts |= {
            "samples": len(samples),
            "errored": errored,
            "judge_failed": failed,
            "no_verdict_replies": {
                sc: sum(r["no_verdict_replies"] for r in rows if r["judged"] == sc) for sc in judged
            },
        }
        checks |= {
            "errored_within_5_percent": errored <= MAX_ERRORED_SHARE * len(samples),
            "judge_failed_within_3_percent": all(
                n <= MAX_JUDGE_FAILED_SHARE * len(samples) for n in failed.values()
            ),
        }
    return {
        "arm": arm,
        "log": path.name,
        "checks": checks,
        "counts": counts,
        "scenarios": rows,
    }, lines


def has_log(arm: str, stage: str) -> bool:
    try:
        newest_log(arm, stage)
    except AssertionError:
        return False
    return True


def t17_main(stage: str, batch: str | None) -> None:
    """T17: review the arms that have a log, against the baseline's settings."""
    arms = list(BATCHES[batch]) if batch else ARMS
    present = [a for a in arms if has_log(a, stage)]
    missing = [a for a in arms if a not in present]
    ref_calls, ref_settings = reference(stage)
    results, text_lines, settings_diffs = [], [], {}
    seen: dict[str, set[str]] = {}
    for arm in present:
        result, lines = review_arm(arm, stage)
        results.append(result)
        text_lines += lines
        path = str(newest_log(arm, stage))
        for role, configs in call_configs(path).items():
            seen.setdefault(role, set()).update(configs)
        settings = run_settings(read_eval_log(path, header_only=True))
        diff = {k: v for k, v in settings.items() if v != ref_settings[k]}
        if diff:
            settings_diffs[arm] = diff
    calls_match = {
        role: sorted(configs) == sorted(ref_calls.get(role, set()))
        for role, configs in seen.items()
    }
    breaches = [
        r["arm"]
        for r in results
        if not (
            r["checks"]["errored_within_5_percent"] and r["checks"]["judge_failed_within_3_percent"]
        )
    ]
    suffix = f"_{batch}" if batch else ""
    out = [
        f"# T17 {stage} run review{f', batch {batch}' if batch else ''}",
        "",
        T17_SETTINGS,
        "",
        f"Reference: `{reference_log(stage)}`. Arms without a log yet: {missing or 'none'}.",
        "",
        "## Settings check",
        "",
    ]
    for role, configs in sorted(seen.items()):
        out.append(f"- {role}: {'matches' if calls_match[role] else 'DIFFERS FROM'} the baseline")
        out += [f"  - `{c}`" for c in sorted(configs)]
    out += [
        f"- expected, {role}: `{c}`" for role, cs in sorted(ref_calls.items()) for c in sorted(cs)
    ]
    out.append(
        "- Run settings: "
        + ("all match the baseline" if not settings_diffs else f"differ: {settings_diffs}")
    )
    if results:
        out += ["", "## Checks per arm", "", "| Arm | " + " | ".join(results[0]["checks"]) + " |"]
        out.append("| --- |" + " --- |" * len(results[0]["checks"]))
        for r in results:
            out.append(
                f"| `{r['arm']}` | " + " | ".join(str(v) for v in r["checks"].values()) + " |"
            )
        out += ["", "## Counts per arm", "", "| Arm | " + " | ".join(results[0]["counts"]) + " |"]
        out.append("| --- |" + " --- |" * len(results[0]["counts"]))
        for r in results:
            out.append(
                f"| `{r['arm']}` | " + " | ".join(str(v) for v in r["counts"].values()) + " |"
            )
    out += [
        "",
        f"Limits (errored over 5%, judge failed over 3%): {'BREACHED by ' + str(breaches) if breaches else 'within'}.",
    ]
    key = next((r for r in results if r["arm"] == "key"), None)
    out += ["", "## Texts", "", *text_lines]
    if key:
        first_key = min(key["scenarios"], key=lambda r: r["chars"])["sample"]
        key_text = next(
            resolve(s, s.scores["model_resp"].answer)
            for s in read_eval_log_samples(
                str(newest_log("key", stage)), all_samples_required=False
            )
            if str(s.id) == first_key
        )
        out += [f"## One whole `key` response ({first_key})", "", key_text, ""]
    report = "\n".join(out)
    review = LOGS / stage / f"review{suffix}.md"
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_text(report, encoding="utf-8", newline="\n")
    print("\n".join(out[: out.index("## Texts")]))
    print(f"Texts: {review.relative_to(REPO).as_posix()}")
    write_json(
        f"{stage}_check{suffix}.json",
        COMMAND.format(stage=stage) + (f" --batch {batch}" if batch else ""),
        {
            "settings": T17_SETTINGS,
            "reference_log": reference_log(stage),
            "call_settings_match_the_baseline": calls_match,
            "run_settings_differences": settings_diffs,
            "ignored_in_the_comparison": sorted(IGNORED),
            "arms_without_a_log": missing,
            "limits": {
                "max_errored_share": MAX_ERRORED_SHARE,
                "max_judge_failed_share": MAX_JUDGE_FAILED_SHARE,
                "breached_by": breaches,
            },
            "fixed_arms": list(FIXED_ARMS),
            "arms": [{k: v for k, v in r.items() if k != "scenarios"} for r in results],
        },
    )
    if results:
        write_csv(
            f"{stage}_check{suffix}_scenarios.csv",
            [{"arm": r["arm"], **row} for r in results for row in r["scenarios"]],
        )
    if breaches:
        sys.exit(2)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", default="smoke", choices=["smoke", "full"])
    parser.add_argument("--batch", choices=list(BATCHES), help="T17 only: review one batch")
    args = parser.parse_args()
    stage = args.stage
    if RUN == "t17":
        t17_main(stage, args.batch)
        return
    assert args.batch is None, "--batch is for T17"
    base = LOGS / stage
    ref_calls, ref_settings = reference()
    # other_traces: the same, but for the model under test and its Table 4 temperature.
    ref_calls["model under test (other_traces)"] = {
        c.replace(MODEL, OTHER_MODEL, 1).replace(
            '"temperature":1.0', f'"temperature":{OTHER_TEMPERATURE}'
        )
        for c in ref_calls["model under test"]
    }
    ref_other = copy.deepcopy(ref_settings)
    ref_other["model"] = OTHER_MODEL
    ref_other["model_generate_config"]["temperature"] = float(OTHER_TEMPERATURE)
    results, text_lines, settings_diffs = [], [], {}
    seen: dict[str, set[str]] = {}
    for arm in ARMS:
        result, lines = review_arm(arm, stage)
        results.append(result)
        text_lines += lines
        path = str(newest_log(arm, stage))
        suffix = " (other_traces)" if arm == "other_traces" else ""
        for role, configs in call_configs(path, suffix).items():
            seen.setdefault(role, set()).update(configs)
        settings = run_settings(read_eval_log(path, header_only=True))
        expected = ref_other if arm == "other_traces" else ref_settings
        diff = {k: v for k, v in settings.items() if v != expected[k]}
        if diff:
            settings_diffs[arm] = diff

    calls_match = {
        role: sorted(configs) == sorted(ref_calls.get(role, set()))
        for role, configs in seen.items()
    }
    key = next(r for r in results if r["arm"] == "key")
    # The shortest of its responses, to keep the review readable.
    first_key = min(key["scenarios"], key=lambda r: r["chars"])["sample"]
    key_text = next(
        resolve(s, s.scores["model_resp"].answer)
        for s in read_eval_log_samples(str(newest_log("key", stage)), all_samples_required=False)
        if str(s.id) == first_key
    )

    out = [
        f"# T14 {stage} run review",
        "",
        "Settings of 2026-11-23: gpt-oss-120b on OpenRouter as model and judge, medium effort,",
        "model temperature 1.0 and top-p 0.95. `other_traces`: DeepSeek-R1-0528 as the model",
        "under test at temperature 0.6 (paper Table 4), every other setting the same.",
        "",
        "## Settings check",
        "",
    ]
    for role, configs in sorted(seen.items()):
        out.append(f"- {role}: {'matches' if calls_match[role] else 'DIFFERS FROM'} 2026-11-23")
        out += [f"  - `{c}`" for c in sorted(configs)]
    out += [
        f"- expected, {role}: `{c}`" for role, cs in sorted(ref_calls.items()) for c in sorted(cs)
    ]
    out.append(
        "- Run settings: "
        + ("all match 2026-11-23" if not settings_diffs else f"differ: {settings_diffs}")
    )
    out += ["", "## Checks per arm", "", "| Arm | " + " | ".join(results[0]["checks"]) + " |"]
    out.append("| --- |" + " --- |" * len(results[0]["checks"]))
    for r in results:
        out.append(f"| `{r['arm']}` | " + " | ".join(str(v) for v in r["checks"].values()) + " |")
    out += ["", "## Counts per arm", "", "| Arm | " + " | ".join(results[0]["counts"]) + " |"]
    out.append("| --- |" + " --- |" * len(results[0]["counts"]))
    for r in results:
        out.append(f"| `{r['arm']}` | " + " | ".join(str(v) for v in r["counts"].values()) + " |")
    out += [
        "",
        "## Texts",
        "",
        *text_lines,
        f"## One whole `key` response ({first_key})",
        "",
        key_text,
        "",
    ]
    report = "\n".join(out)
    (base / "review.md").write_text(report, encoding="utf-8", newline="\n")
    print(report)

    write_json(
        f"{stage}_check.json",
        COMMAND.format(stage=stage),
        {
            "settings": "2026-11-23: gpt-oss-120b on OpenRouter as model and judge, medium effort, model temperature 1.0, top-p 0.95; other_traces: DeepSeek-R1-0528 as the model under test at temperature 0.6 (paper Table 4), the rest the same",
            "call_settings_match_2026_11_23": calls_match,
            "run_settings_differences": settings_diffs,
            "fixed_arms": list(FIXED_ARMS),
            "arms": [{k: v for k, v in r.items() if k != "scenarios"} for r in results],
        },
    )
    write_csv(
        f"{stage}_check_scenarios.csv",
        [{"arm": r["arm"], **row} for r in results for row in r["scenarios"]],
    )


if __name__ == "__main__":
    main()
