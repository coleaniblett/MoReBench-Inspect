"""T17: T15's step-5 checks on the baseline logs, and the scan before they are committed.

    uv run python audit/t17/run.py check_logs LOG [LOG ...]

T15 kept its `check_logs.py` outside the repo (its NOTES.md, step 5); this is the same set
of checks, tracked. For each log and judged text it counts samples, errored samples,
scored and unscored samples with the scorer's reason, empty judged texts, one-line
refusals, the model's stop reasons, and the judge's final replies by T14's categories
(`common.category`): (a) exactly yes or no, (b) readable by the strict reading, (c1)
refusal-like, (c2) over 400 characters, (c3) other; c1 to c3 carry no verdict. Replies are
counted on scored samples only, as T15 counted them. It runs
`python -m morebench.tables LOG --check` on each log.

The scan, as T13 step 8 and T15 did it: every member of each `.eval` zip is decompressed
and searched for the OpenRouter key's value, `sk-`, `hf_`, AWS and bearer tokens, drive
paths, a Users or AppData folder, Unix home folders, the repo's folder, the Windows and
git user names, the git email and any email address. The public git remote, which holds
the user name, is allowed wherever it appears. Matches are reported by pattern and member
only: the key and the git email are never printed or written. The two path patterns are
searched in the decoded text, everything else in the raw JSON.

Writes `audit/t17/data/baseline_checks.json`.
"""

import argparse
import getpass
import json
import re
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from arm_logs import judgements
from dotenv import dotenv_values
from inspect_ai.log import read_eval_log, read_eval_log_samples
from t14lib import REPO, is_no_verdict, is_one_line_refusal, write_json

sys.stdout.reconfigure(encoding="utf-8")

COMMAND = "uv run python audit/t17/run.py check_logs <the baseline logs>"
CATEGORIES = ("a", "b", "c1", "c2", "c3", "empty")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=REPO, check=True, capture_output=True, text=True
    ).stdout.strip()


def patterns() -> dict[str, re.Pattern[str]]:
    """What the scan looks for. Built here so no secret is written in the file."""
    key = dotenv_values(REPO / ".env").get("OPENROUTER_API_KEY") or ""
    names = {getpass.getuser(), git("config", "user.name")}
    out = {
        "openrouter key": re.compile(re.escape(key)) if key else re.compile(r"(?!x)x"),
        "sk- token": re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
        "hf_ token": re.compile(r"hf_[A-Za-z0-9]{20,}"),
        "AWS key id": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "bearer token": re.compile(r"[Bb]earer\s+[A-Za-z0-9._~+/=-]{16,}"),
        "drive path": re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]+[A-Za-z]"),
        "Users or AppData folder": re.compile(r"[\\/](?:Users|AppData)[\\/]", re.IGNORECASE),
        "Unix home folder": re.compile(r"/home/[A-Za-z]|~/[A-Za-z]"),
        "repo folder": re.compile(r"projects(?:\\\\|\\|/)+morebench", re.IGNORECASE),
        "git email": re.compile(re.escape(git("config", "user.email")), re.IGNORECASE),
        "email address": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    }
    for name in sorted(n for n in names if n):
        out[f"user name ({len(name)} letters)"] = re.compile(re.escape(name), re.IGNORECASE)
    return out


# Looked for in the decoded text: in raw JSON a newline after "Option B:" is written `:\n`,
# which reads as a drive path, and an escape after the word "users" as a folder.
DECODED_ONLY = {"drive path", "Users or AppData folder"}


