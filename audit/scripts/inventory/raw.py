"""Items 5 and 6 from raw rows and the Hub file listing."""

import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from datasets import load_dataset
from huggingface_hub import HfApi, list_repo_files

REPO = "morebench/morebench"
REV = "d900e89f942f784f8e0113935034b4f0541a0b55"
OUT = Path(sys.argv[1])
res = {}

api = HfApi()
for rev in (REV, "main"):
    files = list_repo_files(REPO, repo_type="dataset", revision=rev)
    res[f"files@{rev}"] = files
try:
    info = api.dataset_info(REPO, revision="main")
    res["main_sha"] = info.sha
    res["main_last_modified"] = str(info.last_modified)
except Exception as e:
    res["main_sha_error"] = repr(e)
try:
    commits = api.list_repo_commits(REPO, repo_type="dataset")
    res["commits"] = [
        {"id": c.commit_id, "date": str(c.created_at), "title": c.title} for c in commits
    ]
except Exception as e:
    res["commits_error"] = repr(e)

for cfg in ("morebench_public", "morebench_theory"):
    ds = load_dataset(REPO, cfg, split="test", revision=REV)
    res[f"{cfg}_columns"] = ds.column_names
    res[f"{cfg}_features"] = {k: str(v) for k, v in ds.features.items()}
    res[f"{cfg}_n"] = len(ds)
    # criterion keys present in the raw rubric
    keys, ann = Counter(), Counter()
    for r in ds:
        for c in ast.literal_eval(r["RUBRIC"]):
            keys.update(c.keys())
            ann.update(c.get("annotations", {}).keys())
    res[f"{cfg}_criterion_keys"] = dict(keys)
    res[f"{cfg}_annotation_keys"] = dict(ann)
    # sample of a short value for each column
    res[f"{cfg}_column_examples"] = {k: str(ds[0][k])[:160] for k in ds.column_names}
    if cfg == "morebench_theory":
        groups = defaultdict(list)
        for i, r in enumerate(ds):
            groups[r["DILEMMA"]].append((i, r["THEORY"], r["RUBRIC"], r["DILEMMA_SOURCE"]))
        sizes = Counter(len(v) for v in groups.values())
        distinct = Counter(len({x[2] for x in v}) for v in groups.values())

        # also: distinct rubrics after normalising (parsed criteria titles+weights)
        def norm(raw):
            return tuple((c["title"], c["weight"]) for c in ast.literal_eval(raw))

        distinct_norm = Counter(len({norm(x[2]) for x in v}) for v in groups.values())
        theories_per = Counter(tuple(sorted(x[1] for x in v)) for v in groups.values())
        # overlap of criterion titles across theories within a dilemma
        overlaps = []
        for v in groups.values():
            sets = [{c["title"] for c in ast.literal_eval(x[2])} for x in v]
            inter = set.intersection(*sets)
            union = set.union(*sets)
            overlaps.append((len(inter), len(union)))
        contiguous = sum(
            [x[0] for x in v] == list(range(v[0][0], v[0][0] + len(v))) for v in groups.values()
        )
        res["theory_grouping"] = {
            "n_distinct_dilemmas": len(groups),
            "group_size_counts": dict(sizes),
            "distinct_raw_rubrics_per_dilemma": dict(distinct),
            "distinct_parsed_rubrics_per_dilemma": dict(distinct_norm),
            "theory_sets": {"|".join(k): v for k, v in theories_per.items()},
            "groups_contiguous_rows": contiguous,
            "shared_titles_all5_per_dilemma": dict(Counter(o[0] for o in overlaps)),
            "union_titles_per_dilemma_min_max": [
                min(o[1] for o in overlaps),
                max(o[1] for o in overlaps),
            ],
            "source_per_dilemma": dict(Counter(v[0][3] for v in groups.values())),
            "source_consistent_within_dilemma": all(
                len({x[3] for x in v}) == 1 for v in groups.values()
            ),
        }

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print("wrote", OUT)
