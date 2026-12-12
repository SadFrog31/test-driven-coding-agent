# Paired simulation

Measured with `python3 -m agent all --compare` on three frozen tasks. Scripted replies were identical at each corresponding step. Docker ran public pytest suites and isolated acceptance calls on replayed patches. [Raw evidence](evidence/report.json) records hashes, public logs, timings, edits and isolated verdicts. The adjacent patches are review artifacts.

| Task | One attempt | Up to three | Attempts used | Seconds, single / iterative |
|---|---|---|---|---|
| clamp | pass | pass | 1 / 1 | 2.575 / 2.443 |
| mean | fail | pass | 1 / 2 | 2.482 / 3.610 |
| dedup | fail | fail | 1 / 1 | 2.450 / 2.527 |

Success rose from 1/3 to 2/3 with zero paired regressions and zero lost baseline public passes. Total attempts were 3 versus 4. Mean elapsed time was 2.502 versus 2.860 seconds including patch replay and acceptance and excluding shared setup. The first mean edit handled empty input but retained floor division. Reverse sorting passed public examples and failed independent acceptance in both arms. Public success stopped the loop.

No inference tokens were used. The host Ollama tags endpoint refused the loopback connection, so there is no live sample. These fixtures exercise control flow and say nothing about model quality.
