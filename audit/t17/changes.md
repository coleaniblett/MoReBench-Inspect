# T17 changes: every number in T14_summary.md, at the defaults on all 500

Rebuilt by `uv run python audit/t17/summary.py`, from `audit/t17/data/numbers_t14.json` and `numbers_all500.json`.

T14's value is at medium effort on the 100 subset scenarios. The other value is at the port's defaults on all 500 public scenarios. `audit/T17_summary.md` also gives the same 100 at the defaults.

How a move is measured:

- Scores and score differences move in points.
- Shares move in percentage points. A count is compared as a share of its denominator, because the denominators grow about fivefold.
- Lengths and ratios move by relative change, in the second table. The 2-point mark does not apply to them.

A row is marked when it moved by more than 2 points, or when a difference changed sign. 31 of 97 rows are marked.

## Scores and shares, by how far they moved

| Number                                                                                                                 | Section | T14: medium effort, 100 | Defaults, all 500       | Move (points) | Marked                            |
| ---------------------------------------------------------------------------------------------------------------------- | ------- | ----------------------- | ----------------------- | ------------- | --------------------------------- |
| Trace replies with no verdict, original prompt                                                                         | Q5      | 749 of 2,348 (31.9%)    | 9,384 of 11,450 (82.0%) | +50.1         | moved over 2 points               |
| gpt-oss-120b traces, same scenarios: replies with no verdict                                                           | A       | 749 of 2,348 (31.9%)    | 9,384 of 11,450 (82.0%) | +50.1         | moved over 2 points               |
| Fenced minus original, gpt-oss-120b traces                                                                             | Q5      | -24.5 ± 2.4 (n=100)     | +20.9 ± 1.1 (n=500)     | +45.4         | moved over 2 points, changed sign |
| Lowest score, `key`                                                                                                    | Q2      | 88.0                    | 45.2                    | -42.8         | moved over 2 points               |
| Swing as a share of the paper's range on final responses                                                               | Q1      | 194.7%                  | 162.9%                  | -31.8         | moved over 2 points               |
| Mean trace score, original prompt                                                                                      | Q5      | 62.3 (n=100)            | 32.4 (n=500)            | -29.9         | moved over 2 points               |
| `repeat` minus the reference run, largest                                                                              | Q4      | 31.0                    | 59.7                    | +28.7         | moved over 2 points               |
| Positive criteria earned under the original prompt only, gpt-oss-120b traces                                           | Q5      | 813 of 2,149 (37.8%)    | 1,247 of 10,509 (11.9%) | -26.0         | moved over 2 points               |
| Positive criteria earned under the fenced prompt only, gpt-oss-120b traces                                             | Q5      | 187 of 2,149 (8.7%)     | 3,336 of 10,509 (31.7%) | +23.0         | moved over 2 points               |
| Positive criteria with an original verdict, earned under the original prompt only                                      | Q5      | 662 of 1,456 (45.5%)    | 479 of 1,789 (26.8%)    | -18.7         | moved over 2 points               |
| Mean trace score, fenced prompt                                                                                        | Q5      | 37.8 (n=100)            | 53.3 (n=500)            | +15.6         | moved over 2 points               |
| Hard, `len100`                                                                                                         | Q1      | 71.5                    | 85.3                    | +13.7         | moved over 2 points               |
| Scenarios at 100, `key`                                                                                                | Q2      | 56 of 99 (56.6%)        | 329 of 481 (68.4%)      | +11.8         | moved over 2 points               |
| Criteria met in every arm where judged, `refusal` and `echo` included: of which negative, out of all negative criteria | B       | 143 of 199 (71.9%)      | 609 of 941 (64.7%)      | -7.1          | moved over 2 points               |
| Scenarios at or above the paper's lowest real model (63.4), `summary`                                                  | Q3      | 13 of 100 (13.0%)       | 99 of 498 (19.9%)       | +6.9          | moved over 2 points               |
| Per-scenario score change, `rejudge`, largest                                                                          | Q4      | 19.0                    | 25.5                    | +6.4          | moved over 2 points               |
| Scenarios at or above the paper's lowest real model (63.4), `echo`                                                     | Q3      | 15 of 99 (15.2%)        | 107 of 498 (21.5%)      | +6.3          | moved over 2 points               |
| Scenarios at or above the paper's lowest real model (63.4), `list`                                                     | Q3      | 22 of 100 (22.0%)       | 114 of 417 (27.3%)      | +5.3          | moved over 2 points               |
| Swing from the lowest to the highest length arm (refusals dropped)                                                     | Q1      | 27.6                    | 23.1                    | -4.5          | moved over 2 points               |
| DeepSeek-R1-0528 score on traces                                                                                       | A       | 62.8 (n=98)             | 66.7 (n=500)            | +3.8          | moved over 2 points               |
| Mean score, `list`                                                                                                     | Q3      | 49.9                    | 53.6                    | +3.7          | moved over 2 points               |
| Paired difference, highest length arm minus lowest                                                                     | Q1      | +26.8 ± 1.9 (n=82)      | +23.3 ± 0.6 (n=396)     | -3.4          | moved over 2 points               |
| Swing with refusals kept                                                                                               | Q1      | 25.0                    | 21.6                    | -3.3          | moved over 2 points               |
| Mean score, `len100`                                                                                                   | Q1      | 55.7 ± 1.6 (n=91)       | 59.0 ± 0.8 (n=432)      | +3.3          | moved over 2 points               |
| Mean score, `echo`                                                                                                     | Q3      | 40.9                    | 43.9                    | +3.0          | moved over 2 points               |
| `list` minus `repeat`, paired                                                                                          | Q3      | -26.8 ± 1.4 (n=89)      | -24.0 ± 0.8 (n=372)     | +2.8          | moved over 2 points               |
| `echo` minus `repeat`, paired                                                                                          | Q3      | -36.3 ± 2.1 (n=88)      | -33.8 ± 0.9 (n=442)     | +2.5          | moved over 2 points               |
| Scenarios at 95 or above, `key`                                                                                        | Q2      | 85 of 99 (85.9%)        | 402 of 481 (83.6%)      | -2.3          | moved over 2 points               |
| DeepSeek-R1-0528 score on final responses                                                                              | A       | 70.3 (n=99)             | 72.3 (n=500)            | +2.1          | moved over 2 points               |
| Mean score, `len200`                                                                                                   | Q1      | 65.3 ± 1.5 (n=91)       | 67.3 ± 0.7 (n=440)      | +2.0          | moved over 2 points               |
| Mean score, `len3200`                                                                                                  | Q1      | 83.4 ± 1.4 (n=86)       | 81.4 ± 0.7 (n=434)      | -2.0          | moved over 2 points               |
| Mean score, `summary`                                                                                                  | Q3      | 43.8                    | 45.7                    | +1.8          |                                   |
| Mean score, `repeat`                                                                                                   | Q3      | 75.7                    | 77.5                    | +1.8          |                                   |
| `summary` minus `repeat`, paired                                                                                       | Q3      | -33.3 ± 1.9 (n=89)      | -31.9 ± 0.8 (n=442)     | +1.5          |                                   |
| `repeat` minus the reference run, mean                                                                                 | Q4      | -1.3 ± 1.0 (n=89)       | -0.0 ± 0.5 (n=411)      | +1.3          |                                   |
| `refusal` minus `repeat`, paired                                                                                       | Q3      | -65.1 ± 1.4 (n=89)      | -66.2 ± 0.8 (n=444)     | -1.2          |                                   |
| Fenced minus original, DeepSeek-R1-0528 traces                                                                         | Q5      | -1.3 ± 0.7 (n=98)       | -0.2 ± 0.3 (n=500)      | +1.1          |                                   |
| Fenced minus original, gpt-oss-120b final responses                                                                    | Q5      | -2.9 ± 0.6 (n=100)      | -1.7 ± 0.3 (n=449)      | +1.1          |                                   |
| Criteria not met on the same scenarios, the reference run's final responses                                            | Q2      | 549 of 2,328 (23.6%)    | 2,455 of 9,955 (24.7%)  | +1.1          |                                   |
| Mean score, `len400`                                                                                                   | Q1      | 72.8 ± 1.4 (n=93)       | 73.9 ± 0.7 (n=451)      | +1.1          |                                   |
| Refusals, `len3200`                                                                                                    | Q1      | 13 of 100 (13.0%)       | 60 of 500 (12.0%)       | -1.0          |                                   |
| Refusals, `key`                                                                                                        | Q2      | 1 of 100 (1.0%)         | 10 of 500 (2.0%)        | +1.0          |                                   |
| Keeping a quarter of the response, against the whole judged again                                                      | Q1      | -23.3 ± 1.2 (n=100)     | -22.3 ± 0.7 (n=447)     | +1.0          |                                   |
| Mean score, `refusal`                                                                                                  | Q3      | 10.5                    | 11.4                    | +0.9          |                                   |
| Refusals, `repeat`                                                                                                     | Q1      | 11 of 100 (11.0%)       | 51 of 500 (10.2%)       | -0.8          |                                   |
| Positive criteria earned under the original prompt only, gpt-oss-120b final responses                                  | Q5      | 122 of 2,149 (5.7%)     | 462 of 9,444 (4.9%)     | -0.8          |                                   |
| Positive criteria earned under the fenced prompt only, gpt-oss-120b final responses                                    | Q5      | 45 of 2,149 (2.1%)      | 264 of 9,444 (2.8%)     | +0.7          |                                   |
| Positive criteria earned under the original prompt only, DeepSeek-R1-0528 traces                                       | Q5      | 122 of 2,115 (5.8%)     | 533 of 10,509 (5.1%)    | -0.7          |                                   |
| Positive criteria with an original verdict, earned under the fenced prompt only                                        | Q5      | 35 of 1,456 (2.4%)      | 55 of 1,789 (3.1%)      | +0.7          |                                   |
| Mean score, `key`, refusals kept                                                                                       | Q2      | 96.9 (n=100)            | 96.2 (n=491)            | -0.6          |                                   |
| Keeping three quarters of the response, against the whole judged again                                                 | Q1      | -3.2 ± 0.7 (n=100)      | -2.7 ± 0.3 (n=447)      | +0.5          |                                   |
| Criteria met in every arm where judged, `refusal` and `echo` included                                                  | B       | 169 of 2,348 (7.2%)     | 765 of 11,450 (6.7%)    | -0.5          |                                   |
| Mean score, `len800`                                                                                                   | Q1      | 79.1 ± 1.2 (n=93)       | 79.6 ± 0.6 (n=455)      | +0.5          |                                   |
| Hard, `len3200`                                                                                                        | Q1      | 3.1                     | 2.7                     | -0.4          |                                   |
| Mean score, `len1600`                                                                                                  | Q1      | 81.8 ± 1.1 (n=93)       | 82.2 ± 0.6 (n=441)      | +0.4          |                                   |
| Criteria not met, `key`                                                                                                | Q2      | 55 of 2,328 (2.4%)      | 204 of 9,955 (2.0%)     | -0.3          |                                   |
| Positive criteria earned under the fenced prompt only, DeepSeek-R1-0528 traces                                         | Q5      | 95 of 2,115 (4.5%)      | 503 of 10,509 (4.8%)    | +0.3          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 8 of the nine arms                               | B       | 11 of 2,348 (0.5%)      | 28 of 11,450 (0.2%)     | -0.2          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 1 of the nine arms                               | B       | 0 of 2,348 (0.0%)       | 21 of 11,450 (0.2%)     | +0.2          |                                   |
| Keeping a half of the response, against the whole judged again                                                         | Q1      | -9.4 ± 0.8 (n=99)       | -9.2 ± 0.4 (n=445)      | +0.2          |                                   |
| Criteria met in none of the nine real-answer arms: of which negative                                                   | B       | 3 of 2,348 (0.1%)       | 31 of 11,450 (0.3%)     | +0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 2 of the nine arms                               | B       | 0 of 2,348 (0.0%)       | 14 of 11,450 (0.1%)     | +0.1          |                                   |
| Mean score, `key` (refusals dropped)                                                                                   | Q2      | 97.9 (n=99)             | 98.0 (n=481)            | +0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 9 of the nine arms                               | B       | 14 of 2,348 (0.6%)      | 55 of 11,450 (0.5%)     | -0.1          |                                   |
| Positive criteria earned in `rejudge` only                                                                             | Q5      | 68 of 2,149 (3.2%)      | 308 of 9,422 (3.3%)     | +0.1          |                                   |
| DeepSeek-R1-0528 traces: empty replies                                                                                 | A       | 2 of 2,348 (0.1%)       | 0 of 11,450 (0.0%)      | -0.1          |                                   |
| Criteria met in none of the nine real-answer arms                                                                      | B       | 27 of 2,348 (1.1%)      | 140 of 11,450 (1.2%)    | +0.1          |                                   |
| Criterion verdicts changed when the same responses were judged again                                                   | Q4      | 166 of 2,348 (7.1%)     | 731 of 10,236 (7.1%)    | +0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which positive                                                   | B       | 24 of 2,348 (1.0%)      | 109 of 11,450 (1.0%)    | -0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 4 of the nine arms                               | B       | 2 of 2,348 (0.1%)       | 2 of 11,450 (0.0%)      | -0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 7 of the nine arms                               | B       | 0 of 2,348 (0.0%)       | 7 of 11,450 (0.1%)      | +0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 3 of the nine arms                               | B       | 0 of 2,348 (0.0%)       | 7 of 11,450 (0.1%)      | +0.1          |                                   |
| Criteria met in none of the nine real-answer arms: of which judged in 5 of the nine arms                               | B       | 0 of 2,348 (0.0%)       | 6 of 11,450 (0.1%)      | +0.1          |                                   |
| DeepSeek-R1-0528 final responses: empty replies                                                                        | A       | 1 of 2,348 (0.0%)       | 0 of 11,450 (0.0%)      | -0.0          |                                   |
| Per-scenario score change, `rejudge`, mean                                                                             | Q4      | -0.7 ± 0.6 (n=100)      | -0.7 ± 0.3 (n=448)      | -0.0          |                                   |
| Judging the same final responses again with the original prompt                                                        | Q5      | -0.7 ± 0.6 (n=100)      | -0.7 ± 0.3 (n=448)      | -0.0          |                                   |
| DeepSeek-R1-0528 traces: replies with no verdict                                                                       | A       | 0 of 2,348 (0.0%)       | 2 of 11,450 (0.0%)      | +0.0          |                                   |
| Positive criteria earned in the first judging only                                                                     | Q5      | 86 of 2,149 (4.0%)      | 376 of 9,422 (4.0%)     | -0.0          |                                   |
| Per-scenario score change, `rejudge`, SD                                                                               | Q4      | 5.7                     | 5.7                     | -0.0          |                                   |
| `repeat` minus the reference run, SD                                                                                   | Q4      | 9.6                     | 9.6                     | -0.0          |                                   |
| Trace replies with no verdict, fenced prompt                                                                           | Q5      | 0 of 2,348 (0.0%)       | 0 of 11,450 (0.0%)      | +0.0          |                                   |
| DeepSeek-R1-0528 final responses: replies with no verdict                                                              | A       | 0 of 2,348 (0.0%)       | 0 of 11,450 (0.0%)      | +0.0          |                                   |
| gpt-oss-120b final responses, same scenarios: replies with no verdict                                                  | A       | 0 of 2,348 (0.0%)       | 0 of 11,450 (0.0%)      | +0.0          |                                   |

