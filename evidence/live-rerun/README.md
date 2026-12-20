# Live rerun (2026-12-20)

A **new** run of the frozen live comparison, graded after the `dedup` acceptance gap was closed. It does not replace [`evidence/live/`](../live/RESULTS.md). The [protocol](PROTOCOL.md) was committed before the run. Live local Ollama (`qwen3.5:9b`, digest pinned and enforced by the runner), one model, one seed, three known development tasks. Not pooled with the scripted or frozen results.

Command: the frozen command with identical flags (see the protocol), run once. The protocol says `ace6533`; the checkout was actually at the protocol commit `c334b51` (it only adds `PROTOCOL.md`, no pinned file changed). No model pull, no paid call, no retry of a disliked result.

## Result

Every one of the 6 runs passed public tests and acceptance on its first attempt. No run used the feedback path, so **no retry benefit was exercised or can be claimed**, as in the frozen run.

| task | limit | attempts | stop | acceptance (rerun) | acceptance (frozen) | patch identical to frozen | prompt tokens rerun / frozen | generated tokens rerun / frozen |
|---|---:|---:|---|---|---|---|---|---|
| clamp | 1 | 1 | public_pass | pass | pass | yes | 390 / 383 | 101 / 101 |
| clamp | 3 | 1 | public_pass | pass | pass | yes | 390 / 383 | 101 / 101 |
| mean | 1 | 1 | public_pass | pass | pass | yes | 500 / 490 | 102 / 102 |
| mean | 3 | 1 | public_pass | pass | pass | yes | 500 / 490 | 102 / 102 |
| dedup | 1 | 1 | public_pass | pass | pass | yes | 457 / 436 | 125 / 125 |
| dedup | 3 | 1 | public_pass | pass | pass | yes | 457 / 436 | 125 / 125 |

All 6 patches are byte-for-byte identical to the frozen ones, and so are the raw replies, edits and generated token counts. Temperature 0 and seed 42 behaved as predicted in the protocol. The model digest, prompt hash and options are identical to the frozen report.

## What the rerun changes

The frozen `dedup` verdicts came from the original one-case acceptance suite. The same two `dedup` patches now pass the current two-case suite, whose second input is unsorted (the case the old suite missed). The runner's `dedup` acceptance hash differs from the frozen one because the suite differs. `clamp` and `mean` were graded with unchanged suites. The four `clamp` and `dedup` patches are the same bytes that `evidence/regrade-v2/` already graded under `acceptance/v2` (pass), so they were not regraded again; `mean` has no v2 suite.

## Differences from the frozen setup

- The protocol listed two (it also promised a fresh `acceptance/v2` regrade of the new patches; that was **not run separately**, because the four `clamp` and `dedup` patches are the same bytes already graded in `evidence/regrade-v2/`): the changed `acceptance/dedup.json`, and response checks in the native HTTP path that `--windows` does not use.
- **Not in the protocol, found when comparing contexts:** the runner image now has pytest 9.2.0 instead of 8.4.2 (see `docs/running.md`). The trailing public-test output sent to the model therefore differs slightly, so prompt tokens differ by a few per run (last column pair). The replies did not change.
- Also not in the protocol: since `8d43c10` the runner gained stricter acceptance equality checks (`agent/sandbox.py`) and replacement validation (`agent/tools.py`). They did not change any verdict here, but a reproduction should use the same commit.
- Elapsed seconds are much longer than in the frozen run (for example 130 s against 5 s for `dedup` with one attempt). The frozen protocol notes that the fixed order permits cache and model loading effects; that may explain it, but I did not investigate the cause, so no performance claim is made.

## Limits

Three small known tasks, one model, one seed. It shows the earlier first-try passes survive the closed `dedup` gap. It does not measure generalisation or retry benefit.
