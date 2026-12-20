# Regrade of saved patches under acceptance/v2

The 8 saved `clamp` and `dedup` patches (4 scripted in `evidence/`, 4 live in
`evidence/live/`) were replayed onto the frozen task sources and graded in
Docker against `acceptance/v2/`. No model, Ollama or network was used. `mean`
has no v2 suite, so its 4 patches (2 scripted, 2 live) were **not regraded**:
those rows copy the saved verdict (`graded_under` says so). Under v2 the live
patches pass 4 of 4 and the scripted patches 2 of 4.

Result: no saved patch changed verdict. No saved patch that passed under the
current suite fails under v2, so the two known grader gaps
(`clamp-negative-means-low`, `dedup-drops-zero`) did not hide a patch of
those two kinds in the saved results. v2 is still a few fixed cases, so this
says nothing about other wrong behaviour. The saved failures stay failures (scripted `dedup` 1 and 3
and `mean` 1 fail; they were failures before).

| source   | task  | limit | saved | v2   | graded under            |
|----------|-------|-------|-------|------|-------------------------|
| live     | clamp | 1     | pass  | pass | acceptance/v2           |
| live     | clamp | 3     | pass  | pass | acceptance/v2           |
| live     | dedup | 1     | pass  | pass | acceptance/v2           |
| live     | dedup | 3     | pass  | pass | acceptance/v2           |
| live     | mean  | 1     | pass  | pass | saved (no v2 for mean)  |
| live     | mean  | 3     | pass  | pass | saved (no v2 for mean)  |
| scripted | clamp | 1     | pass  | pass | acceptance/v2           |
| scripted | clamp | 3     | pass  | pass | acceptance/v2           |
| scripted | dedup | 1     | fail  | fail | acceptance/v2           |
| scripted | dedup | 3     | fail  | fail | acceptance/v2           |
| scripted | mean  | 1     | fail  | fail | saved (no v2 for mean)  |
| scripted | mean  | 3     | pass  | pass | saved (no v2 for mean)  |

Scripted and live rows are separate evidence and are not pooled.

Agent runs, `RESULTS.md`, `evidence/report.json`, `evidence/live/*` and the
runner (which still grades with the current suite) are unchanged. No fresh live
run under v2 was made.

Rerun (needs Docker and the `tdca-tests:local` image; refuses to overwrite an
existing report, so use `--output` for a scratch copy):

```bash
.venv/bin/python scripts/regrade_v2.py --output /tmp/regrade-v2.json
```

`report.json` rows are sorted by source, task, limit and carry both patch and
suite SHA-256 hashes (`suite_sha256` is null for `mean`).
