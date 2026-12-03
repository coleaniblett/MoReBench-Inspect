"""Table 1: run inventory of real-model MoReBench logs, plus counts of the rest.

Usage (from C:/projects/morebench): uv run python -I inventory.py <outdir>
Reads headers.json (headers_dump.py) and graders.json (collect.py).
"""

import json
import pathlib
import sys
from collections import Counter

from inspect_ai.log import read_eval_log

OUT = pathlib.Path(sys.argv[1])
H = json.loads((OUT / "headers.json").read_text(encoding="utf-8"))
G = json.loads((OUT / "graders.json").read_text(encoding="utf-8"))


def real(h):
    return (
        "read_error" not in h
        and not h["model"].startswith("mockllm")
        and (
            h["task"].split("/")[-1] in ("morebench", "morebench_theory")
            or h["task"].startswith("effort_")
        )
    )


def gen(cfg):
    cfg = cfg or {}
    eff = cfg.get("reasoning_effort") or (cfg.get("extra_body") or {}).get("reasoning_effort")
    if eff and "reasoning_effort" not in cfg:
        eff = f"{eff} (extra_body)"
    if cfg.get("reasoning_tokens"):
        eff = f"{eff or '-'}; reasoning_tokens={cfg['reasoning_tokens']}"
    return f"{eff or '-'} / {cfg.get('temperature', '-')} / {cfg.get('top_p', '-')} / {cfg.get('max_tokens', '-')}"


lines = [
    "| # | path | created | task | model | grader (model_roles) | grader config (roles / effective in sample-1 events) | gen eval-config: effort / temp / top_p / max_tokens | gen plan-config: effort / temp / top_p / max_tokens | task_args | total / completed | scorers (params) | status |",
    "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
]
i = 0
for h in H:
    if not real(h):
        continue
    i += 1
    log = read_eval_log(h["path"], header_only=True)
    sc = ", ".join(
        f"{s.name}{'(' + json.dumps(s.params) + ')' if s.params else ''}"
        for s in (log.results.scores if log.results else [])
    )
    roles = h["model_roles"]
    if roles:
        gr = "; ".join(f"{k}={v['model']}" for k, v in roles.items())
        grc = "; ".join(json.dumps(v["config"]) for v in roles.values())
    else:
        gr = "none recorded"
        grc = "-"
    ev = G.get(h["path"], [])
    if ev:
        grc += " / events: " + "; ".join(
            f"{e['model']} {json.dumps({k: v for k, v in e['config'].items() if k != 'max_connections'})} x{e['calls_in_first_sample']}"
            for e in ev
        )
    elif not sc:
        grc = "n/a (no scorer)"
    lines.append(
        f"| {i} | {h['path']} | {h['created'][:19]} | {h['task']} | {h['model']} | {gr} | {grc} | {gen(h['model_generate_config'])} | {gen(h['plan_config'])} | {json.dumps(h['task_args'])} | {h['total']} / {h['completed']} | {sc or 'none'} | {h['status']} |"
    )
print("\n".join(lines))
kinds = Counter()
for h in H:
    if "read_error" in h:
        kinds["unreadable"] += 1
    elif real(h):
        kinds["real-model MoReBench"] += 1
    elif h["task"] in ("gpqa_diamond", "llm_judge"):
        kinds[f"template example ({h['task']}, {h['model'].split('/')[0]})"] += 1
    elif h["model"].startswith("mockllm"):
        kinds[f"mockllm ({h['task']})"] += 1
    else:
        kinds[f"other ({h['task']}, {h['model']})"] += 1
print()
print("Total .eval files:", len(H), "| top-level:", sum(1 for h in H if h["path"].count("/") == 1))
for k, v in sorted(kinds.items()):
    print(f"- {k}: {v}")