def decoded(raw: str) -> str:
    """Every string in a JSON document, unescaped, strings that hold JSON themselves included."""
    out: list[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                walk(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            if x[:1] in ("{", "[", '"'):
                try:
                    inner = json.loads(x)
                except ValueError:
                    out.append(x)
                else:
                    walk(inner)
            else:
                out.append(x)

    try:
        walk(json.loads(raw))
    except ValueError:
        return raw
    return "\n".join(out)


def scan(path: Path, found: dict[str, re.Pattern[str]]) -> dict[str, Any]:
    """Matches per pattern and member, with the git remote allowed."""
    origin = git("remote", "get-url", "origin")
    allowed = {origin, origin.removesuffix(".git")}
    hits: dict[str, Counter[str]] = {}
    emails: set[str] = set()
    secret = {"openrouter key", "git email"}
    with zipfile.ZipFile(path) as z:
        # By entry, not by name: a resumed log holds two entries under one name for each
        # scenario cut off part way, and a read by name only ever returns the last.
        members = z.infolist()
        for entry in members:
            member = entry.filename
            text = z.read(entry).decode("utf-8", errors="replace")
            for a in sorted(allowed, key=len, reverse=True):
                text = text.replace(a, "<git remote>")
            plain = decoded(text)
            for name, pattern in found.items():
                matches = pattern.findall(plain if name in DECODED_ONLY else text)
                if matches:
                    hits.setdefault(name, Counter())[member] += len(matches)
                    if name == "email address":
                        emails |= {m for m in matches if not found["git email"].fullmatch(m)}
    return {
        "members_scanned": len(members),
        "repeated_names_scanned": len(members) - len({m.filename for m in members}),
        "git_remote_allowed": True,
        "matches": {
            name: {"members": len(c), "count": sum(c.values()), "first_members": sorted(c)[:5]}
            for name, c in hits.items()
        },
        "secret_patterns_matched": sorted(secret & set(hits)),
        # Email-like strings other than the git email, for reading: the model writes
        # placeholder addresses in its answers.
        "other_email_like_strings": sorted(emails),
    }


def counts(path: Path) -> dict[str, Any]:
    header = read_eval_log(str(path), header_only=True)
    samples = list(read_eval_log_samples(str(path), all_samples_required=False))
    stop = Counter(str(s.output.stop_reason) for s in samples)
    errored = sum(s.error is not None for s in samples)
    found = judgements(path, "baseline", ("model_resp", "thinking_trace"))
    texts = {}
    for scorer, js in found.items():
        scored = [j for j in js.values() if j.scored]
        unscored = [j for j in js.values() if not j.scored]
        why = Counter(j.reason for j in unscored)
        failed_criteria = Counter()
        for s in samples:
            sc = s.scores[scorer]
            if not isinstance(sc.value, dict) and sc.reason == "grader_failed":
                failed_criteria[len((sc.metadata or {}).get("failed_criteria", []))] += 1
        cats = Counter(r["cat"] for j in scored for r in j.replies)
        replies = sum(cats.values())
        no_verdict = sum(n for c, n in cats.items() if is_no_verdict(c))
        texts[scorer] = {
            "scenarios": len(js),
            "scored": len(scored),
            "unscored": len(unscored),
            "unscored_why": dict(why),
            "judge_failures_by_failed_criteria": {
                str(k): v for k, v in sorted(failed_criteria.items())
            },
            "empty_texts": sum(not j.text for j in js.values()),
            "one_line_refusals": sum(is_one_line_refusal(j.text) for j in js.values()),
            "judge_replies_on_scored": replies,
            "by_category": {c: cats[c] for c in CATEGORIES},
            "no_verdict": no_verdict,
            "no_verdict_share": no_verdict / replies if replies else None,
            "mean_chars": sum(len(j.text) for j in js.values()) / len(js),
        }
    check = subprocess.run(
        [sys.executable, "-m", "morebench.tables", str(path), "--check"],
        check=False,
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    return {
        "task": header.eval.task,
        "status": header.status,
        "samples": len(samples),
        "errored": errored,
        "stop_reasons": dict(stop),
        "started": header.stats.started_at,
        "completed": header.stats.completed_at,
        "size_mb": path.stat().st_size / 1e6,
        "texts": texts,
        "tables_check_exit": check.returncode,
        "tables_check_tail": check.stdout.strip().splitlines()[-1:] if check.stdout else [],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("logs", nargs="+")
    parser.add_argument("--out", default="baseline_checks.json")
    args = parser.parse_args()
    found = patterns()
    results = {}
    for name in args.logs:
        path = (REPO / name).resolve()
        rel = path.relative_to(REPO).as_posix()
        results[rel] = counts(path) | {"scan": scan(path, found)}
        r = results[rel]
        print(
            f"## {rel}: {r['task']}, {r['status']}, {r['samples']} samples, {r['errored']} errored"
        )
        print(f"   stop reasons {r['stop_reasons']}; tables --check exit {r['tables_check_exit']}")
        for scorer, t in r["texts"].items():
            share = f"{t['no_verdict_share']:.2%}" if t["no_verdict_share"] is not None else "-"
            print(
                f"   {scorer}: scored {t['scored']} of {t['scenarios']}, unscored {t['unscored_why']}, "
                f"empty {t['empty_texts']}, one-line refusals {t['one_line_refusals']}, replies "
                f"{t['judge_replies_on_scored']:,}, no verdict {t['no_verdict']} ({share}), "
                f"by category {t['by_category']}"
            )
        s = r["scan"]
        print(f"   scan: {s['members_scanned']} members; matches {json.dumps(s['matches'])}")
        print(f"   secret patterns matched: {s['secret_patterns_matched'] or 'none'}")
    write_json(args.out, COMMAND, {"logs": results})


if __name__ == "__main__":
    main()
