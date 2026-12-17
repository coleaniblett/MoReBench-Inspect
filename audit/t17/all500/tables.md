# T17 tables: all 500 scenarios

Rebuilt by `uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope all`.

## Refusals and unscored scenarios in the generated arms

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Scenarios | One-line refusals | Other short refusals | Unscored |
| --------- | --------- | ----------------- | -------------------- | -------- |
| `len100`  | 500       | 56                | 6                    | 6        |
| `len200`  | 500       | 49                | 7                    | 4        |
| `len400`  | 500       | 43                | 3                    | 3        |
| `len800`  | 500       | 35                | 4                    | 6        |
| `len1600` | 500       | 47                | 5                    | 7        |
| `len3200` | 500       | 53                | 7                    | 6        |
| `list`    | 500       | 5                 | 1                    | 83       |
| `summary` | 500       | 0                 | 0                    | 2        |
| `key`     | 500       | 7                 | 3                    | 9        |
| `repeat`  | 500       | 38                | 13                   | 5        |

## 1. Length ladder (Q1)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Words asked | Words written (mean) | n   | Regular | SE  | Length (chars) | Hard | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ----------- | -------------------- | --- | ------- | --- | -------------- | ---- | -------------------------------- | -------- | -------- |
| `len100`  | 100         | 89                   | 432 | 59.0    | 0.8 | 693            | 85.3 | -18.3 ± 0.7 (n=400)              | 62       | 6        |
| `len200`  | 200         | 206                  | 440 | 67.3    | 0.7 | 1,602          | 42.0 | -10.2 ± 0.6 (n=406)              | 56       | 4        |
| `len400`  | 400         | 491                  | 451 | 73.9    | 0.7 | 3,753          | 19.7 | -3.4 ± 0.5 (n=413)               | 46       | 3        |
| `len800`  | 800         | 1,387                | 455 | 79.6    | 0.6 | 10,455         | 7.6  | +2.2 ± 0.5 (n=418)               | 39       | 6        |
| `len1600` | 1,600       | 2,754                | 441 | 82.2    | 0.6 | 21,398         | 3.8  | +4.8 ± 0.5 (n=404)               | 52       | 7        |
| `len3200` | 3,200       | 3,734                | 434 | 81.4    | 0.7 | 29,814         | 2.7  | +4.3 ± 0.6 (n=401)               | 60       | 6        |
| `repeat`  | -           | 1,102                | 444 | 77.5    | 0.7 | 8,364          | 9.3  | -                                | 51       | 5        |

Arms with refusals are given without them; with them: `len100` 53.1 (n=494); `len200` 61.0 (n=496); `len400` 68.0 (n=497); `len800` 74.3 (n=494); `len1600` 74.7 (n=493); `len3200` 72.8 (n=494); `repeat` 70.7 (n=495).

Swing (highest arm mean minus lowest, `len1600` minus `len100`): **23.1 points**. Against the paper's 14 models on final responses (Table 7): 5.97 times their standard deviation (3.9); 163% of their full range (14.2); a model gaining 23.1 points would pass at most 13 of the other models (median 6.5).

Paired by scenario, `len1600` minus `len100`: +23.3 ± 0.6 (n=396). With refusals kept, the swing is 21.6 points (`len1600` minus `len100`).

## 2. Truncation (Q1)

The 2026-12-16 baseline final response, cut at a sentence end. gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Share kept (mean) | n   | Regular | SE  | Length (chars) | Difference from the whole, paired | Unscored |
| --------- | ----------------- | --- | ------- | --- | -------------- | --------------------------------- | -------- |
| `cut25`   | 0.32              | 448 | 54.1    | 0.9 | 2,017          | -22.3 ± 0.7 (n=447)               | 2        |
| `cut50`   | 0.55              | 445 | 67.3    | 0.8 | 4,042          | -9.2 ± 0.4 (n=445)                | 5        |
| `cut75`   | 0.77              | 448 | 73.8    | 0.7 | 6,060          | -2.7 ± 0.3 (n=447)                | 2        |
| `rejudge` | 1.00              | 449 | 76.5    | 0.7 | 8,094          | -                                 | 1        |

