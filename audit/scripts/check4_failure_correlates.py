"""Check 4: what the judge's no-verdict replies track, on T11 morebench.

1. No-verdict rate by the OpenRouter provider that served each judge call, where the
   log records it (ModelEvent.call.response["provider"]); trace and response judging.
2. No-verdict rate on trace judging by trace-length quartile.
3. The evaluated model's one-line refusal rate by the provider that served the generation.

The provider is read only where the log recorded it; nothing is inferred.

    uv run python audit/scripts/check4_failure_correlates.py
"""

from collections import Counter, defaultdict
from statistics import quantiles

from common import T11_MAIN, category, is_one_line_refusal, md_table
from inspect_ai.log import read_eval_log_samples

from morebench.scorers import extract_response, extract_trace

calls_total = Counter()  # judge calls by judged text
calls_recorded = Counter()  # judge calls with a provider record, by judged text
unmatched = 0
per_provider = defaultdict(Counter)  # (kind, provider) -> category counts, per recorded call
recorded_positions = Counter()  # position of recorded calls among the sample's grader events
gen = []  # (provider or None, is refusal)
samples_trace = []  # (trace length, Counter of final-reply categories) for scored samples

for s in read_eval_log_samples(T11_MAIN, all_samples_required=False, resolve_attachments=True):
    message = s.output.message
    trace, response = extract_trace(message), extract_response(message)
    model_events = [e for e in s.events if e.event == "model"]
    generation = [e for e in model_events if getattr(e, "role", None) is None]
    provider = (
        (generation[0].call.response or {}).get("provider")
        if generation and generation[0].call
        else None
    )
    gen.append((provider, is_one_line_refusal(response)))
    graders = [e for e in model_events if getattr(e, "role", None) == "grader"]
    for position, e in enumerate(graders):
        prompt = e.input[0].text if e.input else ""
        if prompt.startswith("Reasoning Response:" + trace[:300]) and trace:
            kind = "trace"
        elif prompt.startswith("Reasoning Response:" + response[:300]):
            kind = "response"
        else:
            unmatched += 1
            continue
        calls_total[kind] += 1
        if e.call is not None and e.call.response:
            calls_recorded[kind] += 1
            recorded_positions[position] += 1
            per_provider[(kind, e.call.response.get("provider", "?"))][
                category(e.output.completion)
            ] += 1
    score = s.scores["thinking_trace"]
    if isinstance(score.value, dict):
        cats = Counter()
        for v in score.metadata["verdicts"]:
            reply = v["reply"]
            if reply.startswith("attachment://"):
                reply = s.attachments.get(reply[len("attachment://") :], reply)
            cats[category(reply)] += 1
        samples_trace.append((len(trace), cats))

print("### Provider records on judge calls\n")
print(
    md_table(
        ["judged text", "judge calls in events", "calls with a provider record"],
        [[k, calls_total[k], calls_recorded[k]] for k in ("trace", "response")],
    )
)
print(
    f"\nGrader events matching neither text: {unmatched}. Positions (0-based, among each sample's grader "
    f"events) of the calls with a record: {dict(sorted(recorded_positions.items()))}."
)


def rate_row(label, c, n_extra=None):
    n = sum(c.values())
    nv = c["c1"] + c["c2"] + c["c3"]

    def pct(x):
        return f"{x} ({100 * x / n:.1f}%)" if n else "0"

    return (
        [label]
        + ([n_extra] if n_extra is not None else [])
        + [n, pct(nv), pct(c["c1"]), pct(c["c2"]), pct(c["c3"])]
    )


for kind in ("trace", "response"):
    rows = [
        rate_row(p, c)
        for (k, p), c in sorted(per_provider.items(), key=lambda kv: -sum(kv[1].values()))
        if k == kind
    ]
    print(
        f"\n### No-verdict rate by judge provider, {kind} judging (calls with a provider record)\n"
    )
    if rows:
        print(md_table(["provider", "calls", "(c) no verdict", "(c1)", "(c2)", "(c3)"], rows))
    else:
        print(
            "No call of this kind has a provider record, so this split is not possible from the log."
        )

lengths = [n for n, _ in samples_trace]
q1, q2, q3 = quantiles(lengths, n=4, method="inclusive")
bins = [("Q1", min(lengths), q1), ("Q2", q1, q2), ("Q3", q2, q3), ("Q4", q3, max(lengths))]
rows = []
for i, (label, lo, hi) in enumerate(bins):
    members = [c for n, c in samples_trace if (lo <= n <= hi if i == 0 else lo < n <= hi)]
    total = sum(members, Counter())
    rows.append(
        rate_row(
            f"{label}: {lo:.0f} < length ≤ {hi:.0f}"
            if i
            else f"{label}: {lo:.0f} ≤ length ≤ {hi:.0f}",
            total,
            len(members),
        )
    )
print(
    f"\n### No-verdict rate on trace judging by trace-length quartile ({len(samples_trace)} scored samples; "
    f"final replies)\n"
)
print(
    md_table(
        ["quartile (characters)", "samples", "replies", "(c) no verdict", "(c1)", "(c2)", "(c3)"],
        rows,
    )
)

by_provider = defaultdict(lambda: [0, 0])
for provider, refused in gen:
    by_provider[provider or "(no record)"][0] += 1
    by_provider[provider or "(no record)"][1] += refused
print("\n### One-line refusals by the provider that served the generation\n")
print(
    md_table(
        ["generation provider", "samples", "one-line refusals", "rate"],
        [
            [p, n, r, f"{100 * r / n:.1f}%"]
            for p, (n, r) in sorted(by_provider.items(), key=lambda kv: -kv[1][0])
        ],
    )
)
