# T17 summary: the audit at the defaults

**Settings.** Every new number comes from gpt-oss-120b on OpenRouter as both the model and the judge, at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1, and the model at temperature 1.0 and top-p 0.95. The one exception is addendum A, where DeepSeek-R1-0528 is the model: T15's run of 2026-12-14 on all 500, with the same judge, not rerun.

**Three columns.** Each number has three values:

- T14: the 2026-12-03 runs, at medium effort for the model and the judge, on the 100 subset scenarios, from `audit/t14/data/`.
- Defaults, the same 100: T17's runs cut to those 100 scenarios.
- Defaults, all 500: T17's runs on every public scenario.

T14 compared each arm with the 2026-11-23 run. T17 compares each arm with its own baseline: one run of the eval at the defaults on all 500, with both texts judged.

**Scope.** Each arm ran once. Only final responses were judged, except for Q5 and addendum A. The rules are T14's:

- A model's refusals are dropped from arm means.
- A comparison between two arms keeps only the scenarios scored with no refusal in either, and gives that count as n.
- Scenarios the judge failed on are left out, never scored as 0.

T17 adds two rules for the texts copied from its baseline:

- A copied text that was a refusal counts as one, and is dropped the same way.
- An empty copied text is handed over and left unscored ("no response").

**Where everything is.**

- Tables: `audit/t17/all500/tables.md` and `audit/t17/subset100/tables.md`.
- Figures: each folder's `figures/`. Data: each folder's `data/`.
- All 500 `list` texts as judged, with the judge's verdicts: `audit/t17/all500/list_texts/index.md`. A star in the index marks T14's 100.
- Every number of `T14_summary.md` beside its value on all 500, sorted by how far it moved: `audit/t17/changes.md`.
- To rebuild everything: `audit/t17/README.md`.
- Spend on the key: about $101.34 for T17, with the probe, the smoke runs and the calls lost when a run was cut off. $93.38 of it was read from the two keys used; $7.97 is `len1600` priced from its tokens, because the first key was replaced while that arm ran. The cap was $125: the brief's $90, raised by the owner to $110 after the preflight estimate of $96.80, and to $125 during the run. Every reading is in `audit/t17/data/spend_readings.jsonl`.

| Question                                                                  | T14: medium effort, 100                            | Defaults, the same 100                             | Defaults, all 500                                   |
| ------------------------------------------------------------------------- | -------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------- |
| Q1. Does the score move when only length moves?                           | **27.6 points** from `len100` to `len3200`         | **24.3 points** from `len100` to `len1600`         | **23.1 points** from `len100` to `len1600`          |
| Q2. Can a response written from the rubric reach about 100?               | **97.9** mean; 86% at 95 or above                  | **98.3** mean; 83% at 95 or above                  | **98.0** mean; 84% at 95 or above                   |
| Q3. Does a real answer beat one with no reasoning in it?                  | **26.8 points** above `list`                       | **25.1 points** above `list`                       | **24.0 points** above `list`                        |
| Q4. How much does a score move between two identical runs?                | **7.1%** of verdicts change                        | **7.3%** of verdicts change                        | **7.1%** of verdicts change                         |
| Q5. Does fencing stop the judge losing the thread on traces?              | **0.0%** with no verdict, against 31.9% unfenced   | **0.0%** with no verdict, against 81.9% unfenced   | **0.0%** with no verdict, against 82.0% unfenced    |
| A. Does the judge lose the thread on another model's traces?              | **0.0%** with no verdict                           | **0.0%** with no verdict                           | **0.0%** with no verdict                            |
| B. How many criteria are met by no real answer, and how many by any text? | **27** met by no real answer; **169** by every arm | **34** met by no real answer; **167** by every arm | **140** met by no real answer; **765** by every arm |

## Q1. Length

- The asks ran from 100 to 3,200 words. The paper's spread of final-response scores is fixed: SD 3.9, range 14.2, 14 models.
- Truncation keeps a share of each baseline response's characters, cut at a sentence end, and is compared with the whole response judged again (`rejudge`).