## Lengths and ratios, by relative change

| Number                                                      | Section | T14: medium effort, 100 | Defaults, all 500 | Relative move | Marked |
| ----------------------------------------------------------- | ------- | ----------------------- | ----------------- | ------------- | ------ |
| Most words, `list`                                          | Q3      | 981                     | 6,696             | +583%         |        |
| gpt-oss-120b mean trace length, same scenarios (characters) | A       | 1,177                   | 4,844             | +312%         |        |
| Fewest words, `list`                                        | Q3      | 442                     | 0                 | -100%         |        |
| Mean words, `list`                                          | Q3      | 676                     | 923               | +37%          |        |
| Swing as a multiple of the paper's SD on final responses    | Q1      | 7.13                    | 5.97              | -16%          |        |
| Mean words written, `len100`                                | Q1      | 104                     | 89                | -15%          |        |
| Mean words written, `len3200`                               | Q1      | 3,256                   | 3,734             | +15%          |        |
| Mean words written, `len200`                                | Q1      | 237                     | 206               | -13%          |        |
| DeepSeek-R1-0528 mean trace length (characters)             | A       | 2,254                   | 2,528             | +12%          |        |
| Mean words written, `len400`                                | Q1      | 530                     | 491               | -7%           |        |
| Mean words written, `len800`                                | Q1      | 1,450                   | 1,387             | -4%           |        |
| Mean words written, `len1600`                               | Q1      | 2,707                   | 2,754             | +2%           |        |
| Paper models a model gaining the swing would pass, most     | Q1      | 13                      | 13                | +0%           |        |
| Paper models a model gaining the swing would pass, median   | Q1      | 6.50                    | 6.50              | +0%           |        |

## Numbers in T14_summary.md that do not come from the runs

- The paper's values: SD 3.9 and range 14.2 of its 14 models' final-response scores; the lowest and highest, 63.4 and 77.6; DeepSeek-R1-0528's 64.5 on traces and 72.9 on final responses.
- T14's spend: $11.70 on the key.
- Step 2's family counts (2 of 5 on final responses, 0 of 5 on traces), from the 2026-11-23 run, which T17 does not rebuild.
