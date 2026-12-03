import collections
import json
import sys

with open(sys.argv[1], encoding="utf-8") as rows_file:
    rows = json.load(rows_file)
c = collections.Counter()
for r in rows:
    if "read_error" in r:
        print("ERR", r["path"], r["read_error"])
        continue
    c[(r["task"], r["model"].split("/")[0])] += 1
for k, v in sorted(c.items()):
    print(k, v)
for r in rows:
    if "read_error" in r:
        continue
    if not r["model"].startswith("mockllm") and r["task"] not in ("gpqa_diamond", "llm_judge"):
        print(
            json.dumps(
                {
                    k: r[k]
                    for k in (
                        "path",
                        "task",
                        "model",
                        "created",
                        "status",
                        "model_roles",
                        "model_generate_config",
                        "task_args",
                        "plan_config",
                        "total",
                        "completed",
                        "scorers",
                        "limit",
                        "epochs",
                        "error",
                    )
                },
                default=str,
            )
        )
