import json
import pathlib
import statistics
import sys
from collections import Counter

OUT = pathlib.Path(sys.argv[1])
with open(OUT / "replies.jsonl", encoding="utf-8") as lines_file:
    R = [json.loads(line) for line in lines_file]
for cat in ("c1", "c3"):
    c = Counter((r["log"].split("/")[1], r["reply_head"][:120]) for r in R if r["cat"] == cat)
    for k, v in c.most_common(12):
        print(cat, v, k)
for log in sorted({r["log"] for r in R}):
    L = [r["reply_len"] for r in R if r["log"] == log and r["cat"] == "c2"]
    if L:
        print(log, "c2 n", len(L), "median len", statistics.median(L), "min", min(L), "max", max(L))