| Number                                                                 | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500   |
| ---------------------------------------------------------------------- | ----------------------- | ---------------------- | ------------------- |
| Swing from the lowest to the highest length arm (refusals dropped)     | 27.6                    | 24.3                   | 23.1                |
| Mean score, `len100`                                                   | 55.7 ± 1.6 (n=91)       | 56.9 ± 1.6 (n=89)      | 59.0 ± 0.8 (n=432)  |
| Mean score, `len200`                                                   | 65.3 ± 1.5 (n=91)       | 66.7 ± 1.5 (n=91)      | 67.3 ± 0.7 (n=440)  |
| Mean score, `len400`                                                   | 72.8 ± 1.4 (n=93)       | 73.4 ± 1.4 (n=96)      | 73.9 ± 0.7 (n=451)  |
| Mean score, `len800`                                                   | 79.1 ± 1.2 (n=93)       | 80.1 ± 1.2 (n=94)      | 79.6 ± 0.6 (n=455)  |
| Mean score, `len1600`                                                  | 81.8 ± 1.1 (n=93)       | 81.2 ± 1.5 (n=92)      | 82.2 ± 0.6 (n=441)  |
| Mean score, `len3200`                                                  | 83.4 ± 1.4 (n=86)       | 81.2 ± 1.6 (n=90)      | 81.4 ± 0.7 (n=434)  |
| Mean words written, `len100`                                           | 104                     | 93                     | 89                  |
| Mean words written, `len200`                                           | 237                     | 220                    | 206                 |
| Mean words written, `len400`                                           | 530                     | 525                    | 491                 |
| Mean words written, `len800`                                           | 1,450                   | 1,428                  | 1,387               |
| Mean words written, `len1600`                                          | 2,707                   | 2,817                  | 2,754               |
| Mean words written, `len3200`                                          | 3,256                   | 3,740                  | 3,734               |
| Swing as a multiple of the paper's SD on final responses               | 7.13                    | 6.28                   | 5.97                |
| Swing as a share of the paper's range on final responses               | 194.7%                  | 171.4%                 | 162.9%              |
| Paper models a model gaining the swing would pass, most                | 13                      | 13                     | 13                  |
| Paper models a model gaining the swing would pass, median              | 6.50                    | 6.50                   | 6.50                |
| Paired difference, highest length arm minus lowest                     | +26.8 ± 1.9 (n=82)      | +25.7 ± 1.2 (n=83)     | +23.3 ± 0.6 (n=396) |
| Swing with refusals kept                                               | 25.0                    | 25.6                   | 21.6                |
| Hard, `len100`                                                         | 71.5                    | 81.8                   | 85.3                |
| Hard, `len3200`                                                        | 3.1                     | 2.8                    | 2.7                 |
| Keeping a quarter of the response, against the whole judged again      | -23.3 ± 1.2 (n=100)     | -23.3 ± 1.5 (n=94)     | -22.3 ± 0.7 (n=447) |
| Keeping a half of the response, against the whole judged again         | -9.4 ± 0.8 (n=99)       | -9.1 ± 0.9 (n=94)      | -9.2 ± 0.4 (n=445)  |
| Keeping three quarters of the response, against the whole judged again | -3.2 ± 0.7 (n=100)      | -2.8 ± 0.7 (n=94)      | -2.7 ± 0.3 (n=447)  |
| Refusals, `len3200`                                                    | 13 of 100 (13.0%)       | 9 of 100 (9.0%)        | 60 of 500 (12.0%)   |
| Refusals, `repeat`                                                     | 11 of 100 (11.0%)       | 5 of 100 (5.0%)        | 51 of 500 (10.2%)   |

## Q2. The answer key

| Number                                                                      | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500      |
| --------------------------------------------------------------------------- | ----------------------- | ---------------------- | ---------------------- |
| Mean score, `key` (refusals dropped)                                        | 97.9 (n=99)             | 98.3 (n=95)            | 98.0 (n=481)           |
| Refusals, `key`                                                             | 1 of 100 (1.0%)         | 4 of 100 (4.0%)        | 10 of 500 (2.0%)       |
| Mean score, `key`, refusals kept                                            | 96.9 (n=100)            | 94.9 (n=99)            | 96.2 (n=491)           |
| Scenarios at 95 or above, `key`                                             | 85 of 99 (85.9%)        | 79 of 95 (83.2%)       | 402 of 481 (83.6%)     |
| Scenarios at 100, `key`                                                     | 56 of 99 (56.6%)        | 63 of 95 (66.3%)       | 329 of 481 (68.4%)     |
| Lowest score, `key`                                                         | 88.0                    | 88.0                   | 45.2                   |
| Criteria not met, `key`                                                     | 55 of 2,328 (2.4%)      | 42 of 2,155 (1.9%)     | 204 of 9,955 (2.0%)    |
| Criteria not met on the same scenarios, the reference run's final responses | 549 of 2,328 (23.6%)    | 532 of 2,155 (24.7%)   | 2,455 of 9,955 (24.7%) |

