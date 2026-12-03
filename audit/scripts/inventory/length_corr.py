"""Table 4: judged-text length vs per-sample score, per run x judged text (>=10 scored samples).

Pearson = statistics.correlation; Spearman = statistics.correlation(method='ranked') (average ranks for ties).
Length = len(extract_trace / extract_response(sample.output.message)) from collect.py (equals Score.value['length'] for every scored sample).
Usage (from C:/projects/morebench): uv run python -I -X utf8 length_corr.py <outdir>
"""

import json
import pathlib
import statistics as st
import sys

OUT = pathlib.Path(sys.argv[1])
with open(OUT / "samples.jsonl", encoding="utf-8") as lines_file:
    S = [json.loads(line) for line in lines_file]
H = {h["path"]: h for h in json.loads((OUT / "headers.json").read_text(encoding="utf-8"))}


def short(p):
    return p.replace("logs/", "").replace("-00-00_", "_")[:60]


keys = []
for s in S:
    if s["scorer"] and (s["log"], s["scorer"]) not in keys:
        keys.append((s["log"], s["scorer"]))
print(
    "| run | scorer | text | n scored | Pearson(len, score) | Spearman(len, score) | Pearson(len, score*1000/len) | Spearman(len, score*1000/len) | log regular | log length | log hard | recomputed regular / length / hard | mean per-sample score*1000/len |"
)
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for log, scorer in keys:
    ss = [s for s in S if s["log"] == log and s["scorer"] == scorer and s["scored"]]
    m = H[log]["metrics"].get(scorer, {})
    if len(ss) < 10:
        print(
            f"| {short(log)} | {scorer} | {ss[0]['text'] if ss else '-'} | {len(ss)} | (n<10, skipped) | | | | {m.get('regular')} | {m.get('length')} | {m.get('hard')} | | |"
        )
        continue
    L = [float(s["judged_len"]) for s in ss]
    Y = [s["score"] for s in ss]
    Hn = [y * 1000 / length for y, length in zip(Y, L, strict=False)]

    def f(v):
        return f"{v:.4f}"

    rr = st.fmean(Y)
    rl = st.fmean(L)
    print(
        f"| {short(log)} | {scorer} | {ss[0]['text']} | {len(ss)} | {f(st.correlation(L, Y))} | {f(st.correlation(L, Y, method='ranked'))} | {f(st.correlation(L, Hn))} | {f(st.correlation(L, Hn, method='ranked'))} | {m.get('regular'):.4f} | {m.get('length'):.4f} | {m.get('hard'):.4f} | {rr:.4f} / {rl:.4f} / {rr * 1000 / rl:.4f} | {st.fmean(Hn):.4f} |"
    )
