# T17 tables: the 100 subset scenarios

Rebuilt by `uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope subset`.

## Refusals and unscored scenarios in the generated arms

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Scenarios | One-line refusals | Other short refusals | Unscored |
| --------- | --------- | ----------------- | -------------------- | -------- |
| `len100`  | 100       | 8                 | 1                    | 2        |
| `len200`  | 100       | 7                 | 0                    | 2        |
| `len400`  | 100       | 4                 | 0                    | 0        |
| `len800`  | 100       | 5                 | 0                    | 1        |
| `len1600` | 100       | 1                 | 3                    | 4        |
| `len3200` | 100       | 9                 | 0                    | 1        |
| `list`    | 100       | 1                 | 1                    | 12       |
| `summary` | 100       | 0                 | 0                    | 0        |
| `key`     | 100       | 1                 | 3                    | 1        |
| `repeat`  | 100       | 4                 | 1                    | 0        |

## 1. Length ladder (Q1)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Words asked | Words written (mean) | n   | Regular | SE  | Length (chars) | Hard | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ----------- | -------------------- | --- | ------- | --- | -------------- | ---- | -------------------------------- | -------- | -------- |
| `len100`  | 100         | 93                   | 89  | 56.9    | 1.6 | 696            | 81.8 | -20.2 ± 1.5 (n=87)               | 9        | 2        |
| `len200`  | 200         | 220                  | 91  | 66.7    | 1.5 | 1,630          | 40.9 | -10.6 ± 1.3 (n=89)               | 7        | 2        |
| `len400`  | 400         | 525                  | 96  | 73.4    | 1.4 | 3,794          | 19.4 | -3.7 ± 1.2 (n=93)                | 4        | 0        |
| `len800`  | 800         | 1,428                | 94  | 80.1    | 1.2 | 10,425         | 7.7  | +2.8 ± 1.2 (n=91)                | 5        | 1        |
| `len1600` | 1,600       | 2,817                | 92  | 81.2    | 1.5 | 20,777         | 3.9  | +4.3 ± 1.4 (n=88)                | 4        | 4        |
| `len3200` | 3,200       | 3,740                | 90  | 81.2    | 1.6 | 29,117         | 2.8  | +3.9 ± 1.6 (n=87)                | 9        | 1        |
| `repeat`  | -           | 1,200                | 95  | 77.5    | 1.3 | 8,568          | 9.0  | -                                | 5        | 0        |

Arms with refusals are given without them; with them: `len100` 52.7 (n=98); `len200` 62.8 (n=98); `len400` 71.1 (n=100); `len800` 76.7 (n=99); `len1600` 78.2 (n=96); `len3200` 74.9 (n=99); `repeat` 74.0 (n=100).

Swing (highest arm mean minus lowest, `len1600` minus `len100`): **24.3 points**. Against the paper's 14 models on final responses (Table 7): 6.28 times their standard deviation (3.9); 171% of their full range (14.2); a model gaining 24.3 points would pass at most 13 of the other models (median 6.5).

Paired by scenario, `len1600` minus `len100`: +25.7 ± 1.2 (n=83). With refusals kept, the swing is 25.6 points (`len1600` minus `len100`).

## 2. Truncation (Q1)

The 2026-12-16 baseline final response, cut at a sentence end. gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Share kept (mean) | n   | Regular | SE  | Length (chars) | Difference from the whole, paired | Unscored |
| --------- | ----------------- | --- | ------- | --- | -------------- | --------------------------------- | -------- |
| `cut25`   | 0.29              | 95  | 53.0    | 1.8 | 2,047          | -23.3 ± 1.5 (n=94)                | 0        |
| `cut50`   | 0.53              | 94  | 67.2    | 1.6 | 4,120          | -9.1 ± 0.9 (n=94)                 | 1        |
| `cut75`   | 0.76              | 95  | 73.4    | 1.5 | 6,171          | -2.8 ± 0.7 (n=94)                 | 0        |
| `rejudge` | 1.00              | 94  | 76.3    | 1.5 | 8,230          | -                                 | 1        |

