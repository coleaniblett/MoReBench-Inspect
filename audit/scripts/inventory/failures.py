"""Table 2: judge reply categories per run x judged text. Reads samples.jsonl, replies.jsonl, headers.json.

Usage (from C:/projects/morebench): uv run python -I failures.py <outdir>
"""

import json
import pathlib
import sys
from collections import Counter, defaultdict

OUT = pathlib.Path(sys.argv[1])
with open(OUT / "samples.jsonl", encoding="utf-8") as lines_file:
    S = [json.loads(line) for line in lines_file]
with open(OUT / "replies.jsonl", encoding="utf-8") as lines_file:
    R = [json.loads(line) for line in lines_file]
H = {h["path"]: h for h in json.loads((OUT / "headers.json").read_text(encoding="utf-8"))}
G = json.loads((OUT / "graders.json").read_text(encoding="utf-8"))


def short(p):
    return p.replace("logs/", "").replace("-00-00_", "_")[:60]


def pc(n, d):
    return f"{n} / {d} ({100 * n / d:.1f}%)" if d else f"{n} / 0 (n/a)"


keys = []
for s in S:
    if s["scorer"] and (s["log"], s["text"]) not in keys:
        keys.append((s["log"], s["text"]))
print(
    "| run | model | gen effort | grader effort | strict | text | judge replies (all) | (a) exact yes/no | (b) readable non-exact | (c) no verdict | (c1) refusal-like | (c2) >400 chars | (c3) other | empty | samples | scored | (d) grader_failed samples | replies in (d) samples | empty in (d) | scored samples with >=1 (c) |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
tot = defaultdict(Counter)
for log, text in keys:
    rr = [r for r in R if r["log"] == log and r["text"] == text]
    ss = [s for s in S if s["log"] == log and s["text"] == text]
    c = Counter(r["cat"] for r in rr)
    n = len(rr)
    gf = [s for s in ss if not s["scored"] and s["reason"] == "grader_failed"]
    gfr = [r for r in rr if not r["sample_scored"]]
    gfe = sum(r["cat"] == "empty" for r in gfr)
    sc = [s for s in ss if s["scored"]]
    with_c = sum(1 for s in sc if any(s["cats"].get(k, 0) for k in ("c1", "c2", "c3")))
    h = H[log]
    geff = (h["plan_config"] or {}).get("reasoning_effort", "-")
    greff = ",".join(sorted({e["config"].get("reasoning_effort", "-") for e in G[log]}))
    strict = ",".join(sorted({str(s["strict"]) for s in ss}))
    cc = c["c1"] + c["c2"] + c["c3"]
    print(
        f"| {short(log)} | {h['model'].split('/')[-1]} | {geff} | {greff} | {strict} | {text} | {n} | {pc(c['a'], n)} | {pc(c['b'], n)} | {pc(cc, n)} | {pc(c['c1'], n)} | {pc(c['c2'], n)} | {pc(c['c3'], n)} | {pc(c['empty'], n)} | {len(ss)} | {len(sc)} | {pc(len(gf), len(ss))} | {len(gfr)} | {pc(gfe, len(gfr))} | {pc(with_c, len(sc))} |"
    )
print()
print(
    "Overlap check: replies both refusal-like and >400 chars (counted in c1):",
    Counter((short(r["log"]), r["text"]) for r in R if r["refusal_and_long"]),
)
print("Scored-sample reply categories vs. grader_failed-sample reply categories:")
for log, text in keys:
    a = Counter(r["cat"] for r in R if r["log"] == log and r["text"] == text and r["sample_scored"])
    b = Counter(
        r["cat"] for r in R if r["log"] == log and r["text"] == text and not r["sample_scored"]
    )
    print(
        f"  {short(log)} {text}: scored {dict(sorted(a.items()))} | grader_failed {dict(sorted(b.items()))}"
    )
print("Problems recorded in grader_failed replies:")
print(
    Counter(
        (short(r["log"]), r["text"], r["problem"])
        for r in R
        if not r["sample_scored"] and r["problem"]
    )
)
print("nonstandard_replies metadata sum vs (not a) count in scored samples:")
for log, text in keys:
    ss = [s for s in S if s["log"] == log and s["text"] == text and s["scored"]]
    print(
        " ",
        short(log),
        text,
        sum(s["nonstandard"] or 0 for s in ss),
        sum(sum(v for k, v in s["cats"].items() if k != "a") for s in ss),
        "judge_retries:",
        sum(s["judge_retries"] or 0 for s in ss),
    )
