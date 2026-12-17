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

# T17 uncertainties

What T17's runs do not settle. The first four are about the gpt-oss-120b rows in [REPORT.md](REPORT.md). The rest are about the audit arms in `audit/T17_summary.md`.

- **Why gpt-oss-120b's trace score is so far from the paper's.** At the defaults the judge gave no verdict on 82% of its replies on `morebench` traces and 79% on `morebench_theory`'s, and the scores are 18.4 and 26.6 points below the paper's. A reply with no verdict meets a positive criterion only if "yes" appears in it somewhere: 18% did on the `morebench` traces, against 74% of replies with a verdict. With the fenced judge prompt every reply on the `morebench` traces carried a verdict, and they scored 53.3 against the paper's 50.8. Whether the paper's judge also lost the thread, and how its replies were read, is unknown.
- **Whether the model's effort or the judge's causes it.** T14, with both at medium effort, had 32% of trace replies with no verdict, and the traces averaged 1,177 characters against 4,844 here. Both efforts changed at once, so the runs cannot tell them apart.
- **The `morebench_theory` final response is 2.8 points above the paper's**, 2.6 of the port's standard errors. Why was not investigated. The port's answers there are longer than the paper's (8,332 characters against 6,824).
- **Which providers served the runs** was not recorded, as in T15.
- **One run per arm and per baseline.** The only repeats are `repeat` (the model answering again) and `rejudge` (the judge reading the same answers again).
- **T14 against T17 is not one change.** The first two columns of the summary differ in the effort of both the model and the judge, and in the run each arm is compared with. The last two differ only in the number of scenarios.
- **`list` is missing 74 of its 500 texts.** The model spent its 10,500 tokens on reasoning and returned nothing. A fresh real answer scores the same on those scenarios as on the rest (77.9 and 77.5), but what `list` would have scored there is unknown.
- **The fit of score on length** pools six answers to each scenario as if they were independent, so its standard error is probably too small. It also comes from one model asked for set lengths. Being close to the paper's scores does not show that length is what separates the paper's models.
- **What cut the two runs off** was not proven (NOTES.md, T17 runs).
- **The last part of the first key's bill was not read.** The key was replaced while `len1600` ran, so that arm's $7.97 comes from its tokens at the billed rate.
