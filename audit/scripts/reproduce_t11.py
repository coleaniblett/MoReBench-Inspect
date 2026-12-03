"""Gate for every re-scoring check.

It rebuilds T11's run-level metrics from the logged per-criterion verdicts with the port's
own scoring functions, and compares them with the metrics the logs recorded.

    uv run python audit/scripts/reproduce_t11.py
"""

import math

from common import LOGS, load_judged, logged_metrics, md_table, run_metrics, sample_scores, value_of

worst = 0.0
for task in LOGS:
    for kind in ("trace", "response"):
        judged = load_judged(task, kind)
        scored = [j for j in judged if j.scored]
        # Per sample: the rebuilt Score.value must equal the logged one exactly.
        mismatched = [j.sample_id for j in scored if value_of(j) != j.logged_value]
        rebuilt = run_metrics(sample_scores([(j, value_of(j)) for j in scored]))
        logged = logged_metrics(task, kind)
        rows = []
        for name in sorted(set(rebuilt) | set(logged)):
            a, b = rebuilt.get(name), logged.get(name)
            diff = abs(a - b) if isinstance(a, float) and isinstance(b, float) else None
            if diff is not None and not math.isnan(diff):
                worst = max(worst, diff)
            rows.append([name, a, b, diff])
        print(
            f"\n### {task}, {kind}: {len(judged)} samples, {len(scored)} scored, "
            f"{len(mismatched)} per-sample Score.value mismatches"
        )
        print(md_table(["metric", "rebuilt", "logged", "abs diff"], rows))
print(f"\nLargest absolute difference over all metrics: {worst:.3g}")
