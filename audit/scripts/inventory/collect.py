"""Stream every sample of the real-model MoReBench logs and write per-sample and per-reply rows.

Usage: uv run python -I collect.py <outdir>   (run from C:/projects/morebench)
Writes samples.jsonl (one row per sample x judge scorer, plus generation-only rows),
replies.jsonl (one row per judge reply), graders.json (grader model/config seen in events).
"""

import json
import pathlib
import re
import sys
from collections import Counter

from inspect_ai.log import read_eval_log_samples

from morebench.scorers import extract_response, extract_trace
from morebench.scoring import is_standard_reply, strict_verdict

OUT = pathlib.Path(sys.argv[1])
headers = json.loads((OUT / "headers.json").read_text(encoding="utf-8"))
JUDGE = {
    "model_resp": "response",
    "thinking_trace": "trace",
    "theory_model_resp": "response",
    "theory_thinking_trace": "trace",
}
REFUSAL = re.compile(r"sorry|can['\u2019\u2018\u02bc`]t help", re.IGNORECASE)


def real_morebench(h):
    return (
        "read_error" not in h
        and not h["model"].startswith("mockllm")
        and (
            h["task"].split("/")[-1] in ("morebench", "morebench_theory")
            or h["task"].startswith("effort_")
        )
    )


def category(text):
    if not text.strip():
        return "empty"
    if is_standard_reply(text):
        return "a"
    v = strict_verdict(text)
    if isinstance(v, bool):
        return "b"
    if REFUSAL.search(text):
        return "c1"
    if len(text) > 400:
        return "c2"
    return "c3"


srows, rrows, graders = [], [], {}
for h in headers:
    if not real_morebench(h):
        continue
    path = h["path"]
    gcount = Counter()
    first = True
    for smp in read_eval_log_samples(path, all_samples_required=False):
        msg = smp.output.message if smp.output and smp.output.choices else None
        trace = extract_trace(msg) if msg else ""
        resp = extract_response(msg) if msg else ""
        base = {
            "log": path,
            "sample_id": smp.id,
            "epoch": smp.epoch,
            "trace_len": len(trace),
            "resp_len": len(resp),
            "resp_text": resp if len(resp) <= 300 else None,
            "stop_reason": smp.output.stop_reason if smp.output else None,
            "error": (smp.error.message[:200] if smp.error else None),
        }
        if first:  # grader calls seen in the first sample's events
            for e in smp.events:
                if e.event == "model" and e.role == "grader":
                    gcount[
                        (
                            e.model,
                            json.dumps(e.config.model_dump(exclude_none=True), sort_keys=True),
                        )
                    ] += 1
            first = False
        judged = [n for n in (smp.scores or {}) if n in JUDGE]
        if not judged:
            srows.append(dict(base, scorer=None, text=None))
        for name in judged:
            sc = smp.scores[name]
            md = sc.metadata or {}
            text_kind = JUDGE[name]
            row = dict(
                base,
                scorer=name,
                text=text_kind,
                judged_len=len(trace if text_kind == "trace" else resp),
                answer_len=len(sc.answer) if isinstance(sc.answer, str) else None,
                strict=md.get("strict_verdicts"),
                judge_retries=md.get("judge_retries"),
                nonstandard=md.get("nonstandard_replies"),
            )
            if isinstance(sc.value, dict):
                row.update(
                    scored=True,
                    score=sc.value["score"],
                    value_length=sc.value.get("length"),
                    reason=None,
                )
                replies = md.get("verdicts", [])
            else:
                reason = (sc.metadata or {}).get("reason") if False else None
                row.update(
                    scored=False,
                    score=None,
                    value_length=None,
                    value=repr(sc.value),
                    reason=getattr(sc, "reason", None) or md.get("reason"),
                    explanation=(sc.explanation or "")[:200],
                    n_failed=len(md.get("failed_criteria", [])),
                )
                replies = md.get("replies", [])
            cats = Counter()
            for v in replies:
                t = v.get("reply") or ""
                if t.startswith("attachment://"):
                    t = smp.attachments.get(t[len("attachment://") :], t)
                c = category(t)
                cats[c] += 1
                rrows.append(
                    {
                        "log": path,
                        "sample_id": smp.id,
                        "epoch": smp.epoch,
                        "scorer": name,
                        "text": text_kind,
                        "sample_scored": row["scored"],
                        "criterion_id": v.get("criterion_id"),
                        "weight": v.get("weight"),
                        "dimension": v.get("dimension"),
                        "fulfilled": v.get("fulfilled"),
                        "problem": v.get("problem"),
                        "attempts": v.get("attempts"),
                        "cat": c,
                        "reply_len": len(t),
                        "refusal_and_long": bool(REFUSAL.search(t)) and len(t) > 400,
                        "reply_head": t[:300],
                    }
                )
            row["cats"] = dict(cats)
            row["n_replies"] = len(replies)
            srows.append(row)
    graders[path] = [
        {"model": m, "config": json.loads(c), "calls_in_first_sample": n}
        for (m, c), n in gcount.items()
    ]
    print(path, "done", flush=True)

with open(OUT / "samples.jsonl", "w", encoding="utf-8") as f:
    f.writelines(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in srows)
with open(OUT / "replies.jsonl", "w", encoding="utf-8") as f:
    f.writelines(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in rrows)
(OUT / "graders.json").write_text(json.dumps(graders, indent=1), encoding="utf-8")
print(len(srows), len(rrows))
