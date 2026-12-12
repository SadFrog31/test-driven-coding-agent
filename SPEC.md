# Specification and milestones

1. **Fixtures** — Freeze a UTF-8, newline-terminated solution and public pytest file per task. Each file is limited to 16 KiB. Register task names in the CLI. Keep scripted edits in fixtures and independent tests in acceptance.
2. **Repair** — Reproduce a failure or collection error. Read only solution.py and test_public.py. Send both and up to 4,000 trailing public log characters to one provider. Accept one JSON replacement with a unique old string in solution.py. Invalid replies consume attempts. Retest valid edits and stop on public success, exhausted budget or infrastructure failure. Require 1–3 attempts as the cap.
3. **Evaluation** — Start each arm from the same in-memory snapshot and provider configuration. After all repairs finish, test final candidates separately. Return only acceptance status, exit, duration and suite digest. Success requires reproduced failure, public pass and acceptance pass. Track lost baseline public passes and single-success to iterative-failure regressions.
4. **Reproduction** — Check patches, paired outcomes, isolation probes and timeouts in offline CI from a clean checkout.

## Boundaries

The orchestrator owns Docker and sends JSON through stdin. Each task container has no host mounts, network beyond loopback, added credentials or Docker socket. It uses UID 65534, no capabilities, no new privileges, a read-only root, 16 MiB scratch, one CPU, 256 MiB memory including swap, 32 processes and 128 open files. The host limits combined output to 64 KiB and requests forced removal on timeout. Cleanup can take additional time.

Trust the host, checkout infrastructure, Docker daemon, image and local model service. Task inputs use fixed names, directory file descriptors and no-follow opens. Edits stay in memory. Treat patches and public logs as untrusted. Docker shares the kernel. These tests do not establish resistance to container escapes, hostile concurrent checkout changes or pytest tampering. Candidate code runs alongside acceptance tests only during evaluation and could inspect or spoof that process. Hidden means unavailable to the repair loop. Repository readers can see the suites.

Ollama calls use host loopback port 11434, an installed tag, seed 42, temperature 0 and 4,096 context tokens. Keep the tag fixed. The per-request deadline limits host waiting. The generation budget is shared across attempts via num_predict and reported eval_count. Missing counts stop further calls. Prompt tokens are recorded separately. Scripted replies use no model.