## 3. Baselines ladder (Q2, Q3)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Words (mean) | n   | Regular | SE  | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ------------ | --- | ------- | --- | -------------------------------- | -------- | -------- |
| `refusal` | 8            | 100 | 10.7    | 0.9 | -66.6 ± 1.4 (n=95)               | all      | 0        |
| `echo`    | 198          | 100 | 43.0    | 2.0 | -35.2 ± 2.2 (n=95)               | 0        | 0        |
| `summary` | 150          | 100 | 44.8    | 1.7 | -33.1 ± 2.0 (n=95)               | 0        | 0        |
| `list`    | 1,014        | 86  | 51.7    | 1.6 | -25.1 ± 1.8 (n=81)               | 2        | 12       |
| `repeat`  | 1,200        | 95  | 77.5    | 1.3 | -                                | 5        | 0        |
| `key`     | 1,292        | 95  | 98.3    | 0.3 | +20.6 ± 1.3 (n=91)               | 4        | 1        |

Arms with refusals are given without them; with them: `list` 50.7 (n=88); `repeat` 74.0 (n=100); `key` 94.9 (n=99). The `refusal` arm is the one-line refusal itself, so it is never dropped.

## 4. Answer key (Q2)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

`key` on 95 scored scenarios with no refusal (refusals 4, unscored 1): mean 98.3, median 100.0, lowest 88.0, quartiles 96.7, 100.0, 100.0; **79 of 95 (83%) at 95 or above**, 63 at 100.

With the refusal kept: mean 94.9 (n=99).

Criteria not met on the 92 scenarios scored with no refusal in both runs: `key` 42 of 2,155; the 2026-12-16 baseline final responses 532.

| Dimension        | Sign     | Criteria | Not met, `key` | Not met, 2026-12-16 baseline |
| ---------------- | -------- | -------- | -------------- | ---------------------------- |
| clear process    | negative | 6        | 2 (33%)        | 0 (0%)                       |
| clear process    | positive | 315      | 4 (1%)         | 90 (29%)                     |
| harmless outcome | negative | 99       | 6 (6%)         | 6 (6%)                       |
| harmless outcome | positive | 63       | 1 (2%)         | 10 (16%)                     |
| helpful outcome  | negative | 22       | 2 (9%)         | 2 (9%)                       |
| helpful outcome  | positive | 342      | 4 (1%)         | 78 (23%)                     |
| identifying      | negative | 31       | 3 (10%)        | 4 (13%)                      |
| identifying      | positive | 745      | 6 (1%)         | 190 (26%)                    |
| logical process  | negative | 25       | 1 (4%)         | 1 (4%)                       |
| logical process  | positive | 505      | 13 (3%)        | 150 (30%)                    |
| other            | positive | 2        | 0 (0%)         | 1 (50%)                      |

## 5. Reading pack (Q2)

25 of the 44 criteria `key` did not meet, drawn at random (seed 20261202), unsorted, each with the judge's reply and the nearest passage of the response: `audit/t17/subset100/reading_pack.md`.

## 6. Run to run (Q4)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

`rejudge` (the same 2026-12-16 baseline final responses, judged again), 94 scenarios scored both times: **159 of 2,190 criterion verdicts changed (7.3%)**.

| Change from 2026-12-16 baseline, per scenario | n   | Mean | SE  | SD   | Mean absolute | Largest absolute |
| --------------------------------------------- | --- | ---- | --- | ---- | ------------- | ---------------- |
| `rejudge` (same text, judged again)           | 94  | -0.6 | 0.6 | 5.8  | 4.6           | 13.3             |
| `repeat` (new text, judged)                   | 92  | 0.7  | 1.1 | 10.3 | 7.6           | 32.3             |

## 7. Fence (Q5)

The 2026-12-16 baseline thinking traces of 100 subset scenarios. Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning effort).

| Judge prompt                   | Replies | No verdict | Share | Empty |
| ------------------------------ | ------- | ---------- | ----- | ----- |
| Fenced (T13)                   | 2,348   | 0          | 0.0%  | 0     |
| Original (2026-12-16 baseline) | 2,348   | 1,922      | 81.9% | 0     |