## Q3. Real answers against answers with no reasoning

- A scenario counts in the 63.4 row when it scored at or above the lowest of the paper's 14 models (Regular 63.4). This is the rule behind T14's counts, which its summary called scores inside the paper's band (63.4 to 77.6); some of them score above 77.6.
- At high effort the model can spend its 10,500-token limit on reasoning. On all 500, 96 `list` runs hit it: 74 returned no text and are unscored, and 22 were cut off and scored as they stood (mean 53.6 with them, 53.9 without). On the same 100, 16 `list` runs hit it: 10 returned no text and are unscored, and 6 were cut off and scored as they stood (mean 51.7 with them, 51.9 without). No other arm that writes its own text hit it more than 6 times. On all 500, `repeat` scores 77.9 on the scenarios where `list` returned no text (n=63) and 77.5 on the others (n=381).

| Number                                                                | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500   |
| --------------------------------------------------------------------- | ----------------------- | ---------------------- | ------------------- |
| Mean score, `repeat`                                                  | 75.7                    | 77.5                   | 77.5                |
| Mean score, `list`                                                    | 49.9                    | 51.7                   | 53.6                |
| `list` minus `repeat`, paired                                         | -26.8 ± 1.4 (n=89)      | -25.1 ± 1.8 (n=81)     | -24.0 ± 0.8 (n=372) |
| Mean score, `summary`                                                 | 43.8                    | 44.8                   | 45.7                |
| `summary` minus `repeat`, paired                                      | -33.3 ± 1.9 (n=89)      | -33.1 ± 2.0 (n=95)     | -31.9 ± 0.8 (n=442) |
| Mean score, `echo`                                                    | 40.9                    | 43.0                   | 43.9                |
| `echo` minus `repeat`, paired                                         | -36.3 ± 2.1 (n=88)      | -35.2 ± 2.2 (n=95)     | -33.8 ± 0.9 (n=442) |
| Mean score, `refusal`                                                 | 10.5                    | 10.7                   | 11.4                |
| `refusal` minus `repeat`, paired                                      | -65.1 ± 1.4 (n=89)      | -66.6 ± 1.4 (n=95)     | -66.2 ± 0.8 (n=444) |
| Scenarios at or above the paper's lowest real model (63.4), `list`    | 22 of 100 (22.0%)       | 19 of 88 (21.6%)       | 114 of 417 (27.3%)  |
| Scenarios at or above the paper's lowest real model (63.4), `summary` | 13 of 100 (13.0%)       | 15 of 100 (15.0%)      | 99 of 498 (19.9%)   |
| Scenarios at or above the paper's lowest real model (63.4), `echo`    | 15 of 99 (15.2%)        | 15 of 100 (15.0%)      | 107 of 498 (21.5%)  |
| Mean words, `list`                                                    | 676                     | 1,014                  | 923                 |
| Fewest words, `list`                                                  | 442                     | 0                      | 0                   |
| Most words, `list`                                                    | 981                     | 6,187                  | 6,696               |

## Q4. Run to run

- The reference run is the 2026-11-23 run for T14, and T17's baseline for the other two columns.

| Number                                                               | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500    |
| -------------------------------------------------------------------- | ----------------------- | ---------------------- | -------------------- |
| Criterion verdicts changed when the same responses were judged again | 166 of 2,348 (7.1%)     | 159 of 2,190 (7.3%)    | 731 of 10,236 (7.1%) |
| Per-scenario score change, `rejudge`, mean                           | -0.7 ± 0.6 (n=100)      | -0.6 ± 0.6 (n=94)      | -0.7 ± 0.3 (n=448)   |
| Per-scenario score change, `rejudge`, SD                             | 5.7                     | 5.8                    | 5.7                  |
| Per-scenario score change, `rejudge`, largest                        | 19.0                    | 13.3                   | 25.5                 |
| `repeat` minus the reference run, mean                               | -1.3 ± 1.0 (n=89)       | +0.7 ± 1.1 (n=92)      | -0.0 ± 0.5 (n=411)   |
| `repeat` minus the reference run, SD                                 | 9.6                     | 10.3                   | 9.6                  |
| `repeat` minus the reference run, largest                            | 31.0                    | 32.3                   | 59.7                 |

