# Handoff

Live validation completed through Windows curl on loopback from WSL. The Linux sandbox blocked WSL interop. Running the host orchestrator with interop access worked without network changes. No sibling files were changed.

Commit 8d43c10 froze the protocol before inference. Qwen 3.5 9B solved all three known tasks in both arms on the first edit. No regressions occurred. Retries were never needed, and fixed ordering limits timing comparisons. These results do not estimate success on unseen tasks.

See evidence/live/RESULTS.md for live timings, tokens, patches and raw outputs. The original scripted comparison remains in RESULTS.md and evidence/report.json. Offline CI uses scripted and mocked providers only.

## Audit follow-up

Native HTTP checks reject short replies. The edit guard rejects overlapping matches and host acceptance checks nested integer types. Saved edits still reconstruct all twelve recorded patches. No inference or task rerun occurred. Docker socket access was denied, so runtime isolation, acceptance and cleanup remain unverified for this revision.
