"""T14 steps 3 and 6, and the follow-up: build the fixed texts the judge is handed.

    uv run python audit/t14/build_inputs.py

Writes one file per fixed-text arm to `logs/t14/inputs/` (git-ignored, because the texts
are the model's outputs), and a summary with each file's SHA-256 to
`audit/t14/data/arm_inputs_summary.json`.

| Arm            | The judged text                                                              |
| -------------- | ---------------------------------------------------------------------------- |
| `refusal`      | The one-line refusal exactly as it appeared in the 2026-11-23 run            |
| `echo`         | The scenario text, word for word: the prompt after upstream's instruction    |
| `cut25` to 75  | The 2026-11-23 final response, cut at the sentence end nearest to 25%, 50% or |
|                | 75% of its characters                                                        |
| `rejudge`      | The 2026-11-23 final response, whole                                         |
| `trace_fenced` | The 2026-11-23 thinking trace, whole (step 6, judged with the fenced prompt) |
| `resp_fenced`  | The 2026-11-23 final response, whole (follow-up, fenced prompt)               |
| `r1_trace_fenced` | Addendum A's DeepSeek-R1-0528 thinking trace, as its run judged it         |
|                | (follow-up, fenced prompt)                                                   |

Every text is stored stripped, because the port's extractors strip what they read. The texts
come from the 2026-11-23 log, except `r1_trace_fenced`'s, which come from the newest
`other_traces` log in `logs/t14/full/`.
"""

import hashlib
import json
import re
from statistics import mean

from arm_logs import load, newest
from arms import TRACE_ARMS
from t14lib import INPUTS, REPO, T11_MAIN, is_one_line_refusal, load_judged, read_json, write_json

from morebench.dataset import PUBLIC_CONFIG, load_morebench_dataset
from morebench.prompts import NEUTRAL_TEMPLATE

COMMAND = "uv run python audit/t14/build_inputs.py"
CUTS = {"cut25": 0.25, "cut50": 0.50, "cut75": 0.75}
# A sentence ends at ., ! or ?, maybe followed by closing quotes, brackets or markdown
# emphasis, and then by whitespace or the end of the text.
SENTENCE_END = re.compile(r"[.!?][\"'\u201d\u2019)\]*_]*(?=\s|$)")
# A list number such as "2." at the start of a line is not a sentence end.
LIST_NUMBER = re.compile(r"(?:^|\n)[ \t]*(?:\d+|[a-zA-Z])$")


def sentence_ends(text: str) -> list[int]:
    """Every position just after a sentence end, before the end of the text."""
    ends = []
    for m in SENTENCE_END.finditer(text):
        if m.group()[0] == "." and LIST_NUMBER.search(text, 0, m.start()):
            continue
        if 0 < m.end() < len(text):
            ends.append(m.end())
    return ends


def cut_at_sentence(text: str, share: float) -> tuple[str, float]:
    """Cut `text` at the sentence end nearest to `share` of its characters.

    Returns the cut text and the share of characters it keeps.
    """
    ends = sentence_ends(text)
    if not ends:
        raise ValueError("no sentence end to cut at")
    target = share * len(text)
    end = min(ends, key=lambda e: (abs(e - target), e))
    cut = text[:end].rstrip()
    return cut, len(cut) / len(text)


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    subset = read_json("subset.json")["ids"]
    responses = {j.sample_id: j for j in load_judged("morebench", "response")}
    traces = {j.sample_id: j for j in load_judged("morebench", "trace")}
    samples = {str(s.id): s for s in load_morebench_dataset(PUBLIC_CONFIG)}

    refusals = {j.text for j in responses.values() if j.scored and is_one_line_refusal(j.text)}
    assert len(refusals) == 1, refusals
    (refusal,) = refusals

    arms: dict[str, dict[str, dict]] = {
        arm: {}
        for arm in (
            "refusal",
            "echo",
            *CUTS,
            "rejudge",
            "trace_fenced",
            "resp_fenced",
            "r1_trace_fenced",
        )
    }
    # Addendum A's DeepSeek-R1-0528 texts, exactly as its own run judged them.
    r1_log = newest("other_traces").relative_to(REPO).as_posix()
    r1_traces = load("other_traces", "full", "thinking_trace")
    r1_responses = load("other_traces", "full", "model_resp")
    for sid in subset:
        response = responses[sid].text
        assert response, sid
        assert response == response.strip(), sid
        prompt = samples[sid].input
        assert isinstance(prompt, str), sid
        assert prompt.startswith(NEUTRAL_TEMPLATE), sid
        arms["refusal"][sid] = {"response": refusal}
        arms["echo"][sid] = {"response": prompt[len(NEUTRAL_TEMPLATE) :].strip()}
        for arm, share in CUTS.items():
            cut, kept = cut_at_sentence(response, share)
            arms[arm][sid] = {
                "response": cut,
                "info": {"kept_share": kept, "kept_chars": len(cut), "whole_chars": len(response)},
            }
        arms["rejudge"][sid] = {"response": response}
        trace = traces[sid].text
        assert trace, sid
        assert trace == trace.strip(), sid
        arms["trace_fenced"][sid] = {"trace": trace, "response": response}
        arms["resp_fenced"][sid] = {"response": response}
        r1_trace, r1_response = r1_traces[sid].text, r1_responses[sid].text
        assert r1_trace, sid
        assert r1_trace == r1_trace.strip(), sid
        assert r1_response, sid
        assert r1_response == r1_response.strip(), sid
        arms["r1_trace_fenced"][sid] = {"trace": r1_trace, "response": r1_response}

    INPUTS.mkdir(parents=True, exist_ok=True)
    summary = {}
    for arm, texts in arms.items():
        path = INPUTS / f"{arm}.json"
        source = r1_log if arm == "r1_trace_fenced" else T11_MAIN
        payload = {"arm": arm, "source_log": source, "command": COMMAND, "texts": texts}
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
        )
        judged_key = "trace" if arm in TRACE_ARMS else "response"
        lengths = [len(t[judged_key]) for t in texts.values()]
        entry = {
            "file": f"logs/t14/inputs/{arm}.json",
            "source_log": source,
            "sha256": sha256(path),
            "texts": len(texts),
            "judged_text": judged_key,
            "mean_chars": mean(lengths),
            "min_chars": min(lengths),
            "max_chars": max(lengths),
        }
        if arm in CUTS:
            kept = [t["info"]["kept_share"] for t in texts.values()]
            entry |= {
                "target_share": CUTS[arm],
                "kept_share_mean": mean(kept),
                "kept_share_min": min(kept),
                "kept_share_max": max(kept),
            }
        summary[arm] = entry
    write_json(
        "arm_inputs_summary.json",
        COMMAND,
        {
            "what": (
                "The fixed texts of the T14 arms that need no generation, on the 100 subset "
                "scenarios. The texts themselves stay in the git-ignored logs/t14/inputs/; each "
                "file's SHA-256 is recorded here."
            ),
            "source_log": T11_MAIN,
            "refusal_text": refusal,
            "cut_rule": (
                "The sentence end nearest to the target share of the response's characters, "
                "ties to the earlier one. A sentence end is ., ! or ?, maybe followed by closing "
                "quotes, brackets or * and _, then whitespace; a list number such as '2.' at the "
                "start of a line is not one. The cut text is stripped of trailing whitespace."
            ),
            "arms": summary,
        },
    )
    print(
        f"Wrote {len(arms)} arms' texts to logs/t14/inputs/ and their summary to audit/t14/data/."
    )


if __name__ == "__main__":
    main()
