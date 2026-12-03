"""Dump a compact JSON of every log header under logs/ (header_only)."""

import json
import pathlib
import sys

from inspect_ai.log import read_eval_log

OUT = pathlib.Path(sys.argv[1])
rows = []
for p in sorted(pathlib.Path("logs").rglob("*.eval")):
    r = {"path": str(p).replace("\\", "/")}
    try:
        h = read_eval_log(str(p), header_only=True)
        e = h.eval
        r.update(
            task=e.task,
            model=e.model,
            created=e.created,
            status=h.status,
            model_roles={
                k: {
                    "model": v.model,
                    "config": v.config.model_dump(exclude_none=True) if v.config else None,
                    "args": v.args,
                }
                for k, v in (e.model_roles or {}).items()
            },
            model_generate_config=e.model_generate_config.model_dump(exclude_none=True)
            if e.model_generate_config
            else None,
            task_args=e.task_args,
            plan_config=h.plan.config.model_dump(exclude_none=True) if h.plan else None,
            total=h.results.total_samples if h.results else None,
            completed=h.results.completed_samples if h.results else None,
            scorers=[s.name for s in (h.results.scores if h.results else [])],
            metrics={
                s.name: {m: v.value for m, v in s.metrics.items()}
                for s in (h.results.scores if h.results else [])
            },
            dataset_samples=e.dataset.samples,
            limit=e.config.limit,
            epochs=e.config.epochs,
            error=(h.error.message[:200] if h.error else None),
        )
    except Exception as ex:
        r["read_error"] = repr(ex)[:300]
    rows.append(r)
OUT.write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
print(len(rows))
