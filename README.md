# Test-Driven Coding Agent

A host CLI for small, single-file Python bugs. One scripted or local Ollama provider proposes literal replacements. Fresh Docker containers run public pytest tests and independent acceptance calls. Output stays in a new `runs/` directory for review.

## Scripted-provider comparison

The checked-in [comparison](RESULTS.md) uses deterministic scripted edits and real Docker execution. One attempt solved 1/3 tasks. Up to three attempts solved 2/3. No live model was evaluated. Live Ollama connectivity is the next unfinished validation step.

## Start

Use Linux with Python 3.12, uv, Git, Bash and a local Docker Engine on the default Unix socket. From this checkout, populate caches once with network access.

```sh
uv sync --locked
docker pull "$(awk 'NR == 1 {print $2}' Dockerfile)"
scripts/ci
```

`scripts/ci` is the offline CI entry point. It checks the lock, Ruff, unit tests, image build, runtime probes and paired simulation. It requires warm uv and Docker caches. No hosted runners, model downloads or API keys are needed. Never run pytest directly on task files.

```sh
uv run --offline --locked python -m agent mean --attempts 2
uv run --offline --locked python -m agent all --compare
# For live inference, use an already installed local tag
uv run --offline --locked python -m agent all --compare --model "$LOCAL_TAG" --tokens 768 --test-seconds 10 --model-seconds 90
```

The CLI prints the output directory followed by task, attempt cap, attempts used, public stop reason, acceptance verdict and seconds. Exit 0 requires every row to succeed. The scripted comparison intentionally exits 1. Inspect `report.json` and the cumulative unified diffs. Check a patch with `git apply --check evidence/mean-3.patch`. Acceptance replays the saved patch in a disposable copy. The checkout stays unchanged.

[Specification](SPEC.md) · [Measured results](RESULTS.md) · [Handoff](STATUS.md)
