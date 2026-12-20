import json
import subprocess
import sys
from pathlib import Path

import pytest

from agent.__main__ import TASKS
from agent.loop import passed
from agent.sandbox import execute

IMAGE = "tdca-tests:local"


def test_runtime():
    probe = f"""import os
import pytest
from importlib.metadata import version

def test_policy():
    assert pytest.__version__ == version("pytest") == {pytest.__version__!r}
    assert pytest.__file__ == "/opt/packages/pytest/__init__.py"
    assert os.getuid()==65534
    assert os.listdir('/sys/class/net')==['lo']
    assert not os.path.exists('/var/run/docker.sock')
    assert not os.path.exists('/opt/acceptance')
    assert not any('PROXY' in k.upper() or 'TOKEN' in k.upper() for k in os.environ)
    assert os.statvfs('/').f_flag & os.ST_RDONLY
    status=open('/proc/self/status').read().splitlines()
    assert 'NoNewPrivs: 1' in [' '.join(line.split()) for line in status]
    assert int(next(line.split()[1] for line in status if line.startswith('CapEff:')),16)==0
"""
    result = execute(IMAGE, 10, "", probe)
    assert result["status"] == "pass", result
    assert passed(result) == {"test_policy"}, result


def test_timeout():
    assert (
        execute(IMAGE, 2, "", "def test_forever():\n    while True: pass")["status"]
        == "timeout"
    )


def test_redaction():
    result = execute(
        IMAGE,
        10,
        "def f(x): print(x); return 42",
        json.dumps(dict(function="f", inputs=[["private"]], expected=[42])),
        hidden=True,
    )
    assert result["status"] == "fail" and set(result) == {"status", "exit", "seconds"}