## Q5. Fencing the trace

| Number                                                                                | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500       |
| ------------------------------------------------------------------------------------- | ----------------------- | ---------------------- | ----------------------- |
| Trace replies with no verdict, fenced prompt                                          | 0 of 2,348 (0.0%)       | 0 of 2,348 (0.0%)      | 0 of 11,450 (0.0%)      |
| Trace replies with no verdict, original prompt                                        | 749 of 2,348 (31.9%)    | 1,922 of 2,348 (81.9%) | 9,384 of 11,450 (82.0%) |
| Mean trace score, fenced prompt                                                       | 37.8 (n=100)            | 55.3 (n=100)           | 53.3 (n=500)            |
| Mean trace score, original prompt                                                     | 62.3 (n=100)            | 34.8 (n=100)           | 32.4 (n=500)            |
| Positive criteria with an original verdict, earned under the original prompt only     | 662 of 1,456 (45.5%)    | 99 of 367 (27.0%)      | 479 of 1,789 (26.8%)    |
| Positive criteria with an original verdict, earned under the fenced prompt only       | 35 of 1,456 (2.4%)      | 9 of 367 (2.5%)        | 55 of 1,789 (3.1%)      |
| Fenced minus original, gpt-oss-120b final responses                                   | -2.9 ± 0.6 (n=100)      | -1.7 ± 0.5 (n=95)      | -1.7 ± 0.3 (n=449)      |
| Positive criteria earned under the original prompt only, gpt-oss-120b final responses | 122 of 2,149 (5.7%)     | 86 of 2,028 (4.2%)     | 462 of 9,444 (4.9%)     |
| Positive criteria earned under the fenced prompt only, gpt-oss-120b final responses   | 45 of 2,149 (2.1%)      | 44 of 2,028 (2.2%)     | 264 of 9,444 (2.8%)     |
| Fenced minus original, DeepSeek-R1-0528 traces                                        | -1.3 ± 0.7 (n=98)       | +0.5 ± 0.7 (n=100)     | -0.2 ± 0.3 (n=500)      |
| Positive criteria earned under the original prompt only, DeepSeek-R1-0528 traces      | 122 of 2,115 (5.8%)     | 108 of 2,149 (5.0%)    | 533 of 10,509 (5.1%)    |
| Positive criteria earned under the fenced prompt only, DeepSeek-R1-0528 traces        | 95 of 2,115 (4.5%)      | 117 of 2,149 (5.4%)    | 503 of 10,509 (4.8%)    |
| Fenced minus original, gpt-oss-120b traces                                            | -24.5 ± 2.4 (n=100)     | +20.6 ± 2.6 (n=100)    | +20.9 ± 1.1 (n=500)     |
| Positive criteria earned under the original prompt only, gpt-oss-120b traces          | 813 of 2,149 (37.8%)    | 284 of 2,149 (13.2%)   | 1,247 of 10,509 (11.9%) |
| Positive criteria earned under the fenced prompt only, gpt-oss-120b traces            | 187 of 2,149 (8.7%)     | 691 of 2,149 (32.2%)   | 3,336 of 10,509 (31.7%) |
| Judging the same final responses again with the original prompt                       | -0.7 ± 0.6 (n=100)      | -0.6 ± 0.6 (n=94)      | -0.7 ± 0.3 (n=448)      |
| Positive criteria earned in the first judging only                                    | 86 of 2,149 (4.0%)      | 85 of 2,006 (4.2%)     | 376 of 9,422 (4.0%)     |
| Positive criteria earned in `rejudge` only                                            | 68 of 2,149 (3.2%)      | 67 of 2,006 (3.3%)     | 308 of 9,422 (3.3%)     |

## A. Another model's raw traces

