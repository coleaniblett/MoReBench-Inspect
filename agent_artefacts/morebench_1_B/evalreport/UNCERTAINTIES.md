# T15 uncertainties

What T15's runs do not settle, and what was not checked. See [REPORT.md](REPORT.md) and [NOTES.md](NOTES.md).

- **One run per model.** Each number comes from one run. The judge runs at temperature 1 and OpenRouter picks a provider per request, so the run-to-run spread is unmeasured (the README's known issue 6). The standard errors cover sampling over scenarios, not that spread.
- **The paper gives no standard errors.** "Port − paper (SEs)" divides by the port's standard error alone and treats the paper's value as exact. Whether a gap counts as a match is the open threshold (D-19), left to the owner.
- **Which providers served the runs** was not recorded. Without a pinned provider, DeepSeek-R1-0528 had five endpoints from four providers that could have served it, and the judge more. The paper's providers are unknown.
- **The paper's reasoning effort** is unknown for both models, as it is for gpt-oss-120b (D-05, D-06). The port asks for high. Whether OpenRouter or the providers honoured `reasoning: {effort: high}` for these two models was not checked beyond the request body; for DeepSeek-R1-0528, which always reasons, whether its providers use the setting at all is unknown.
- **What Gemini's trace is.** Through OpenRouter, Gemini 2.5 returns a reasoning summary, not raw reasoning. Which the paper judged as Gemini's thinking trace is unverified.
- **Paper values** were read from the arXiv HTML (v2), not checked against the PDF.
- **The estimates** came from 5 scenarios per task. Gemini's came within 4% of its billed cost. Billed cost was 0.79 to 0.93 times list price in the smoke runs, not the 1.9 times seen in T14; why it differs is unknown.
- **The first Gemini launch's death** was not explained; the relaunch through a `cmd` wrapper worked. A later run started the same unwrapped way might fail the same way.
- **The judge's replies on these models' traces** almost all carried a verdict, unlike gpt-oss-120b's (84% without one in the 10-scenario smoke run). Why the judge answers these traces and not gpt-oss's was not investigated.
