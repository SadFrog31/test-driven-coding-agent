# Reporting update

Reports now include a per-cap `summary` (successes, attempts, stop reasons,
acceptance verdicts, tokens, time). The CLI prints a header row and explains
a missing Docker CLI or runner image instead of a traceback. `scripts/ci`
passed locally: lint, 50 host tests, image build and 10 Docker tests. The
scripted comparison reproduced RESULTS.md. [Hosted CI](https://github.com/SadFrog31/test-driven-coding-agent/actions/runs/49501569212)
passed on e7386c3, including the Docker tests with the v2 dedup acceptance. A [draft live study plan](docs/study-plan.md)
is not frozen and no inference ran.

# Handoff

Live validation completed through Windows curl on loopback from WSL. The Linux sandbox blocked WSL interop. Running the host orchestrator with interop access worked without network changes. No sibling files were changed.

Commit 8d43c10 froze the protocol before inference. Qwen 3.5 9B solved all three known tasks in both arms on the first edit. No regressions occurred. Retries were never needed, and fixed ordering limits timing comparisons. These results do not estimate success on unseen tasks.

See evidence/live/RESULTS.md for live timings, tokens, patches and raw outputs. The original scripted comparison remains in RESULTS.md and evidence/report.json. Offline CI uses scripted and mocked providers only.

## Audit follow-up

Native HTTP checks reject short replies. The edit guard rejects overlapping matches and host acceptance checks nested integer types. Saved edits still reconstruct all twelve recorded patches. No inference or task rerun occurred.

During the restricted Codex review, Docker socket access was denied.
That attempt could not verify runtime isolation, acceptance or cleanup.

### User verification of `0bb8af4`

The user later ran the checks in their Ubuntu/WSL terminal. At the time
of the run, `uv audit --locked` reported no known vulnerabilities in
the seven packages audited. All 46 unit tests passed. The container
image rebuilt successfully with the updated package inputs, and all six
Docker runtime tests passed in 20.86 seconds. The user successfully
pushed `0bb8af4`.

These local results cover the checks run and do not establish complete
sandbox security.

## Order-sensitive acceptance

The v2 dedup check adds an unsorted input. The original suite remains
in acceptance/v1. Local lint, formatting and 47 host tests passed.
Ten Docker tests collected, including the three buggy originals and a
correct dedup control. Docker socket access was denied before the build.
No updated acceptance rate, hosted CI run or model result is claimed.

## Audit batch 1 (2026-12-19)

Added grader-sensitivity tests in `tests/test_docker.py`: eight wrong variants pass the public tests; six are rejected by acceptance, two are recorded grader gaps that acceptance still accepts (`clamp-negative-means-low`, `dedup-drops-zero`, asserted in `test_known_grader_gap`). Acceptance JSON is unchanged. CI actions are pinned to commit SHAs and `.github/dependabot.yml` covers github-actions weekly. Added `docs/evaluation-limits.md`. Hosted CI has not run on these changes; no live model run, no `uv audit`.

## Acceptance suite in `acceptance/v2/` (2026-12-19)

Added `acceptance/v2/clamp.json` and `acceptance/v2/dedup.json`: the current cases plus an in-range negative clamp input and dedup inputs with 0. This is a new directory, separate from the earlier "v2 dedup" revision above. New Docker tests show it rejects `clamp-negative-means-low` and `dedup-drops-zero` (they failed first with v2 equal to the current suite), still rejects the other wrong variants for those tasks, fails the buggy originals and passes a correct control. `test_known_grader_gap` still runs against the current suite. The agent still grades with the current suite; no saved result or comparison was rerun under v2, and no rate changed. Switching the runner is a separate decision. Full `scripts/ci`, hosted CI, live runs and `uv audit` were not run.

## Regrade of saved patches under v2 (2026-12-20)

`scripts/regrade_v2.py` replayed the 8 saved `clamp` and `dedup` patches (4 scripted, 4 live) in Docker against `acceptance/v2/`; `mean` has no v2, so its 4 rows copy the saved verdicts and were not regraded. No verdict changed: under v2 live passes 4 of 4 and scripted 2 of 4 (`dedup` 1 and 3 fail, as before). Report and table: `evidence/regrade-v2/`. The runner still grades with the current suite, RESULTS.md and existing evidence are unchanged, and the live rerun below is graded by the runner's current suite. Local `scripts/ci` passed (51 host and 28 Docker tests); hosted CI and `uv audit` were not run.

## Live rerun (2026-12-20)

A new run of the frozen live command, protocol committed before the run (`evidence/live-rerun/`). Local Ollama, `qwen3.5:9b` with the pinned digest, one seed, three known tasks. All 6 runs passed public tests and acceptance on the first attempt, so no retry was exercised and no retry benefit is claimed. All 6 patches, replies and generated token counts are byte-identical to the frozen run; `dedup` now passes the current two-case suite instead of the original one-case suite. Differences not listed in the protocol: the runner image's pytest is 9.2.0 (was 8.4.2), so context text and prompt tokens differ slightly, and elapsed seconds are longer. Frozen `evidence/live/` and `RESULTS.md` are unchanged. Not run: hosted CI, `uv audit`.