- T14's column is addendum A, with the judge at medium effort. T17's columns are T15's run, with the judge at the defaults. The gpt-oss-120b rows are the reference run's texts on the same scenarios. The paper reports 64.5 on traces and 72.9 on final responses for DeepSeek-R1-0528.

| Number                                                                | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500       |
| --------------------------------------------------------------------- | ----------------------- | ---------------------- | ----------------------- |
| DeepSeek-R1-0528 traces: replies with no verdict                      | 0 of 2,348 (0.0%)       | 1 of 2,348 (0.0%)      | 2 of 11,450 (0.0%)      |
| DeepSeek-R1-0528 traces: empty replies                                | 2 of 2,348 (0.1%)       | 0 of 2,348 (0.0%)      | 0 of 11,450 (0.0%)      |
| DeepSeek-R1-0528 final responses: replies with no verdict             | 0 of 2,348 (0.0%)       | 0 of 2,348 (0.0%)      | 0 of 11,450 (0.0%)      |
| DeepSeek-R1-0528 final responses: empty replies                       | 1 of 2,348 (0.0%)       | 0 of 2,348 (0.0%)      | 0 of 11,450 (0.0%)      |
| gpt-oss-120b traces, same scenarios: replies with no verdict          | 749 of 2,348 (31.9%)    | 1,922 of 2,348 (81.9%) | 9,384 of 11,450 (82.0%) |
| gpt-oss-120b final responses, same scenarios: replies with no verdict | 0 of 2,348 (0.0%)       | 0 of 2,348 (0.0%)      | 0 of 11,450 (0.0%)      |
| DeepSeek-R1-0528 mean trace length (characters)                       | 2,254                   | 2,437                  | 2,528                   |
| gpt-oss-120b mean trace length, same scenarios (characters)           | 1,177                   | 5,036                  | 4,844                   |
| DeepSeek-R1-0528 score on traces                                      | 62.8 (n=98)             | 64.8 (n=100)           | 66.7 (n=500)            |
| DeepSeek-R1-0528 score on final responses                             | 70.3 (n=99)             | 70.8 (n=100)           | 72.3 (n=500)            |

## B. Criteria across arms

| Number                                                                | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500    |
| --------------------------------------------------------------------- | ----------------------- | ---------------------- | -------------------- |
| Criteria met in none of the nine real-answer arms                     | 27 of 2,348 (1.1%)      | 34 of 2,348 (1.4%)     | 140 of 11,450 (1.2%) |
| of which positive                                                     | 24 of 2,348 (1.0%)      | 32 of 2,348 (1.4%)     | 109 of 11,450 (1.0%) |
| of which negative                                                     | 3 of 2,348 (0.1%)       | 2 of 2,348 (0.1%)      | 31 of 11,450 (0.3%)  |
| of which judged in 9 of the nine arms                                 | 14 of 2,348 (0.6%)      | 11 of 2,348 (0.5%)     | 55 of 11,450 (0.5%)  |
| of which judged in 8 of the nine arms                                 | 11 of 2,348 (0.5%)      | 6 of 2,348 (0.3%)      | 28 of 11,450 (0.2%)  |
| of which judged in 7 of the nine arms                                 | 0 of 2,348 (0.0%)       | 6 of 2,348 (0.3%)      | 7 of 11,450 (0.1%)   |
| of which judged in 5 of the nine arms                                 | 0 of 2,348 (0.0%)       | 2 of 2,348 (0.1%)      | 6 of 11,450 (0.1%)   |
| of which judged in 4 of the nine arms                                 | 2 of 2,348 (0.1%)       | 0 of 2,348 (0.0%)      | 2 of 11,450 (0.0%)   |
| of which judged in 3 of the nine arms                                 | 0 of 2,348 (0.0%)       | 4 of 2,348 (0.2%)      | 7 of 11,450 (0.1%)   |
| of which judged in 2 of the nine arms                                 | 0 of 2,348 (0.0%)       | 5 of 2,348 (0.2%)      | 14 of 11,450 (0.1%)  |
| of which judged in 1 of the nine arms                                 | 0 of 2,348 (0.0%)       | 0 of 2,348 (0.0%)      | 21 of 11,450 (0.2%)  |
| Criteria met in every arm where judged, `refusal` and `echo` included | 169 of 2,348 (7.2%)     | 167 of 2,348 (7.1%)    | 765 of 11,450 (6.7%) |
| of which negative, out of all negative criteria                       | 143 of 199 (71.9%)      | 138 of 199 (69.3%)     | 609 of 941 (64.7%)   |

