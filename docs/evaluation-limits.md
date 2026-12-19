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
- Acceptance JSON is frozen for this audit, so those gaps are recorded, not fixed.
- Docker shares the host kernel; this is not a claim of escape resistance.
