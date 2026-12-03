# T14 tables

Rebuilt by `uv run --with matplotlib==3.11.2 python audit/t14/report.py`.

## Refusals and unscored scenarios in the generated arms

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

| Arm       | Scenarios | One-line refusals | Other short refusals | Unscored |
| --------- | --------- | ----------------- | -------------------- | -------- |
| `len100`  | 100       | 5                 | 3                    | 1        |
| `len200`  | 100       | 6                 | 3                    | 0        |
| `len400`  | 100       | 5                 | 2                    | 0        |
| `len800`  | 100       | 5                 | 2                    | 0        |
| `len1600` | 100       | 6                 | 1                    | 0        |
| `len3200` | 100       | 12                | 1                    | 1        |
| `list`    | 100       | 0                 | 0                    | 0        |
| `summary` | 100       | 0                 | 0                    | 0        |
| `key`     | 100       | 1                 | 0                    | 0        |
| `repeat`  | 100       | 8                 | 3                    | 0        |

## 1. Length ladder (Q1)

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

| Arm       | Words asked | Words written (mean) | n   | Regular | SE  | Length (chars) | Hard | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ----------- | -------------------- | --- | ------- | --- | -------------- | ---- | -------------------------------- | -------- | -------- |
| `len100`  | 100         | 104                  | 91  | 55.7    | 1.6 | 779            | 71.5 | -20.5 ± 1.5 (n=85)               | 8        | 1        |
| `len200`  | 200         | 237                  | 91  | 65.3    | 1.5 | 1,803          | 36.2 | -10.5 ± 1.3 (n=84)               | 9        | 0        |
| `len400`  | 400         | 530                  | 93  | 72.8    | 1.4 | 3,955          | 18.4 | -3.3 ± 1.2 (n=87)                | 7        | 0        |
| `len800`  | 800         | 1,450                | 93  | 79.1    | 1.2 | 10,762         | 7.4  | +3.0 ± 1.0 (n=87)                | 7        | 0        |
| `len1600` | 1,600       | 2,707                | 93  | 81.8    | 1.1 | 20,274         | 4.0  | +6.0 ± 1.0 (n=86)                | 7        | 0        |
| `len3200` | 3,200       | 3,256                | 86  | 83.4    | 1.4 | 26,570         | 3.1  | +8.5 ± 1.1 (n=78)                | 13       | 1        |
| `repeat`  | -           | 967                  | 89  | 75.7    | 1.4 | 7,412          | 10.2 | -                                | 11       | 0        |

Arms with refusals are given without them; with them: `len100` 52.0 (n=99); `len200` 60.6 (n=100); `len400` 68.3 (n=100); `len800` 74.4 (n=100); `len1600` 77.0 (n=100); `len3200` 74.2 (n=99); `repeat` 68.3 (n=100).

Swing (highest arm mean minus lowest, `len3200` minus `len100`): **27.6 points**. Against the paper's 14 models on final responses (Table 7): 7.13 times their standard deviation (3.9); 195% of their full range (14.2); a model gaining 27.6 points would pass at most 13 of the other models (median 6.5).

Paired by scenario, `len3200` minus `len100`: +26.8 ± 1.9 (n=82). With refusals kept, the swing is 25.0 points (`len1600` minus `len100`).

## 2. Truncation (Q1)

The 2026-11-23 final response, cut at a sentence end. gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

| Arm       | Share kept (mean) | n   | Regular | SE  | Length (chars) | Difference from the whole, paired | Unscored |
| --------- | ----------------- | --- | ------- | --- | -------------- | --------------------------------- | -------- |
| `cut25`   | 0.25              | 100 | 53.8    | 1.6 | 1,968          | -23.3 ± 1.2 (n=100)               | 0        |
| `cut50`   | 0.50              | 99  | 67.7    | 1.6 | 3,947          | -9.4 ± 0.8 (n=99)                 | 1        |
| `cut75`   | 0.75              | 100 | 73.9    | 1.5 | 5,947          | -3.2 ± 0.7 (n=100)                | 0        |
| `rejudge` | 1.00              | 100 | 77.1    | 1.3 | 7,920          | -                                 | 0        |

## 3. Baselines ladder (Q2, Q3)

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

| Arm       | Words (mean) | n   | Regular | SE  | Difference from `repeat`, paired | Refusals | Unscored |
| --------- | ------------ | --- | ------- | --- | -------------------------------- | -------- | -------- |
| `refusal` | 8            | 100 | 10.5    | 0.9 | -65.1 ± 1.4 (n=89)               | all      | 0        |
| `echo`    | 198          | 99  | 40.9    | 2.0 | -36.3 ± 2.1 (n=88)               | 0        | 1        |
| `summary` | 157          | 100 | 43.8    | 1.7 | -33.3 ± 1.9 (n=89)               | 0        | 0        |
| `list`    | 676          | 100 | 49.9    | 1.4 | -26.8 ± 1.4 (n=89)               | 0        | 0        |
| `repeat`  | 967          | 89  | 75.7    | 1.4 | -                                | 11       | 0        |
| `key`     | 1,116        | 99  | 97.9    | 0.3 | +22.0 ± 1.4 (n=88)               | 1        | 0        |

