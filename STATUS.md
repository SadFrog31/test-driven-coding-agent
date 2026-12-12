# Handoff

Next unfinished validation step is live Ollama connectivity on host loopback. The original probe failed. This audit used scripted replies and mocked HTTP only. No live performance was measured.

Audit of 0a0d0f0 found that acceptance skipped patch replay and shared pytest with candidate code. Acceptance now checks the saved diff, runs the same examples in isolated Docker calls and keeps expected values on the host. The repair phase ends before acceptance data is read.

Invalid token counts now stop repair before editing. The runner bounds output, rejects oversized responses and pins artifact directories. Regression tests cover tampered patches, hidden feedback separation, limits and path handling.

Scripted results remain 1/3 single and 2/3 iterative. All six patches match the original evidence. See SPEC.md for trust assumptions and RESULTS.md for measured timings.
