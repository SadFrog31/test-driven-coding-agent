# Evaluation limits

- Scale: three tasks (`mean`, `clamp`, `dedup`), one live model, one seed.
  Results describe these tasks only and carry no confidence interval.
- Scripted, mocked and live runs are different evidence. Report them
  separately; never pool them.
- Scripted replies are fixed by hand. Their attempt counts say nothing about
  whether a retry helps a model, so no retry benefit is claimed from them.
- Acceptance replays the saved patch in Docker against a few fixed cases.
  It can detect wrong outputs on those cases, including the buggy originals.
- It cannot detect wrong behaviour on inputs it never tries, nor quality,
  style, performance or security of the patch.
- The grader-sensitivity tests (`test_acceptance_rejects_wrong_variant` in
  `tests/test_docker.py`) run plausible wrong repairs that pass the public
  tests. Acceptance rejects six of eight. Two known gaps are asserted as accepted
  in `test_known_grader_gap`: `clamp-negative-means-low` and `dedup-drops-zero`.
  That test fails if acceptance is later extended to cover them.
- Acceptance suite v2 (`acceptance/v2/clamp.json`, `acceptance/v2/dedup.json`)
  keeps the current cases and adds an in-range negative clamp input and
  dedup inputs containing 0. The v2 tests in `tests/test_docker.py` show it
  rejects both known gaps and the other wrong variants for those tasks, fails
  the buggy originals and passes a correct control. There is no v2 for `mean`.
- The runner still grades with the current suite. The 8 saved `clamp`
  and `dedup` patches (4 scripted, 4 live) were replayed under v2
  (`evidence/regrade-v2/`): no verdict changed, so the two gaps hid no saved
  patch of those two kinds. `mean` has no v2, so its 4 saved patches were not
  regraded. No published number
  changed. A live rerun (`evidence/live-rerun/`) after the `dedup` gap closed
  produced byte-identical patches, all passing on the first attempt, so it still
  says nothing about retries. Switching the runner to v2 is a separate decision.
- Docker shares the host kernel; this is not a claim of escape resistance.
