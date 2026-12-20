# Test-Driven Coding Agent

A small coding agent that repairs a buggy Python file, then checks the fix against tests it never saw, replayed in a disposable Docker container.

![In the scripted mean task, floor division returned 1 for the mean of 1 and 2. A second edit returned 1.5, passed public tests and passed independent patch replay.](docs/media/overview.svg)

## Key results

- **Found and fixed a hole in my own grader.** The first acceptance suite let the original sorting bug pass, because its test input was already in order. The current suite adds an unsorted input, and Docker CI now checks that every buggy original fails acceptance.
- **Showed the retry loop working, without overclaiming.** With hand-written edits, acceptance rose from 1/3 to 2/3 tasks when retries were allowed. A local model (Qwen 3.5 9B) passed all 3 known tasks on the first edit, so the benefit of retries for a model is not yet measured.
- **Never takes the agent's word for it.** The saved patch is integrity-checked and replayed in a disposable copy inside Docker, and the working tree stays unchanged.

**Tech:** Python 3.12 · pytest · Docker · Ollama (Qwen, optional) · Git · GitHub Actions

## Quick start

Use Linux, Python 3.12, uv, Git, Bash and a local Docker Engine. From the repository root, run the scripted mean task without a model.

```bash
uv sync --locked && docker pull "$(awk 'NR == 1 {print $2}' Dockerfile)"
scripts/build
.venv/bin/python -m agent mean --attempts 2
```

Open the printed directory under `runs/` to inspect the patch and `report.json`. See [runtime setup](docs/running.md) for the full comparison and local Ollama options.

## Scripted demo

The edits are hand-written, including a deliberately incomplete first fix. The [first patch](evidence/mean-1.patch) handled empty input but kept floor division. The [second patch](evidence/mean-3.patch) fixed fractional answers. Across three tasks, [scripted acceptance](RESULTS.md) rose from **1/3 to 2/3** when retries were allowed.

These counts demonstrate the repair loop. They cannot establish whether retries improve model performance.

## Local model results

In the [separate local model run](evidence/live/RESULTS.md), all three known tasks passed on the first edit in both modes. That run did not measure a retry benefit. A [rerun](evidence/live-rerun/README.md) after the `dedup` grader gap was closed produced the same patches, again with no retries needed.

## Limits

Both published comparisons used [v1 dedup](acceptance/v1/dedup.json), whose ordered input allowed the original sorting bug to pass independent acceptance. The [current suite](acceptance/dedup.json) adds an unsorted input. The historical scores describe v1 only.

The tasks are small and known in advance. Run task code only through the Docker runner. Review the [isolation limits](SPEC.md#boundaries) before use.

## Next steps for production

- **Scaling:** test on unseen, multi-file tasks (the current three are small and known in advance), and run tasks in parallel containers from a queue.
- **Monitoring:** log attempts, pass rate per attempt cap and container resource use for every run, and alert when acceptance drops.
- **Cost:** attempts are already capped. Next, track model tokens per accepted patch, so a retry cap can be set from cost as well as quality.

## Design decisions

- **Separate repair from grading.** Public tests guide edits. Independent cases stay outside the repair loop, even when public tests pass.
- **Verify the saved patch.** The agent checks patch integrity and replays the diff in a disposable copy. The working tree stays unchanged.
- **Test the tests.** [Docker checks](tests/test_docker.py) require each buggy original to fail acceptance and an order-preserving dedup implementation to pass.