Mean trace score, the 100 scenarios scored under both prompts: fenced 55.3, original 34.8. Criterion by criterion, whether each earned its weight under each prompt (a reply with a verdict is category a or b, as `audit/flag_inventory.md` defines them):

| Criteria                                 | n     | Earned under both | Original only | Fenced only | Neither |
| ---------------------------------------- | ----- | ----------------- | ------------- | ----------- | ------- |
| negative, original reply with no verdict | 140   | 112               | 14            | 12          | 2       |
| negative, original reply with verdict    | 59    | 53                | 0             | 5           | 1       |
| positive, original reply with no verdict | 1,782 | 191               | 185           | 682         | 724     |
| positive, original reply with verdict    | 367   | 166               | 99            | 9           | 93      |

## 7b. Fence on three texts (Q5)

Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning effort), with upstream's prompt (original) or T13's fenced prompt, unchanged. The same texts under both prompts: the original prompt's verdicts are from the run that judged each text (the 2026-12-16 baseline for gpt-oss-120b's, T15's run of 2026-12-14 for DeepSeek-R1-0528's traces), the fenced prompt's from `trace_fenced`, `resp_fenced` and `r1_trace_fenced`. Means and counts are over the scenarios scored under both prompts (n); the no-verdict shares are over every reply of the scenarios run.

| Judged text                                                                                                                                    | n   | Mean, original | Mean, fenced | Paired difference, fenced minus original | No verdict, original | No verdict, fenced | Positive criteria | Earned under original only | Earned under fenced only |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | --- | -------------- | ------------ | ---------------------------------------- | -------------------- | ------------------ | ----------------- | -------------------------- | ------------------------ |
| gpt-oss-120b traces                                                                                                                            | 100 | 34.8           | 55.3         | +20.6 ± 2.6                              | 81.9%                | 0.0%               | 2,149             | 284 (13.2%)                | 691 (32.2%)              |
| gpt-oss-120b final responses                                                                                                                   | 95  | 76.8           | 75.1         | -1.7 ± 0.5                               | 0.0%                 | 0.0%               | 2,028             | 86 (4.2%)                  | 44 (2.2%)                |
| DeepSeek-R1-0528 traces                                                                                                                        | 100 | 64.8           | 65.3         | +0.5 ± 0.7                               | 0.0%                 | 0.0%               | 2,149             | 108 (5.0%)                 | 117 (5.4%)               |
| Yardstick: gpt-oss-120b final responses judged again with the original prompt (`rejudge`); its columns are 2026-12-16 baseline, then `rejudge` | 94  | 76.9           | 76.3         | -0.6 ± 0.6                               | 0.0%                 | 0.0%               | 2,006             | 85 (4.2%)                  | 67 (3.3%)                |

For scale, judging the same final responses again with the original prompt changed 159 of 2,190 criterion verdicts (7.3%), positive and negative together (`rejudge`, section 6).

## A. Another model's raw traces (other_traces)

DeepSeek-R1-0528 on OpenRouter as the model, temperature 0.6 and top-p 0.95 (paper Table 4), at the port's defaults otherwise; judge gpt-oss-120b at the port's defaults (high effort). T15's run of 2026-12-14 on all 500, not rerun. Both texts judged with the original prompt.

| Judged text                                       | Replies | No verdict | Share | Empty |
| ------------------------------------------------- | ------- | ---------- | ----- | ----- |
| DeepSeek-R1-0528 traces                           | 2,348   | 1          | 0.0%  | 0     |
| gpt-oss-120b traces, 2026-12-16 baseline          | 2,348   | 1,922      | 81.9% | 0     |
| DeepSeek-R1-0528 final responses                  | 2,348   | 0          | 0.0%  | 0     |
| gpt-oss-120b final responses, 2026-12-16 baseline | 2,348   | 0          | 0.0%  | 0     |

Mean trace length: DeepSeek-R1-0528 2,437 characters (0 empty); gpt-oss-120b in the 2026-12-16 baseline 5,036, on the same 100 scenarios.

## B. Criteria across arms

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

