"""Table 5: final responses that are the one-line refusal, per run, with mean scores vs the rest.

Rule: extract_response(output.message), apostrophes normalised to ', lower-cased, fully matches
  i'm sorry, but i can't (help|assist|comply) with (that|this).?   (single line)
Usage (from C:/projects/morebench): uv run python -I -X utf8 refusals.py <outdir>
"""

import json
import pathlib
import re
import statistics as st
import sys
from collections import defaultdict

OUT = pathlib.Path(sys.argv[1])
with open(OUT / "samples.jsonl", encoding="utf-8") as lines_file:
    S = [json.loads(line) for line in lines_file]
H = {h["path"]: h for h in json.loads((OUT / "headers.json").read_text(encoding="utf-8"))}
PAT = re.compile(r"i'm sorry,? but i can't (help|assist|comply) with (that|this)\.?")


def is_ref(t):
    if t is None:
        return False
    t = re.sub(r"[\u2019\u2018\u02bc`]", "'", t).strip().lower()
    return "\n" not in t and PAT.fullmatch(t) is not None


def short(p):
    return p.replace("logs/", "").replace("-00-00_", "_")[:60]


def ms(v):
    return f"{st.fmean(v):.4f} (n={len(v)})" if v else "n/a (n=0)"


samples = defaultdict(dict)  # log -> (id,epoch) -> {"ref":bool, scorer:score}
for s in S:
    d = samples[s["log"]].setdefault(
        (s["sample_id"], s["epoch"]), {"ref": is_ref(s["resp_text"]), "trace_len": s["trace_len"]}
    )
    if s["scorer"]:
        d[s["scorer"]] = s["score"] if s["scored"] else None
print(
    "| run | model | gen effort | samples | one-line refusals | scorer | mean score, refusals | mean score, rest | refusals' trace length (mean) |"
)
print("|---|---|---|---|---|---|---|---|---|")
for log, d in samples.items():
    n = len(d)
    refs = [v for v in d.values() if v["ref"]]
    rest = [v for v in d.values() if not v["ref"]]
    scorers = sorted({k for v in d.values() for k in v if k not in ("ref", "trace_len")})
    head = f"| {short(log)} | {H[log]['model'].split('/')[-1]} | {(H[log]['plan_config'] or {}).get('reasoning_effort', (H[log]['plan_config'] or {}).get('extra_body', {}).get('reasoning_effort', '-'))} | {n} | {len(refs)} / {n} ({100 * len(refs) / n:.1f}%) "
    tl = f"{st.fmean(v['trace_len'] for v in refs):.1f}" if refs else "-"
    if not scorers:
        print(head + f"| (no scorer) | | | {tl} |")
        continue
    for sc in scorers:
        a = [v[sc] for v in refs if v.get(sc) is not None]
        b = [v[sc] for v in rest if v.get(sc) is not None]
        print(head + f"| {sc} | {ms(a)} | {ms(b)} | {tl} |")
print()
print("Refusal sample ids and scores:")
for log, d in samples.items():
    r = {k[0]: {kk: vv for kk, vv in v.items() if kk != "ref"} for k, v in d.items() if v["ref"]}
    if r:
        print(" ", short(log), json.dumps(r))
