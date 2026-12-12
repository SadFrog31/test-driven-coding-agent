import json
import subprocess
import sys
from pathlib import Path

from agent.sandbox import execute

IMAGE = "tdca-tests:local"


def test_runtime():
    probe = """import os

def test_policy():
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


def test_timeout():
    assert (
        execute(IMAGE, 2, "", "def test_forever():\n    while True: pass")["status"]
        == "timeout"
    )


def test_redaction():
    result = execute(
        IMAGE, 10, "", "def test_private(): assert False, 'private'", hidden=True
    )
    assert result["status"] == "fail" and set(result) == {"status", "exit", "seconds"}


def test_paired_cli():
    proc = subprocess.run(
        [sys.executable, "-m", "agent", "all", "--compare"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 1, proc.stderr
    out = Path(proc.stdout.splitlines()[0])
    report = json.loads((out / "report.json").read_text())
    assert report["provider"] == "simulated"
    assert report["regressions"] == []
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
