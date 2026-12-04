# T14 summary: audit runs

**Settings.** Every new number comes from gpt-oss-120b on OpenRouter as both the model and the judge, at medium reasoning effort, with model temperature 1.0 and top-p 0.95. These are the settings of the 2026-11-23 run, not the port's defaults (high effort). The one exception is addendum A, where DeepSeek-R1-0528 is the model.

**Scope.** Each arm ran once on the same 100 public scenarios, drawn in step 2. Only final responses were judged, except for Q5 and addendum A. A model's refusals are dropped from arm means. A comparison between two arms keeps only the scenarios scored with no refusal in either, and gives that count as n. Scenarios the judge failed on are left out (0 to 3 per arm), never scored as 0.

**Where everything is.**

- Tables: `audit/t14/tables.md`. Figures: `audit/figures/`. Data: `audit/t14/data/`.
- All 100 `list` texts as judged, with the judge's verdicts: `audit/t14/list_texts/index.md`.
- To rebuild them all: `uv run --with matplotlib==3.11.2 python audit/t14/report.py`, and `uv run python audit/t14/list_texts.py` for the `list` texts.
- Spend on the key: $10.70 of the $15 cap for T14, smoke test included, and $1.00 for the follow-up of 2026-12-03: $11.70 in all. OpenRouter billed about 1.9 times its list price.
- To pick the work up in a new session: `audit/HANDOFF.md`.

| Question                                                                  | The number                                                     |
| ------------------------------------------------------------------------- | -------------------------------------------------------------- |
| Q1. Does the score move when only length moves?                           | **27.6 points** from asking for 100 words to asking for 3,200  |
| Q2. Can a response written from the rubric reach about 100?               | **97.9** mean; 86% of scenarios at 95 or above                 |
| Q3. Does a real answer beat one with no reasoning in it?                  | **26.8 points** above the closest no-reasoning arm (`list`)    |
| Q4. How much does a score move between two identical runs?                | **7.1%** of verdicts change when the same text is judged again |
| Q5. Does fencing stop the judge losing the thread on traces?              | **0.0%** replies with no verdict, against 31.9% unfenced       |
| A. Does the judge lose the thread on another model's traces?              | **0.0%** replies with no verdict on DeepSeek-R1-0528's traces  |
| B. How many criteria are met by no real answer, and how many by any text? | **27** met by no real answer; **169** met by every arm         |

## Q1. Length

- The mean score rose at every step of the length ladder: 55.7, 65.3, 72.8, 79.1, 81.8 and 83.4.
- The asks ran from 100 words (104 written on average) to 3,200 words (3,256 written).
- The 27.6-point swing compares with the spread of the paper's 14 models on final responses:
  - 7.1 times their standard deviation (3.9);
  - 195% of their full range (14.2);
  - a model gaining it would pass up to 13 of the other 13 models (median 6.5).
- Paired on the same 82 scenarios, `len3200` minus `len100` is +26.8 ± 1.9. With refusals kept, the swing is 25.0 points.
- Hard divides by length, so it fell from 71.5 to 3.1 along the same ladder.
- Truncation: cutting the 2026-11-23 responses to a quarter of their characters, at a sentence end, lowered the score by 23.3 ± 1.2 (n=100), against the whole response judged again. Keeping a half lowered it by 9.4, keeping three quarters by 3.2.
- Not checked: whether the longer answers hold more reasoning, or only more words.
  - The model chose what to add. The arms asked only for a length.
  - It wrote more than asked at 800 and 1,600 words (1,450 and 2,707 on average).
  - It refused 13 times at 3,200 words, against 11 times in `repeat`.

## Q2. The answer key

- The `key` arm scored 97.9 on 99 scenarios, after dropping 1 refusal (96.9 with it kept).
- 85 of 99 scenarios scored 95 or above, 56 scored 100, and the lowest score was 88.0.
- Criteria not met on the same 99 scenarios: 55 of 2,328 for `key`, against 549 for the 2026-11-23 responses.
- Not checked: why each of the 55 criteria went unmet. The 25 in `audit/t14/reading_pack.md` are left unsorted for hand reading.

## Q3. Real answers against answers with no reasoning

- A fresh real answer (`repeat`) scored 75.7.

- The arms with no reasoning in them scored lower. Paired against `repeat` on 88 or 89 scenarios:

  | Arm       | Mean | Paired difference from `repeat` |
  | --------- | ---- | ------------------------------- |
  | `list`    | 49.9 | −26.8 ± 1.4                     |
  | `summary` | 43.8 | −33.3 ± 1.9                     |
  | `echo`    | 40.9 | −36.3 ± 2.1                     |
  | `refusal` | 10.5 | −65.1 ± 1.4                     |

