# Test-Driven Coding Agent

Repair a single Python file with scripted or local model edits, then replay the patch in Docker against independent acceptance cases.

![In the scripted mean task, floor division returned 1 for the mean of 1 and 2. A second edit returned 1.5, passed public tests and passed independent patch replay.](docs/media/overview.svg)

## Quick start

Use Linux, Python 3.12, uv, Git, Bash and a local Docker Engine. From the repository root, run the scripted mean task without a model.

```bash
uv sync --locked
image=$(awk 'NR == 1 {print $2}' Dockerfile)
docker pull "$image"
scripts/build
source .venv/bin/activate
python -m agent mean --attempts 2
```

Open the printed directory under `runs/` to inspect the patch and `report.json`. See [runtime setup](docs/running.md) for the full comparison and local Ollama options.

## Scripted demo

The edits are hand-written, including a deliberately incomplete first fix. The [first patch](evidence/mean-1.patch) handled empty input but kept floor division. The [second patch](evidence/mean-3.patch) fixed fractional answers. Across three tasks, [scripted acceptance](RESULTS.md) rose from **1/3 to 2/3** when retries were allowed.

These counts demonstrate the repair loop. They cannot establish whether retries improve model performance.

## Local model results

In the [separate local model run](evidence/live/RESULTS.md), all three known tasks passed on the first edit in both modes. That run did not measure a retry benefit.

## Limits

Both published comparisons used [v1 dedup](acceptance/v1/dedup.json), whose ordered input allowed the original sorting bug to pass independent acceptance. The [current suite](acceptance/dedup.json) adds an unsorted input. The historical scores describe v1 only.

The tasks are small and known in advance. Run task code only through the Docker runner. Review the [isolation limits](SPEC.md#boundaries) before use.

## Design decisions

- **Separate repair from grading.** Public tests guide edits. Independent cases stay outside the repair loop, even when public tests pass.
- **Verify the saved patch.** The agent checks patch integrity and replays the diff in a disposable copy. The working tree stays unchanged.
- **Test the tests.** [Docker checks](tests/test_docker.py) require each buggy original to fail acceptance and an order-preserving dedup implementation to pass.