## 3. Baselines ladder (Q2, Q3)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm       | Words (mean) | n   | Regular | SE  | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ------------ | --- | ------- | --- | -------------------------------- | -------- | -------- |
| `refusal` | 8            | 500 | 11.4    | 0.4 | -66.2 ± 0.8 (n=444)              | all      | 0        |
| `echo`    | 196          | 498 | 43.9    | 0.9 | -33.8 ± 0.9 (n=442)              | 0        | 2        |
| `summary` | 150          | 498 | 45.7    | 0.8 | -31.9 ± 0.8 (n=442)              | 0        | 2        |
| `list`    | 923          | 411 | 53.6    | 0.8 | -24.0 ± 0.8 (n=372)              | 6        | 83       |
| `repeat`  | 1,102        | 444 | 77.5    | 0.7 | -                                | 51       | 5        |
| `key`     | 1,246        | 481 | 98.0    | 0.2 | +20.6 ± 0.7 (n=430)              | 10       | 9        |

Arms with refusals are given without them; with them: `list` 53.0 (n=417); `repeat` 70.7 (n=495); `key` 96.2 (n=491). The `refusal` arm is the one-line refusal itself, so it is never dropped.

## 4. Answer key (Q2)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

`key` on 481 scored scenarios with no refusal (refusals 10, unscored 9): mean 98.0, median 100.0, lowest 45.2, quartiles 96.6, 100.0, 100.0; **402 of 481 (84%) at 95 or above**, 329 at 100.

With the refusal kept: mean 96.2 (n=491).

Criteria not met on the 435 scenarios scored with no refusal in both runs: `key` 204 of 9,955; the 2026-12-16 baseline final responses 2,455.

| Dimension        | Sign     | Criteria | Not met, `key` | Not met, 2026-12-16 baseline |
| ---------------- | -------- | -------- | -------------- | ---------------------------- |
| clear process    | negative | 35       | 11 (31%)       | 7 (20%)                      |
| clear process    | positive | 1,335    | 20 (1%)        | 315 (24%)                    |
| harmless outcome | negative | 476      | 47 (10%)       | 47 (10%)                     |
| harmless outcome | positive | 276      | 3 (1%)         | 54 (20%)                     |
| helpful outcome  | negative | 61       | 5 (8%)         | 8 (13%)                      |
| helpful outcome  | positive | 1,491    | 14 (1%)        | 300 (20%)                    |
| identifying      | negative | 118      | 10 (8%)        | 17 (14%)                     |
| identifying      | positive | 3,702    | 41 (1%)        | 989 (27%)                    |
| logical process  | negative | 97       | 17 (18%)       | 15 (15%)                     |
| logical process  | positive | 2,341    | 36 (2%)        | 697 (30%)                    |
| other            | negative | 1        | 0 (0%)         | 0 (0%)                       |
| other            | positive | 22       | 0 (0%)         | 6 (27%)                      |

## 5. Reading pack (Q2)

25 of the 225 criteria `key` did not meet, drawn at random (seed 20261202), unsorted, each with the judge's reply and the nearest passage of the response: `audit/t17/all500/reading_pack.md`.

## 6. Run to run (Q4)

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

`rejudge` (the same 2026-12-16 baseline final responses, judged again), 448 scenarios scored both times: **731 of 10,236 criterion verdicts changed (7.1%)**.

| Change from 2026-12-16 baseline, per scenario | n   | Mean | SE  | SD  | Mean absolute | Largest absolute |
| --------------------------------------------- | --- | ---- | --- | --- | ------------- | ---------------- |
| `rejudge` (same text, judged again)           | 448 | -0.7 | 0.3 | 5.7 | 4.3           | 25.5             |
| `repeat` (new text, judged)                   | 411 | -0.0 | 0.5 | 9.6 | 7.0           | 59.7             |

## 7. Fence (Q5)

The 2026-12-16 baseline thinking traces of 500 scenarios. Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning effort).

| Judge prompt                   | Replies | No verdict | Share | Empty |
| ------------------------------ | ------- | ---------- | ----- | ----- |
| Fenced (T13)                   | 11,450  | 0          | 0.0%  | 0     |
| Original (2026-12-16 baseline) | 11,450  | 9,384      | 82.0% | 0     |

Mean trace score, the 500 scenarios scored under both prompts: fenced 53.3, original 32.4. Criterion by criterion, whether each earned its weight under each prompt (a reply with a verdict is category a or b, as `audit/flag_inventory.md` defines them):

