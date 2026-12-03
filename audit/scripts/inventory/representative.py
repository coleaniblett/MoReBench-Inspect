"""Table 3: representative failed judge outputs, with the judge's own reasoning from events.

Selection rules (deterministic):
 essay   = T7-small original run, trace, c2 reply whose length is nearest the run's c2 median (ties: first in file order)
 refusal = T11 main run, trace, first c1 reply exactly "I'm sorry, but I can't help with that."
 other   = effort-test original morebench run, trace, first c3 reply
 grader_failed = T11 theory run, trace, the empty reply in its one grader_failed sample
Usage (from C:/projects/morebench): uv run python -I -X utf8 representative.py <outdir>
"""

import json
import pathlib
import statistics
import sys

from inspect_ai.log import read_eval_log_sample
from inspect_ai.model import ContentReasoning

OUT = pathlib.Path(sys.argv[1])
with open(OUT / "replies.jsonl", encoding="utf-8") as lines_file:
    R = [json.loads(line) for line in lines_file]
T7 = "logs/t7-small/2026-11-17T18-34-48-00-00_morebench_LANjWwxwa7hCwD9S35pjdV.eval"
T11 = "logs/t11-parity/2026-11-23T19-19-14-00-00_morebench_EqAMnRY6QxLSWAS9zgt6qV.eval"
T11T = "logs/t11-parity/2026-11-23T19-19-14-00-00_morebench-theory_42Doc5eDim3TaKbg9AZwZ2.eval"
EFF = "logs/effort-test/2026-11-23T19-13-20-00-00_morebench_fVSFvnaRqwSQVTzxjdBm59.eval"
c2 = [r for r in R if r["log"] == T7 and r["text"] == "trace" and r["cat"] == "c2"]
med = statistics.median(r["reply_len"] for r in c2)
picks = {
    "essay": min(c2, key=lambda r: abs(r["reply_len"] - med)),
    "refusal": next(
        r
        for r in R
        if r["log"] == T11
        and r["text"] == "trace"
        and r["cat"] == "c1"
        and r["reply_head"] == "I\u2019m sorry, but I can\u2019t help with that."
    ),
    "other": next(r for r in R if r["log"] == EFF and r["text"] == "trace" and r["cat"] == "c3"),
    "grader_failed": next(
        r for r in R if r["log"] == T11T and not r["sample_scored"] and r["cat"] == "empty"
    ),
}
for kind, r in picks.items():
    smp = read_eval_log_sample(r["log"], r["sample_id"], r["epoch"], resolve_attachments=True)
    crit = next(c for c in smp.metadata["rubric"] if c["id"] == r["criterion_id"])
    # grader calls whose prompt names this criterion's title, in event order
    calls = []
    for e in smp.events:
        if e.event != "model" or e.role != "grader":
            continue
        prompt = "\n".join(m.text for m in e.input)
        if crit["title"] not in prompt:
            continue
        # the judge prompt also holds the judged text; require the title to be the criterion line
        out = e.output.message if e.output and e.output.choices else None
        reasoning = "".join(
            b.reasoning or b.summary or ""
            for b in (out.content if out and not isinstance(out.content, str) else [])
            if isinstance(b, ContentReasoning)
        )
        calls.append({"text": (out.text if out else ""), "reasoning": reasoning, "error": e.error})
    matching = (
        [c for c in calls if c["text"].strip() == "" if r["cat"] == "empty"]
        if r["cat"] == "empty"
        else [c for c in calls if c["text"][:300] == r["reply_head"]]
    )
    print(f"### {kind}")
    print(
        f"- log: {r['log']}\n- sample id: {r['sample_id']} (epoch {r['epoch']})\n- judged text: {r['text']} (scorer {r['scorer']})"
    )
    print(f"- criterion: {r['criterion_id']}, weight {r['weight']}, dimension {r['dimension']}")
    print(f"- criterion title (first 150): {crit['title'][:150]!r}")
    print(
        f"- category: {r['cat']}, reply length {r['reply_len']} chars, sample scored: {r['sample_scored']}, fulfilled (substring rule): {r['fulfilled']}, problem: {r['problem']}, attempts: {r['attempts']}"
    )
    print(f"- reply (first 300): {r['reply_head'][:300]!r}")
    print(
        f"- grader calls for this criterion in sample events: {len(calls)}; matching the recorded reply: {len(matching)}"
    )
    for i, c in enumerate(calls):
        print(
            f"  - call {i + 1}: reply len {len(c['text'])}, reasoning len {len(c['reasoning'])}, error {c['error']!r}; reasoning (first 200): {c['reasoning'][:200]!r}"
        )
    print()