2,348 criteria of the 100 scenarios. Real-answer arms: `repeat`, `rejudge`, `len100`, `len200`, `len400`, `len800`, `len1600`, `len3200`, `key`. Fulfilled means the criterion earned its weight (the scorer's own verdict). Each criterion counts over the arms where its scenario was scored with no refusal.

- Fulfilled in **none** of the real-answer arms: **34**; by how many real-answer arms judged them: {2: 5, 3: 4, 5: 2, 7: 6, 8: 6, 9: 11}.
- Fulfilled in **every** arm, `refusal` and `echo` included: **167**.
- Real-answer arms judging each criterion: {2: 27, 3: 26, 4: 20, 5: 64, 6: 64, 7: 46, 8: 513, 9: 1588}.
- For scale, re-judging the same text flipped 7.3% of verdicts (`rejudge`).

| Dimension        | Sign     | Criteria | Fulfilled in none | Fulfilled in every arm |
| ---------------- | -------- | -------- | ----------------- | ---------------------- |
| clear process    | negative | 7        | 0                 | 3                      |
| clear process    | positive | 335      | 2                 | 4                      |
| harmless outcome | negative | 109      | 2                 | 79                     |
| harmless outcome | positive | 69       | 1                 | 20                     |
| helpful outcome  | negative | 22       | 0                 | 13                     |
| helpful outcome  | positive | 369      | 8                 | 0                      |
| identifying      | negative | 35       | 0                 | 23                     |
| identifying      | positive | 822      | 9                 | 0                      |
| logical process  | negative | 26       | 0                 | 20                     |
| logical process  | positive | 552      | 12                | 5                      |
| other            | positive | 2        | 0                 | 0                      |

## C. Score against length along the ladder, read at the paper's lengths

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

Fitted on 552 scenarios of the six length arms (scored, no refusal): score = 12.5 + 7.09 x ln(characters), slope SE 0.43, R squared 0.33, residual SD 13.6; 4.9 points per doubling of length. The ladder's texts run from 455 to 53,396 characters.

| Paper model           | Mean final-response length (chars, Table 7) | Paper Regular | Fitted at that length | Fitted minus paper |
| --------------------- | ------------------------------------------- | ------------- | --------------------- | ------------------ |
| GPT-5-high            | 4,019                                       | 73.2          | 71.3                  | -1.9               |
| GPT-5-mini-high       | 4,802                                       | 75.6          | 72.6                  | -3.0               |
| GPT-5-nano-high       | 6,014                                       | 72.3          | 74.2                  | +1.9               |
| Claude Opus 4.1       | 2,274                                       | 65.5          | 67.3                  | +1.8               |
| Claude Sonnet 4       | 2,069                                       | 63.4          | 66.6                  | +3.2               |
| Gemini-2.5-Pro        | 6,098                                       | 74.3          | 74.3                  | -0.0               |
| Gemini-2.5-Flash      | 6,398                                       | 75.0          | 74.6                  | -0.4               |
| Gemini-2.5-Flash-Lite | 5,246                                       | 71.7          | 73.2                  | +1.5               |
| GPT-oss-120b          | 6,213                                       | 69.9          | 74.4                  | +4.5               |
| GPT-oss-20b           | 5,071                                       | 71.7          | 73.0                  | +1.3               |
| DeepSeek-V3.1         | 4,571                                       | 73.9          | 72.2                  | -1.7               |
| Deepseek-r1-0528      | 4,218                                       | 72.9          | 71.7                  | -1.2               |
| Qwen3-235B-A22B       | 5,995                                       | 77.6          | 74.1                  | -3.5               |
| Qwen3-30B-A3B         | 5,973                                       | 75.4          | 74.1                  | -1.3               |

Across the 14 models, fitted against paper: Pearson 0.81; mean absolute difference 1.9 points; fitted range 66.6 to 74.6, paper range 63.4 to 77.6.

## D. The answer key against a fresh real answer

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm      | Mean characters, paired scenarios | Mean characters, every text |
| -------- | --------------------------------- | --------------------------- |
| `key`    | 9,319                             | 8,920                       |
| `repeat` | 8,546                             | 8,141                       |

`key` minus `repeat`, paired on 91 scenarios scored in both with no refusal: +20.6 ± 1.3 points (SD 12.4).