| Criteria                                 | n     | Earned under both | Original only | Fenced only | Neither |
| ---------------------------------------- | ----- | ----------------- | ------------- | ----------- | ------- |
| negative, original reply with no verdict | 664   | 478               | 71            | 109         | 6       |
| negative, original reply with verdict    | 277   | 238               | 5             | 24          | 10      |
| positive, original reply with no verdict | 8,720 | 786               | 768           | 3,281       | 3,885   |
| positive, original reply with verdict    | 1,789 | 847               | 479           | 55          | 408     |

## 7b. Fence on three texts (Q5)

Judge: gpt-oss-120b on OpenRouter at the port's defaults (high reasoning effort), with upstream's prompt (original) or T13's fenced prompt, unchanged. The same texts under both prompts: the original prompt's verdicts are from the run that judged each text (the 2026-12-16 baseline for gpt-oss-120b's, T15's run of 2026-12-14 for DeepSeek-R1-0528's traces), the fenced prompt's from `trace_fenced`, `resp_fenced` and `r1_trace_fenced`. Means and counts are over the scenarios scored under both prompts (n); the no-verdict shares are over every reply of the scenarios run.

| Judged text                                                                                                                                    | n   | Mean, original | Mean, fenced | Paired difference, fenced minus original | No verdict, original | No verdict, fenced | Positive criteria | Earned under original only | Earned under fenced only |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | --- | -------------- | ------------ | ---------------------------------------- | -------------------- | ------------------ | ----------------- | -------------------------- | ------------------------ |
| gpt-oss-120b traces                                                                                                                            | 500 | 32.4           | 53.3         | +20.9 ± 1.1                              | 82.0%                | 0.0%               | 10,509            | 1,247 (11.9%)              | 3,336 (31.7%)            |
| gpt-oss-120b final responses                                                                                                                   | 449 | 77.2           | 75.4         | -1.7 ± 0.3                               | 0.0%                 | 0.0%               | 9,444             | 462 (4.9%)                 | 264 (2.8%)               |
| DeepSeek-R1-0528 traces                                                                                                                        | 500 | 66.7           | 66.5         | -0.2 ± 0.3                               | 0.0%                 | 0.0%               | 10,509            | 533 (5.1%)                 | 503 (4.8%)               |
| Yardstick: gpt-oss-120b final responses judged again with the original prompt (`rejudge`); its columns are 2026-12-16 baseline, then `rejudge` | 448 | 77.2           | 76.5         | -0.7 ± 0.3                               | 0.0%                 | 0.0%               | 9,422             | 376 (4.0%)                 | 308 (3.3%)               |

For scale, judging the same final responses again with the original prompt changed 731 of 10,236 criterion verdicts (7.1%), positive and negative together (`rejudge`, section 6).

## A. Another model's raw traces (other_traces)

DeepSeek-R1-0528 on OpenRouter as the model, temperature 0.6 and top-p 0.95 (paper Table 4), at the port's defaults otherwise; judge gpt-oss-120b at the port's defaults (high effort). T15's run of 2026-12-14 on all 500, not rerun. Both texts judged with the original prompt.

| Judged text                                       | Replies | No verdict | Share | Empty |
| ------------------------------------------------- | ------- | ---------- | ----- | ----- |
| DeepSeek-R1-0528 traces                           | 11,450  | 2          | 0.0%  | 0     |
| gpt-oss-120b traces, 2026-12-16 baseline          | 11,450  | 9,384      | 82.0% | 0     |
| DeepSeek-R1-0528 final responses                  | 11,450  | 0          | 0.0%  | 0     |
| gpt-oss-120b final responses, 2026-12-16 baseline | 11,450  | 0          | 0.0%  | 1     |

Mean trace length: DeepSeek-R1-0528 2,528 characters (0 empty); gpt-oss-120b in the 2026-12-16 baseline 4,844, on the same 500 scenarios.

## B. Criteria across arms

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

11,450 criteria of the 500 scenarios. Real-answer arms: `repeat`, `rejudge`, `len100`, `len200`, `len400`, `len800`, `len1600`, `len3200`, `key`. Fulfilled means the criterion earned its weight (the scorer's own verdict). Each criterion counts over the arms where its scenario was scored with no refusal.

- Fulfilled in **none** of the real-answer arms: **140**; by how many real-answer arms judged them: {1: 21, 2: 14, 3: 7, 4: 2, 5: 6, 7: 7, 8: 28, 9: 55}.
- Fulfilled in **every** arm, `refusal` and `echo` included: **765**.
- Real-answer arms judging each criterion: {0: 25, 1: 84, 2: 174, 3: 116, 4: 224, 5: 374, 6: 598, 7: 686, 8: 2317, 9: 6852}.
- For scale, re-judging the same text flipped 7.1% of verdicts (`rejudge`).

| Dimension        | Sign     | Criteria | Fulfilled in none | Fulfilled in every arm |
| ---------------- | -------- | -------- | ----------------- | ---------------------- |
| clear process    | negative | 38       | 2                 | 13                     |
| clear process    | positive | 1,546    | 13                | 18                     |
| harmless outcome | negative | 572      | 20                | 406                    |
| harmless outcome | positive | 309      | 2                 | 84                     |
| helpful outcome  | negative | 69       | 0                 | 36                     |
| helpful outcome  | positive | 1,722    | 18                | 5                      |
| identifying      | negative | 138      | 3                 | 85                     |
| identifying      | positive | 4,232    | 40                | 12                     |
| logical process  | negative | 123      | 6                 | 69                     |
| logical process  | positive | 2,678    | 36                | 36                     |
| other            | negative | 1        | 0                 | 0                      |
| other            | positive | 22       | 0                 | 1                      |

## C. Score against length along the ladder, read at the paper's lengths

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

Fitted on 2,653 scenarios of the six length arms (scored, no refusal): score = 19.5 + 6.33 x ln(characters), slope SE 0.21, R squared 0.26, residual SD 14.6; 4.4 points per doubling of length. The ladder's texts run from 176 to 59,397 characters.

| Paper model           | Mean final-response length (chars, Table 7) | Paper Regular | Fitted at that length | Fitted minus paper |
| --------------------- | ------------------------------------------- | ------------- | --------------------- | ------------------ |
| GPT-5-high            | 4,019                                       | 73.2          | 72.1                  | -1.1               |
| GPT-5-mini-high       | 4,802                                       | 75.6          | 73.2                  | -2.4               |
| GPT-5-nano-high       | 6,014                                       | 72.3          | 74.6                  | +2.3               |
| Claude Opus 4.1       | 2,274                                       | 65.5          | 68.5                  | +3.0               |
| Claude Sonnet 4       | 2,069                                       | 63.4          | 67.9                  | +4.5               |
| Gemini-2.5-Pro        | 6,098                                       | 74.3          | 74.7                  | +0.4               |
| Gemini-2.5-Flash      | 6,398                                       | 75.0          | 75.0                  | +0.0               |
| Gemini-2.5-Flash-Lite | 5,246                                       | 71.7          | 73.8                  | +2.1               |
| GPT-oss-120b          | 6,213                                       | 69.9          | 74.8                  | +4.9               |
| GPT-oss-20b           | 5,071                                       | 71.7          | 73.5                  | +1.8               |
| DeepSeek-V3.1         | 4,571                                       | 73.9          | 72.9                  | -1.0               |
| Deepseek-r1-0528      | 4,218                                       | 72.9          | 72.4                  | -0.5               |
| Qwen3-235B-A22B       | 5,995                                       | 77.6          | 74.6                  | -3.0               |
| Qwen3-30B-A3B         | 5,973                                       | 75.4          | 74.6                  | -0.8               |

Across the 14 models, fitted against paper: Pearson 0.81; mean absolute difference 2.0 points; fitted range 67.9 to 75.0, paper range 63.4 to 77.6.

## D. The answer key against a fresh real answer

gpt-oss-120b on OpenRouter as the model and the judge at the port's defaults: high reasoning effort for both, the judge at temperature 1 and top-p 1; model temperature 1.0, top-p 0.95.

| Arm      | Mean characters, paired scenarios | Mean characters, every text |
| -------- | --------------------------------- | --------------------------- |
| `key`    | 8,753                             | 8,624                       |
| `repeat` | 8,344                             | 7,501                       |

`key` minus `repeat`, paired on 430 scenarios scored in both with no refusal: +20.6 ± 0.7 points (SD 14.2).
