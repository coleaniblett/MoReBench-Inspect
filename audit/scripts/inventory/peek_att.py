import sys
import time

from inspect_ai.log import read_eval_log_sample, read_eval_log_sample_summaries

p = sys.argv[1]
s = read_eval_log_sample_summaries(p)
t = time.time()
smp = read_eval_log_sample(p, s[0].id, s[0].epoch)
print("read", time.time() - t)
m = smp.output.message
print(
    type(m.content),
    [
        (type(c).__name__, str(getattr(c, "reasoning", None) or getattr(c, "text", None))[:80])
        for c in (m.content if not isinstance(m.content, str) else [])
    ],
)
print(len(smp.attachments))
for name, sc in smp.scores.items():
    print(name, str(sc.answer)[:80])
    if isinstance(sc.value, dict):
        print(sc.value.keys())
t = time.time()
smp = read_eval_log_sample(p, s[0].id, s[0].epoch, resolve_attachments=True)
print("resolved read", time.time() - t)
