"""Replay the saved patches against acceptance/v2. No model, no network.

Usage: .venv/bin/python scripts/regrade_v2.py [--image IMAGE] [--output PATH]
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.sandbox import execute  # noqa: E402
from agent.tools import Workspace, read_fixed  # noqa: E402

IMAGE = "tdca-tests:local"
OUTPUT = ROOT / "evidence/regrade-v2/report.json"
V2_TASKS = ("clamp", "dedup")  # mean has no v2 suite
SOURCES = {"scripted": ("evidence",), "live": ("evidence", "live")}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def grade(task, source_text, image):
    """Run source_text against acceptance/v2/<task>.json; return the status."""
    suite = read_fixed(("acceptance", "v2"), task + ".json")
    return execute(image, 10, source_text, suite, hidden=True)["status"]


def replay(task, patch):
    """Rebuild the edit from the saved diff, then use the runner's own replay.

    Workspace.replay only accepts the exact diff of an edited workspace, so the
    edit is recovered from the hunk and replay re-checks it byte for byte.
    """
    old, new = [], []
    for line in patch.decode().splitlines(keepends=True)[2:]:
        if line.startswith("@@"):
            continue
        if line[0] in " -":
            old.append(line[1:])
        if line[0] in " +":
            new.append(line[1:])
    work = Workspace(task)
    work.patch(dict(path="solution.py", old="".join(old), new="".join(new)))
    return work.replay(patch)


def rows(image):
    for source, directory in SOURCES.items():
        saved = json.loads(Path(ROOT, *directory, "report.json").read_text())
        for result in saved["results"]:
            task, limit = result["task"], result["limit"]
            verdict = result["acceptance"]["status"]
            patch = read_fixed(directory, f"{task}-{limit}.patch").encode()
            row = dict(
                source=source,
                task=task,
                limit=limit,
                saved_verdict=verdict,
                v2_verdict=verdict,
                graded_under="saved (no v2 for mean)",
                patch_sha256=sha256(patch),
                suite_sha256=None,
            )
            if task in V2_TASKS:
                suite = read_fixed(("acceptance", "v2"), task + ".json")
                row.update(
                    v2_verdict=grade(task, replay(task, patch), image),
                    graded_under="acceptance/v2",
                    suite_sha256=sha256(suite.encode()),
                )
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default=IMAGE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.output.exists():
        sys.exit(f"refusing to overwrite {args.output}")
    report = sorted(
        rows(args.image), key=lambda r: (r["source"], r["task"], r["limit"])
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(rows=report), indent=2, sort_keys=True) + "\n"
    with args.output.open("x") as file:
        file.write(text)
    for row in report:
        print(row["source"], row["task"], row["limit"], row["v2_verdict"])


if __name__ == "__main__":
    main()