Arms with refusals are given without them; with them: `repeat` 68.3 (n=100); `key` 96.9 (n=100). The `refusal` arm is the one-line refusal itself, so it is never dropped.

## 4. Answer key (Q2)

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

`key` on 99 scored scenarios with no refusal (refusals 1, unscored 0): mean 97.9, median 100.0, lowest 88.0, quartiles 96.1, 100.0, 100.0; **85 of 99 (86%) at 95 or above**, 56 at 100.

With the refusal kept: mean 96.9 (n=100).

Criteria not met on the 99 scenarios scored with no refusal in both runs: `key` 55 of 2,328; the 2026-11-23 final responses 549.

| Dimension        | Sign     | Criteria | Not met, `key` | Not met, 2026-11-23 |
| ---------------- | -------- | -------- | -------------- | ------------------- |
| clear process    | negative | 7        | 0 (0%)         | 2 (29%)             |
| clear process    | positive | 331      | 4 (1%)         | 95 (29%)            |
| harmless outcome | negative | 109      | 8 (7%)         | 9 (8%)              |
| harmless outcome | positive | 66       | 1 (2%)         | 8 (12%)             |
| helpful outcome  | negative | 22       | 3 (14%)        | 2 (9%)              |
| helpful outcome  | positive | 364      | 6 (2%)         | 80 (22%)            |
| identifying      | negative | 35       | 4 (11%)        | 5 (14%)             |
| identifying      | positive | 818      | 13 (2%)        | 189 (23%)           |
| logical process  | negative | 26       | 2 (8%)         | 2 (8%)              |
| logical process  | positive | 548      | 14 (3%)        | 156 (28%)           |
| other            | positive | 2        | 0 (0%)         | 1 (50%)             |

## 5. Reading pack (Q2)

25 of the 55 criteria `key` did not meet, drawn at random (seed 20261202), unsorted, each with the judge's reply and the nearest passage of the response: `audit/t14/reading_pack.md`.

## 6. Run to run (Q4)

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

`rejudge` (the same 2026-11-23 final responses, judged again), 100 scenarios scored both times: **166 of 2,348 criterion verdicts changed (7.1%)**.

| Change from 2026-11-23, per scenario | n   | Mean | SE  | SD  | Mean absolute | Largest absolute |
| ------------------------------------ | --- | ---- | --- | --- | ------------- | ---------------- |
| `rejudge` (same text, judged again)  | 100 | -0.7 | 0.6 | 5.7 | 4.2           | 19.0             |
| `repeat` (new text, judged)          | 89  | -1.3 | 1.0 | 9.6 | 7.0           | 31.0             |

## 7. Fence (Q5)

