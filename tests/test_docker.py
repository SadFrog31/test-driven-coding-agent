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
