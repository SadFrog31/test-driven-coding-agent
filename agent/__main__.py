import copy
import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from .loop import repair
from .providers import Fake, Ollama, OPTIONS, PROMPT
from .sandbox import execute
from .tools import ROOT, Workspace, read_fixed

TASKS = ("clamp", "mean", "dedup")


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def run(frozen, limit, config, provider, out):
    start = time.monotonic()
    work = copy.copy(frozen)
    task = work.task
    result = repair(work, provider, limit, config)
    patch = work.diff()
    (out / f"{task}-{limit}.patch").write_text(patch)
    result.update(
        task=task, limit=limit, attempts=len(result["steps"]), patch_hash=digest(patch)
    )
    return result, work.source, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=(*TASKS, "all"))
    parser.add_argument(
        "--model", help="exact installed Ollama name:tag (default simulated)"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--attempts", type=int, choices=(1, 2, 3), default=3)
    group.add_argument("--compare", action="store_true")
    parser.add_argument("--tokens", type=int, default=768)
    parser.add_argument("--test-seconds", type=int, default=10)
    parser.add_argument("--model-seconds", type=int, default=90)
    config = parser.parse_args()
    if min(config.tokens, config.test_seconds, config.model_seconds) < 1:
        parser.error("limits must be positive")
    config.image = subprocess.check_output(
        ["docker", "image", "inspect", "tdca-tests:local", "--format={{.Id}}"],
        text=True,
    ).strip()
    try:
        live = Ollama(config.model, config.model_seconds) if config.model else None
    except (OSError, ValueError, KeyError) as error:
        parser.error(f"Cannot use local Ollama: {error}")
    root = ROOT / "runs"
    root.mkdir(exist_ok=True)
    if root.is_symlink():
        parser.error("symlink output directory")
    out = Path(tempfile.mkdtemp(dir=root))
    report = dict(
        config=vars(config),
        provider="ollama" if live else "simulated",
        model_digest=live.digest if live else None,
        options=OPTIONS,
        prompt_hash=digest(PROMPT),
        frozen={},
        results=[],
    )
    print(out, flush=True)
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
    suites = {task: read_fixed(("acceptance",), task + ".py") for task in tasks}
    for result, source, elapsed in pending:
        task = result["task"]
        hidden = suites[task]
        result["acceptance_hash"] = digest(hidden)
        verdict = execute(
            config.image, config.test_seconds, source, hidden, hidden=True
        )
        result.update(
            acceptance=verdict,
            seconds=round(elapsed + verdict["seconds"], 3),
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
    if config.compare:
        report["regressions"] = [
            a["task"]
            for a, b in zip(rows[::2], rows[1::2])
            if a["success"] and not b["success"]
        ]
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(any(not row["success"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