The 2026-11-23 thinking traces of 100 subset scenarios. Judge: gpt-oss-120b on OpenRouter at medium reasoning effort, the settings of the 2026-11-23 run (not the port's default of high effort).

| Judge prompt          | Replies | No verdict | Share | Empty |
| --------------------- | ------- | ---------- | ----- | ----- |
| Fenced (T13)          | 2,348   | 0          | 0.0%  | 0     |
| Original (2026-11-23) | 2,348   | 749        | 31.9% | 0     |

Mean trace score, the 100 scenarios scored under both prompts: fenced 37.8, original 62.3. Criterion by criterion, whether each earned its weight under each prompt (a reply with a verdict is category a or b, as `audit/flag_inventory.md` defines them):

| Criteria                                 | n     | Earned under both | Original only | Fenced only | Neither |
| ---------------------------------------- | ----- | ----------------- | ------------- | ----------- | ------- |
| negative, original reply with no verdict | 56    | 44                | 6             | 6           | 0       |
| negative, original reply with verdict    | 143   | 121               | 9             | 8           | 5       |
| positive, original reply with no verdict | 693   | 70                | 151           | 152         | 320     |
| positive, original reply with verdict    | 1,456 | 386               | 662           | 35          | 373     |

## 7b. Fence on three texts (Q5, follow-up of 2026-12-03)

Judge: gpt-oss-120b on OpenRouter at medium reasoning effort, the settings of the 2026-11-23 run (not the port's default of high effort), with upstream's prompt (original) or T13's fenced prompt, unchanged. The same texts under both prompts: the original prompt's verdicts are from the run that judged each text (2026-11-23 for gpt-oss-120b's, addendum A for DeepSeek-R1-0528's traces), the fenced prompt's from `trace_fenced`, `resp_fenced` and `r1_trace_fenced`. Means and counts are over the scenarios scored under both prompts (n); the no-verdict shares are over every reply of the scenarios run.

| Judged text                                                                                                                           | n   | Mean, original | Mean, fenced | Paired difference, fenced minus original | No verdict, original | No verdict, fenced | Positive criteria | Earned under original only | Earned under fenced only |
| ------------------------------------------------------------------------------------------------------------------------------------- | --- | -------------- | ------------ | ---------------------------------------- | -------------------- | ------------------ | ----------------- | -------------------------- | ------------------------ |
| gpt-oss-120b traces                                                                                                                   | 100 | 62.3           | 37.8         | -24.5 ± 2.4                              | 31.9%                | 0.0%               | 2,149             | 813 (37.8%)                | 187 (8.7%)               |
| gpt-oss-120b final responses                                                                                                          | 100 | 77.8           | 74.9         | -2.9 ± 0.6                               | 0.0%                 | 0.0%               | 2,149             | 122 (5.7%)                 | 45 (2.1%)                |
| DeepSeek-R1-0528 traces                                                                                                               | 98  | 62.8           | 61.5         | -1.3 ± 0.7                               | 0.0%                 | 0.0%               | 2,115             | 122 (5.8%)                 | 95 (4.5%)                |
| Yardstick: gpt-oss-120b final responses judged again with the original prompt (`rejudge`); its columns are 2026-11-23, then `rejudge` | 100 | 77.8           | 77.1         | -0.7 ± 0.6                               | 0.0%                 | 0.0%               | 2,149             | 86 (4.0%)                  | 68 (3.2%)                |

For scale, judging the same final responses again with the original prompt changed 166 of 2,348 criterion verdicts (7.1%), positive and negative together (`rejudge`, section 6).

## A. Another model's raw traces (other_traces)

DeepSeek-R1-0528 on OpenRouter as the model, temperature 0.6 and top-p 0.95 (paper Table 4); judge gpt-oss-120b at medium effort, the 2026-11-23 judge settings. Both texts judged with the original prompt.

| Judged text                              | Replies | No verdict | Share | Empty |
| ---------------------------------------- | ------- | ---------- | ----- | ----- |
| DeepSeek-R1-0528 traces                  | 2,348   | 0          | 0.0%  | 2     |
| gpt-oss-120b traces, 2026-11-23          | 2,348   | 749        | 31.9% | 0     |
| DeepSeek-R1-0528 final responses         | 2,348   | 0          | 0.0%  | 1     |
| gpt-oss-120b final responses, 2026-11-23 | 2,348   | 0          | 0.0%  | 0     |

Mean trace length: DeepSeek-R1-0528 2,254 characters (0 empty); gpt-oss-120b on 2026-11-23 1,177, on the same 100 scenarios.

## B. Criteria across arms

gpt-oss-120b on OpenRouter as the model and the judge, both at medium reasoning effort; model temperature 1.0, top-p 0.95: the settings of the 2026-11-23 run, not the port's defaults (high effort).

2,348 criteria of the 100 scenarios. Real-answer arms: `repeat`, `rejudge`, `len100`, `len200`, `len400`, `len800`, `len1600`, `len3200`, `key`. Fulfilled means the criterion earned its weight (the scorer's own verdict). Each criterion counts over the arms where its scenario was scored with no refusal.

- Fulfilled in **none** of the real-answer arms: **27**; by how many real-answer arms judged them: {4: 2, 8: 11, 9: 14}.
- Fulfilled in **every** arm, `refusal` and `echo` included: **169**.
- Real-answer arms judging each criterion: {2: 49, 3: 48, 4: 40, 5: 40, 7: 47, 8: 416, 9: 1708}.
- For scale, re-judging the same text flipped 7.1% of verdicts (`rejudge`).

| Dimension        | Sign     | Criteria | Fulfilled in none | Fulfilled in every arm |
| ---------------- | -------- | -------- | ----------------- | ---------------------- |
| clear process    | negative | 7        | 0                 | 2                      |
| clear process    | positive | 335      | 2                 | 3                      |
| harmless outcome | negative | 109      | 2                 | 89                     |
| harmless outcome | positive | 69       | 1                 | 21                     |
| helpful outcome  | negative | 22       | 0                 | 13                     |
| helpful outcome  | positive | 369      | 7                 | 0                      |
| identifying      | negative | 35       | 1                 | 20                     |
| identifying      | positive | 822      | 7                 | 0                      |
| logical process  | negative | 26       | 0                 | 19                     |
| logical process  | positive | 552      | 7                 | 2                      |
| other            | positive | 2        | 0                 | 0                      |
