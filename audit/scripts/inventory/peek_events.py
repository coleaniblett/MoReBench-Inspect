import sys
from collections import Counter

from inspect_ai.log import read_eval_log_sample, read_eval_log_sample_summaries

p = sys.argv[1]
s = read_eval_log_sample_summaries(p)
print(len(s), s[0].id, s[0].epoch)
smp = read_eval_log_sample(p, s[0].id, s[0].epoch)

c = Counter()
for e in smp.events:
    if e.event == "model":
        c[(e.model, e.role, repr(e.config.model_dump(exclude_none=True)))] += 1
for k, v in c.items():
    print(v, k)
for name, sc in smp.scores.items():
    print(name, type(sc.value), list((sc.metadata or {}).keys()))