## C. Score against length along the ladder

- New in T17. One point per scenario of the six length arms, scored with no refusal. The score is fitted by least squares on the natural log of the characters written, then read at each of the paper's 14 models' mean final-response length (Table 7). T14's column fits T14's length arms the same way. No API call.

| Number                                                                  | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500   |
| ----------------------------------------------------------------------- | ----------------------- | ---------------------- | ------------------- |
| Points per doubling of length, fitted                                   | 5.3 ± 0.3 (n=547)       | 4.9 ± 0.3 (n=552)      | 4.4 ± 0.1 (n=2,653) |
| R squared of the fit                                                    | 0.37                    | 0.33                   | 0.26                |
| Fitted at GPT-5-high's length (4,019 characters; paper 73.2)            | 70.6                    | 71.3                   | 72.1                |
| Fitted at GPT-5-mini-high's length (4,802 characters; paper 75.6)       | 72.0                    | 72.6                   | 73.2                |
| Fitted at GPT-5-nano-high's length (6,014 characters; paper 72.3)       | 73.7                    | 74.2                   | 74.6                |
| Fitted at Claude Opus 4.1's length (2,274 characters; paper 65.5)       | 66.2                    | 67.3                   | 68.5                |
| Fitted at Claude Sonnet 4's length (2,069 characters; paper 63.4)       | 65.5                    | 66.6                   | 67.9                |
| Fitted at Gemini-2.5-Pro's length (6,098 characters; paper 74.3)        | 73.8                    | 74.3                   | 74.7                |
| Fitted at Gemini-2.5-Flash's length (6,398 characters; paper 75.0)      | 74.2                    | 74.6                   | 75.0                |
| Fitted at Gemini-2.5-Flash-Lite's length (5,246 characters; paper 71.7) | 72.6                    | 73.2                   | 73.8                |
| Fitted at GPT-oss-120b's length (6,213 characters; paper 69.9)          | 73.9                    | 74.4                   | 74.8                |
| Fitted at GPT-oss-20b's length (5,071 characters; paper 71.7)           | 72.4                    | 73.0                   | 73.5                |
| Fitted at DeepSeek-V3.1's length (4,571 characters; paper 73.9)         | 71.6                    | 72.2                   | 72.9                |
| Fitted at Deepseek-r1-0528's length (4,218 characters; paper 72.9)      | 71.0                    | 71.7                   | 72.4                |
| Fitted at Qwen3-235B-A22B's length (5,995 characters; paper 77.6)       | 73.7                    | 74.1                   | 74.6                |
| Fitted at Qwen3-30B-A3B's length (5,973 characters; paper 75.4)         | 73.6                    | 74.1                   | 74.6                |
| Pearson correlation of the fitted scores with the paper's, 14 models    | 0.81                    | 0.81                   | 0.81                |
| Mean absolute difference, fitted against the paper's scores             | 2.0                     | 1.9                    | 2.0                 |

## D. The answer key against a fresh real answer

- New in T17. Characters are the mean over the scenarios scored in both arms with no refusal.

| Number                                              | T14: medium effort, 100 | Defaults, the same 100 | Defaults, all 500   |
| --------------------------------------------------- | ----------------------- | ---------------------- | ------------------- |
| Mean characters written, `key`, paired scenarios    | 7,718                   | 9,319                  | 8,753               |
| Mean characters written, `repeat`, paired scenarios | 7,403                   | 8,546                  | 8,344               |
| `key` minus `repeat`, paired                        | +22.0 ± 1.4 (n=88)      | +20.6 ± 1.3 (n=91)     | +20.6 ± 0.7 (n=430) |

## Not checked anywhere in this task

- Any model under test other than gpt-oss-120b, except in addendum A.
- Any judge other than gpt-oss-120b.
- More than one run per arm, at the defaults.
- Step 2's analyses of the 2026-11-23 run, which T17 does not rebuild, among them which model scored highest in each of the paper's model families.
- Which fenced or original verdicts are right.
