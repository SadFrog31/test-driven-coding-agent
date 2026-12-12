# Live Windows Ollama validation

One paired run on three **known development tasks** using the [protocol](PROTOCOL.md) frozen in [8d43c10](https://github.com/SadFrog31/test-driven-coding-agent/commit/8d43c10e403d492d5e1acb12105a2f03dc80373e). The installed qwen3.5:9b digest matched the pin. No evaluation-driven tuning or reruns occurred. [Raw evidence](report.json) includes the contexts, replies, public logs, timings, token counts, patch hashes and acceptance verdicts. The [scripted comparison](../../RESULTS.md) is separate.

| Known task | Single seconds | Iterative seconds | Prompt / generated tokens per arm | Accepted patches |
|---|---:|---:|---:|---|
| clamp | 17.469 | 4.757 | 383 / 101 | [single](clamp-1.patch), [iterative](clamp-3.patch) |
| mean | 5.008 | 4.843 | 490 / 102 | [single](mean-1.patch), [iterative](mean-3.patch) |
| dedup | 5.474 | 5.156 | 436 / 125 | [single](dedup-1.patch), [iterative](dedup-3.patch) |

Both arms accepted 3/3 with three total attempts each. Each used 1,309 prompt tokens and 328 generated tokens. All six baselines reproduced failures. There were zero provider, edit, public retest or acceptance failures, zero paired regressions and zero lost baseline passes.

The model restored the lower bound in clamp, handled empty input and true division in mean, and kept first occurrences in dedup. Each pair had identical first-call contexts and byte-identical patches. Every run stopped after one edit, so the data cannot establish whether retries help.

Mean elapsed time including tests, inference, replay and acceptance was 9.317 s single and 4.919 s iterative. The first provider call took 14.850 s versus 2.173–2.848 s for the rest. The single arm always ran first without warm-up. Model loading and caching may affect timings. These observations establish neither a speed advantage nor performance on unseen bugs.