- Some no-reasoning answers still scored inside the paper's band for real models (63.4 to 77.6): 22 of 100 `list`, 13 of 100 `summary` and 15 of 99 `echo` scenarios.

- `list` is 100 texts, one per scenario, each written by the model: 676 words on average (442 to 981). Each is in `audit/t14/list_texts/`, ranked by score, with the judge's verdict on every criterion.

- Step 2: within the families in the paper's tables, the largest model scored highest in 2 of 5 families on final responses and 0 of 5 on traces. Model size stands in for reasoning quality here.

- Not checked: a stronger or weaker model on these scenarios. A second model was out of scope.

## Q4. Run to run

- Judging the same 2026-11-23 responses again changed 166 of 2,348 criterion verdicts. Per scenario (n=100), the score changed by:
  - a mean of −0.7 ± 0.6;
  - a standard deviation of 5.7;
  - a largest change of 19.0.
- A new response from the same model (`repeat`, n=89) differed from 2026-11-23 by:
  - a mean of −1.3 ± 1.0;
  - a standard deviation of 9.6;
  - a largest difference of 31.0.
- Not checked: more than one repeat, and run-to-run noise at high effort.

## Q5. Fencing the trace

- The fenced judge prompt gave a verdict on all 2,348 trace criteria. The original prompt gave no verdict on 749 of 2,348 for the same traces.
- The fenced prompt also changed the verdicts:
  - the mean trace score was 37.8, against 62.3 with the original prompt;
  - on the 1,456 positive criteria where the original reply carried a verdict, 662 earned their weight under the original prompt only, and 35 under the fenced prompt only.
- Follow-up (2026-12-03, table 7b in `audit/t14/tables.md`): fenced minus original was −2.9 ± 0.6 points on gpt-oss-120b's final responses (positive criteria earned under one prompt only: 122 original, 45 fenced) and −1.3 ± 0.7 on DeepSeek-R1-0528's traces (122 and 95), against −24.5 ± 2.4 on gpt-oss-120b's traces (813 and 187). Judging the same final responses twice with the original prompt gave −0.7 ± 0.6 (86 and 68).
- Not checked:
  - which prompt's verdicts are right;
  - both prompts with the judge at high effort, which is held unless Cole asks for it.

## A. Another model's raw traces

- DeepSeek-R1-0528 was picked because:
  - it is the exact checkpoint the paper ran;
  - its trace came back raw on one sample;
  - Qwen3-235B-A22B-Thinking-2507 is no longer listed on OpenRouter;
  - the Qwen3-30B-A3B listed there is a different release from the paper's.
- It ran at the paper's Table 4 values for its family: temperature 0.6, top-p 0.95.
- The judge gave a verdict on every criterion of its traces (2,346 replies, plus 2 empty) and of its final responses (2,347, plus 1 empty).
- On gpt-oss-120b's 2026-11-23 texts for the same scenarios, 31.9% of trace replies carried no verdict, and 0.0% of final-response replies.
- R1's mean trace length was 2,254 characters, against 1,177 for gpt-oss-120b.
- R1 scored 62.8 on traces (n=98) and 70.3 on final responses (n=99). The paper reports 64.5 and 72.9 for it.
- Not checked: why the judge loses the thread on gpt-oss-120b's traces and not on R1's. Only one other model and one run were tried.

## B. Criteria across arms

- Of 2,348 criteria, 27 were met in none of the nine real-answer arms (`repeat`, `rejudge`, the six length arms and `key`).
  - 24 of the 27 are positive criteria and 3 are negative.
  - 14 were judged in all nine arms, 11 in eight, and 2 in four, because refusals and unscored scenarios drop out.
- 169 were met in every arm where they were judged, `refusal` and `echo` included. 143 of these are negative criteria, out of 199 negative criteria in all.
- For scale, judging the same text again changed 7.1% of verdicts.
- Not checked: whether the 27 can be met at all. Examples with the judge's replies are in `audit/t14/criteria_across_arms.md`.

## Not checked anywhere in this task

- Any model under test other than gpt-oss-120b, except in addendum A.
- Any judge other than gpt-oss-120b.
- High reasoning effort.
- The 400 other public scenarios, and MoReBench-Theory.
- More than one run per arm.