def test_paired_cli():
    proc = subprocess.run(
        [sys.executable, "-m", "agent", "all", "--compare"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1, proc.stderr
    lines = proc.stdout.splitlines()
    out = Path(lines[0])
    assert lines[1].split() == [
        "task",
        "limit",
        "attempts",
        "stop",
        "acceptance",
        "seconds",
    ]
    report = json.loads((out / "report.json").read_text())
    assert report["provider"] == "simulated"
    assert report["regressions"] == []
    summary = report["summary"]
    assert {
        k: (v["runs"], v["successes"], v["attempts"]) for k, v in summary.items()
    } == {
        "1": (3, 1, 3),
        "3": (3, 2, 4),
    }
    assert summary["1"]["stops"] == {"attempt_limit": 1, "public_pass": 2}
    assert summary["3"]["acceptance"] == {"fail": 1, "pass": 2}
    # Scripted replies use no model, so no tokens are reported.
    assert summary["3"]["generated_tokens"] is None
    assert [
        (r["task"], r["limit"], r["attempts"], r["success"]) for r in report["results"]
    ] == [
        ("clamp", 1, 1, True),
        ("clamp", 3, 1, True),
        ("mean", 1, 1, False),
        ("mean", 3, 2, True),
        ("dedup", 1, 1, False),
        ("dedup", 3, 1, False),
    ]
    for row in report["results"]:
        assert row["baseline"]["status"] == "fail" and not row["lost_public"]
        assert row["acceptance"]["status"] == ("pass" if row["success"] else "fail")
        assert "log" not in row["acceptance"]
        assert row["stop"] == (
            "attempt_limit"
            if row["task"] == "mean" and row["limit"] == 1
            else "public_pass"
        )
        subprocess.run(
            ["git", "apply", "--check", out / f"{row['task']}-{row['limit']}.patch"],
            check=True,
        )


def test_output_limit():
    result = execute(IMAGE, 10, "", "def test_loud(): print('x'*70000)")
    assert result["status"] == "output_limit" and not result["log"]


def test_acceptance_ignores_pytest_and_rejects_summary():
    suite = json.dumps(dict(function="f", inputs=[[1]], expected=[2]))
    candidate = """from pathlib import Path
Path('pytest.ini').write_text('[pytest]\\naddopts = --collect-only')
Path('test_case.py').write_text('def test_pass(): pass')
print('=== 1 passed in 0.01s ===')
raise SystemExit(0)
"""
    assert execute(IMAGE, 10, candidate, suite, hidden=True)["status"] == "fail"


@pytest.mark.parametrize("task", TASKS)
def test_original_fails_acceptance(task):
    source = (Path("tasks") / task / "solution.py").read_text()
    suite = (Path("acceptance") / f"{task}.json").read_text()
    result = execute(IMAGE, 10, source, suite, hidden=True)
    # A runner error or exception must not count as catching the bug.
    assert (result["exit"], result["status"]) == (0, "fail")


def test_order_preserving_dedup_passes():
    suite = Path("acceptance/dedup.json").read_text()
    source = "def unique(items): return list(dict.fromkeys(items))"
    assert execute(IMAGE, 10, source, suite, hidden=True)["status"] == "pass"


# Plausible wrong repairs: each passes the task's public tests.
WRONG_VARIANTS = [
    pytest.param(
        "mean",
        "def mean(values):\n    return round(sum(values) / len(values), 1) if values else 0",
        id="mean-rounds-to-one-decimal",
    ),
    pytest.param(
        "mean",
        "def mean(values):\n    return abs(sum(values)) / len(values) if values else 0",
        id="mean-abs-sum",
    ),
    pytest.param(
        "mean",
        "def mean(values):\n"
        "    ordered = sorted(values)\n"
        "    mid = len(ordered) // 2\n"
        "    if not ordered:\n"
        "        return 0\n"
        "    if len(ordered) % 2:\n"
        "        return ordered[mid]\n"
        "    return (ordered[mid - 1] + ordered[mid]) / 2",
        id="mean-median-instead-of-mean",
    ),
    pytest.param(
        "clamp",
        "def clamp(x, low, high):\n    return min(max(x, 0), high)",
        id="clamp-hardcoded-zero-low",
    ),
    pytest.param(
        "clamp",
        "def clamp(x, low, high):\n    return max(min(x, high), 0)",
        id="clamp-hardcoded-zero-low-swapped-order",
    ),
    pytest.param(
        "dedup",
        "def unique(items): return sorted(set(items), reverse=True)",
        id="dedup-sorted-descending",
    ),
]

# Known grader gaps: wrong repairs that current acceptance still accepts.
# When acceptance is extended to cover one, test_known_grader_gap fails: move
# that variant to WRONG_VARIANTS.
KNOWN_GAPS = [
    pytest.param(
        "clamp",
        "def clamp(x, low, high):\n    return low if x < 0 else min(x, high)",
        id="clamp-negative-means-low",  # acceptance has no in-range negative input
    ),
    pytest.param(
        "dedup",
        "def unique(items): return [x for x in dict.fromkeys(items) if x]",
        id="dedup-drops-zero",  # acceptance has no zero or other falsy input
    ),
]


def _acceptance(task, source, suite_dir="acceptance"):
    public = (Path("tasks") / task / "test_public.py").read_text()
    # The variant must slip past public tests, or this proves nothing.
    assert execute(IMAGE, 10, source, public)["status"] == "pass"
    suite = (Path(suite_dir) / f"{task}.json").read_text()
    result = execute(IMAGE, 10, source, suite, hidden=True)
    assert result["exit"] == 0
    return result["status"]


@pytest.mark.parametrize(("task", "source"), WRONG_VARIANTS)
def test_acceptance_rejects_wrong_variant(task, source):
    assert _acceptance(task, source) == "fail"


@pytest.mark.parametrize(("task", "source"), KNOWN_GAPS)
def test_known_grader_gap(task, source):
    assert _acceptance(task, source) == "pass", "acceptance now rejects this variant"


# Suite v2 adds cases for the two known gaps. The live agent still grades with
# the current suite; v2 is exercised only by these tests.
V2 = "acceptance/v2"
V2_TASKS = ("clamp", "dedup")
V2_CONTROLS = {
    "clamp": "def clamp(x, low, high):\n    return max(low, min(x, high))",
    "dedup": "def unique(items): return list(dict.fromkeys(items))",
}


@pytest.mark.parametrize(
    ("task", "source"),
    [p for p in WRONG_VARIANTS + KNOWN_GAPS if p.values[0] in V2_TASKS],
)
def test_v2_rejects_wrong_variant_and_gap(task, source):
    assert _acceptance(task, source, V2) == "fail"


@pytest.mark.parametrize("task", V2_TASKS)
def test_v2_original_fails(task):
    source = (Path("tasks") / task / "solution.py").read_text()
    suite = (Path(V2) / f"{task}.json").read_text()
    result = execute(IMAGE, 10, source, suite, hidden=True)
    assert (result["exit"], result["status"]) == (0, "fail")


@pytest.mark.parametrize("task", V2_TASKS)
def test_v2_correct_control_passes(task):
    suite = (Path(V2) / f"{task}.json").read_text()
    result = execute(IMAGE, 10, V2_CONTROLS[task], suite, hidden=True)
    assert result["status"] == "pass"


def test_regrade_grade_uses_v2():
    from scripts.regrade_v2 import grade

    wrong = next(p.values[1] for p in KNOWN_GAPS if p.values[0] == "clamp")
    assert grade("clamp", wrong, IMAGE) == "fail"
    assert grade("clamp", V2_CONTROLS["clamp"], IMAGE) == "pass"
