import argparse
import copy
import hashlib
import json
import subprocess
import time
from collections import Counter
from contextlib import closing

from .loop import repair
from .providers import OPTIONS, PROMPT, Fake, Ollama
from .sandbox import DOCKER, execute
from .tools import Artifacts, Workspace, read_fixed

TASKS = ("clamp", "mean", "dedup")


HEADER = ("task", "limit", "attempts", "stop", "acceptance", "seconds")


def tokens(rows, key):
    """Sum reported token counts; None when no step reported any."""
    values = [
        step[key] for row in rows for step in row["steps"] if type(step.get(key)) is int
    ]
    return sum(values) if values else None


def summarize(rows):
    """Per attempt limit: outcome counts, attempts, tokens and time."""
    summary = {}
    for limit in sorted({row["limit"] for row in rows}):
        arm = [row for row in rows if row["limit"] == limit]
        seconds = sum(row["seconds"] for row in arm)
        summary[str(limit)] = dict(
            runs=len(arm),
            successes=sum(row["success"] for row in arm),
            attempts=sum(row["attempts"] for row in arm),
            stops=dict(sorted(Counter(row["stop"] for row in arm).items())),
            acceptance=dict(
                sorted(Counter(row["acceptance"]["status"] for row in arm).items())
            ),
            prompt_tokens=tokens(arm, "prompt_tokens"),
            generated_tokens=tokens(arm, "generated_tokens"),
            seconds=round(seconds, 3),
            mean_seconds=round(seconds / len(arm), 3),
        )
    return summary


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def run(frozen, limit, config, provider, out):
    start = time.monotonic()
    work = copy.copy(frozen)
    task = work.task
    result = repair(work, provider, limit, config)
    patch = work.diff()
    out.write(f"{task}-{limit}.patch", patch)
    result.update(
        task=task, limit=limit, attempts=len(result["steps"]), patch_hash=digest(patch)
    )
    return result, work, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=(*TASKS, "all"))
    parser.add_argument(
        "--model", help="exact installed Ollama name:tag (default simulated)"
    )
    parser.add_argument(
        "--windows", action="store_true", help="use Windows curl from WSL"
    )
    parser.add_argument("--digest", help="require this installed model digest")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--attempts", type=int, choices=(1, 2, 3), default=3)
    group.add_argument("--compare", action="store_true")
    parser.add_argument("--tokens", type=int, default=768)
    parser.add_argument("--test-seconds", type=int, default=10)
    parser.add_argument("--model-seconds", type=int, default=90)
    config = parser.parse_args()
    if (config.windows or config.digest) and not config.model:
        parser.error("--windows and --digest require --model")
    if min(config.tokens, config.test_seconds, config.model_seconds) < 1:
        parser.error("limits must be positive")
    try:
        config.image = subprocess.check_output(
            [*DOCKER, "image", "inspect", "tdca-tests:local", "--format={{.Id}}"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except FileNotFoundError:
        parser.error(
            "Docker CLI not found. Install Docker Engine, then run scripts/build."
        )
    except subprocess.CalledProcessError:
        parser.error(
            "Runner image tdca-tests:local is unavailable. Start Docker and run scripts/build."
        )
    try:
        live = (
            Ollama(config.model, config.model_seconds, config.windows, config.digest)
            if config.model
            else None
        )
    except (OSError, ValueError, KeyError) as error:
        parser.error(f"Cannot use local Ollama: {error}")
    with closing(Artifacts()) as out:
        return evaluate(config, live, out)


def evaluate(config, live, out):
    report = dict(
        config=vars(config),
        provider="ollama" if live else "simulated",
        model_digest=live.digest if live else None,
        options=OPTIONS,
        prompt_hash=digest(PROMPT),
        frozen={},
        results=[],
    )
    print(out.path, flush=True)
    print(*HEADER, flush=True)
    pending = []
    tasks = TASKS if config.task == "all" else (config.task,)
    for task in tasks:
        provider = live or Fake(task)
        frozen = Workspace(task)
        report["frozen"][task] = digest(
            [frozen.source, frozen.tests, None if live else provider.edits]
        )
        for limit in (1, 3) if config.compare else (config.attempts,):
            pending.append(run(frozen, limit, config, provider, out))
    # No provider is called after acceptance begins.
    suites = {task: read_fixed(("acceptance",), task + ".json") for task in tasks}
    for result, work, elapsed in pending:
        task = result["task"]
        hidden = suites[task]
        result["acceptance_hash"] = digest(hidden)
        start = time.monotonic()
        name = f"{task}-{result['limit']}.patch"
        try:
            source = work.replay(out.patch_bytes(name))
        except (ValueError, OSError, subprocess.SubprocessError):
            verdict = dict(status="invalid_patch", exit=None, seconds=0)
        else:
            verdict = execute(
                config.image, config.test_seconds, source, hidden, hidden=True
            )
        result.update(
            acceptance=verdict,
            seconds=round(elapsed + time.monotonic() - start, 3),
            success=result["stop"] == "public_pass" and verdict["status"] == "pass",
        )
        report["results"].append(result)
        print(
            task,
            result["limit"],
            result["attempts"],
            result["stop"],
            verdict["status"],
            result["seconds"],
        )
    rows = report["results"]
    report["successes"] = sum(r["success"] for r in rows)
    report["summary"] = summarize(rows)
    if config.compare:
        report["regressions"] = [
            a["task"]
            for a, b in zip(rows[::2], rows[1::2])
            if a["success"] and not b["success"]
        ]
    out.write("report.json", json.dumps(report, indent=2) + "\n")
    return int(any(not row["success"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
