# Test-Driven Coding Agent

A host CLI for small, single-file Python bugs. One scripted or local Ollama provider proposes literal replacements. Fresh Docker containers run public pytest tests and independent acceptance calls. Output stays in a new `runs/` directory for review.

## Live local-model comparison

[Windows Ollama results](evidence/live/RESULTS.md) on three known tasks with qwen3.5:9b were 3/3 accepted in both arms. Every run succeeded on its first edit, leaving the benefit of retries unmeasured.

## Scripted-provider comparison

The checked-in [comparison](RESULTS.md) uses deterministic scripted edits and real Docker execution. One attempt solved 1/3 tasks. Up to three attempts solved 2/3.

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

For Windows Ollama from WSL, follow the [frozen command](evidence/live/PROTOCOL.md). It requires working WSL interop and Windows `curl.exe` on PATH. The `--windows` option targets Windows loopback with proxies disabled. Use `--digest` to require the exact installed model. Without `--windows`, requests use Linux loopback.

The CLI prints the output directory followed by task, attempt cap, attempts used, public stop reason, acceptance verdict and seconds. Exit 0 requires every row to succeed. The scripted comparison intentionally exits 1. Inspect `report.json` and the cumulative unified diffs. Check a patch with `git apply --check evidence/mean-3.patch`. Acceptance replays the saved patch in a disposable copy. The checkout stays unchanged.

[Specification](SPEC.md) · [Scripted results](RESULTS.md) · [Live results](evidence/live/RESULTS.md) · [Handoff](STATUS.md)

## Validation details

Literal edit anchors must occur once, including overlapping occurrences. Host acceptance compares nested integer results by type and value. For floating-point expectations, an equal JSON integer or float is allowed. Booleans cannot substitute for numbers. The native model client rejects incomplete fixed-length responses before parsing JSON.

## pytest maintenance

The development pin and lock select pytest 9.2.0 for Python 3.12. [CVE-2025-71176](https://github.com/advisories/GHSA-6w46-j5rx-g56g), GHSA-6w46-j5rx-g56g and [PYSEC-2026-1845](https://osv.dev/vulnerability/PYSEC-2026-1845) describe one Unix temporary-directory issue. The [release notes](https://docs.pytest.org/en/stable/changelog.html#pytest-9-0-3) identify 9.0.3 as the first patched release. Run `uv audit --locked` with OSV access separately from offline CI.

After changing the lock, warm the caches again and run `scripts/ci`. CI gives host pytest a private temporary root. `scripts/build` syncs the locked environment before staging its installed wheel contents into `/opt/packages`. The Docker probe checks the imported pytest path, version and distribution metadata against the host. Rebuild existing local images before use.

With `-c /dev/null`, pytest 9.2.0 roots the public suite at the working directory. Verbose IDs now use `test_case.py::`, which the lost-pass check recognizes. Historical 8.4.2 logs used `../dev::` and remain unchanged. The [sandbox limits](SPEC.md#boundaries) and independent JSON acceptance after patch replay remain necessary even when the dependency audit passes.

## Acceptance suite versions

The published comparisons above used [v1 dedup](acceptance/v1/dedup.json).
Its ordered example also accepts the buggy sorted implementation. The
current [v2 suite](acceptance/dedup.json) adds an unsorted example to
distinguish first occurrence order from sorting. Historical results remain
v1 measurements. Run `scripts/ci` with the documented caches to check that
all three original solutions execute but fail independent acceptance.
