import http.client
import json
from types import SimpleNamespace

import pytest

from agent import loop, providers, sandbox, tools

config = SimpleNamespace(
    tokens=10, test_seconds=2, model_seconds=1, model="test", image="local"
)


@pytest.mark.parametrize(
    "path",
    [
        "../solution.py",
        "/solution.py",
        "test_public.py",
        "./solution.py",
        "solution.py\0",
        "acceptance/clamp.py",
    ],
)
def test_permissions(path):
    work = tools.Workspace("clamp")
    with pytest.raises(ValueError):
        work.patch(dict(path=path, old="min", new="max"))
    if path != "test_public.py":
        with pytest.raises(ValueError):
            work.read(path)
    assert not work.diff()


def test_link_and_parent_rejection(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "ROOT", tmp_path)
    (tmp_path / "target").write_text("private")
    (tmp_path / "link").symlink_to("target")
    (tmp_path / "parent").symlink_to(tmp_path)
    for folder, name in [
        ((), "link"),
        (("parent",), "target"),
        (("..",), "target"),
        ((), "/etc/passwd"),
    ]:
        with pytest.raises((OSError, ValueError)):
            tools.read_fixed(folder, name)


def test_atomic_edits():
    work = tools.Workspace("mean")
    for old, new in [("values", "x"), ("", "x"), ("sum", "sum"), ("sum", "x" * 20000)]:
        with pytest.raises(ValueError):
            work.patch(dict(path="solution.py", old=old, new=new))
        assert not work.diff()


@pytest.mark.parametrize(
    "cost,attempts,stop",
    [(2, 3, "attempt_limit"), (5, 2, "token_limit"), (None, 1, "token_limit")],
)
def test_budgets(monkeypatch, cost, attempts, stop):
    monkeypatch.setattr(
        loop, "execute", lambda *_: dict(status="fail", log="public failure")
    )

    def propose(i, context, budget, seconds):
        assert set(context) == {"solution.py", "test_public.py", "public", "error"}
        assert budget == 10 - i * (cost or 0)
        return "bad JSON", 4, cost

    result = loop.repair(
        tools.Workspace("mean"), SimpleNamespace(propose=propose), 3, config
    )
    assert result["stop"] == stop and len(result["steps"]) == attempts


@pytest.mark.parametrize("status", ["pass", "timeout", "runner_error"])
def test_no_blind_edits(monkeypatch, status):
    monkeypatch.setattr(loop, "execute", lambda *_: dict(status=status, log=""))
    assert not loop.repair(tools.Workspace("mean"), None, 3, config)["steps"]


def test_local_protocol(monkeypatch):
    def respond(endpoint, body, seconds):
        if endpoint == "tags":
            return {"models": [dict(name="local:1", digest="id", size=500)]}
        assert endpoint == "generate" and body["options"]["num_predict"] == 8
        assert json.loads(body["prompt"]) == {"public": "failed"}
        return dict(
            model="local:1",
            done=True,
            response="{}",
            eval_count=2,
            prompt_eval_count=50,
        )

    monkeypatch.setattr(providers, "request", respond)
    with pytest.raises(ValueError):
        providers.Ollama("unknown", 1)
    model = providers.Ollama("local:1", 1)
    assert model.propose(0, {"public": "failed"}, 8, 1) == ("{}", 50, 2)


def test_policy():
    cmd = sandbox.command("run-id", "image")
    assert {
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=32",
        "--memory=256m",
        "--cpus=1",
        "--user=65534:65534",
        "--pull=never",
    } <= set(cmd)
    assert not any(
        arg.startswith(("--mount", "--privileged", "--volume", "-v", "-e", "--env"))
        for arg in cmd
    )


def test_hard_limit():
    with pytest.raises(ValueError):
        loop.repair(None, None, 4, config)


def test_iterative_feedback_and_regression(monkeypatch):
    logs = iter(["test_case.py::old PASSED", "new failure", "final failure"])
    monkeypatch.setattr(loop, "execute", lambda *_: dict(status="fail", log=next(logs)))

    def propose(i, context, budget, seconds):
        if i:
            assert context["public"] == "new failure"
            assert "max(x, high)" in context["solution.py"]
            raise TimeoutError
        return json.dumps(dict(path="solution.py", old="min", new="max")), 5, 2

    result = loop.repair(
        tools.Workspace("clamp"), SimpleNamespace(propose=propose), 3, config
    )
    assert result["lost_public"] == ["old"] and result["stop"] == "provider_error"


@pytest.mark.parametrize("count", [None, -1, 0, True, 1.5, "1", 11])
def test_unverified_generation_never_edits(monkeypatch, count):
    monkeypatch.setattr(loop, "execute", lambda *_: dict(status="fail", log=""))
    work = tools.Workspace("mean")
    reply = json.dumps(dict(path="solution.py", old=" // ", new=" / "))
    result = loop.repair(
        work, SimpleNamespace(propose=lambda *_: (reply, 1, count)), 3, config
    )
    assert not work.diff()
    assert result["stop"] == "token_limit" and len(result["steps"]) == 1


def test_non_lf_separator_does_not_split_patch():
    work = tools.Workspace("mean")
    work.patch(dict(path="solution.py", old="arithmetic", new="arithmetic\u2028"))
    assert "arithmetic\u2028 mean" in work.diff()


def test_output_paths_and_links(tmp_path, monkeypatch):
    from contextlib import closing

    monkeypatch.setattr(tools, "ROOT", tmp_path)
    target = tmp_path / "target"
    target.write_text("unchanged")
    with closing(tools.Artifacts()) as out:
        (out.path / "link").symlink_to(target)
        (out.path / "hard").hardlink_to(target)
        for name in ("../target", str(target), "link", "hard"):
            with pytest.raises((ValueError, OSError)):
                out.write(name, "changed")
            with pytest.raises((ValueError, OSError)):
                out.patch_bytes(name)
        assert target.read_text() == "unchanged"
    (tmp_path / "runs").rename(tmp_path / "original")
    (tmp_path / "runs").symlink_to(tmp_path / "original")
    with pytest.raises(OSError):
        tools.Artifacts()


def test_acceptance_phase_and_patch_integrity(tmp_path, monkeypatch):
    from contextlib import closing

    from agent import __main__ as cli

    events = []
    secret = "acceptance canary"

    def public(*args):
        return dict(status="pass" if "max(low" in args[2] else "fail", log="public")

    def propose(i, context, *_):
        assert secret not in json.dumps(context)
        events.append("model")
        return providers.Fake("clamp").propose(i, context, 10, 1)[0], 2, 5

    def load_suite(folder, name):
        events.append("read suite")
        return secret

    def accept(image, seconds, source, suite, hidden):
        assert hidden and suite == secret and "max(low, min(x, high))" in source
        events.append("accept")
        return dict(status="pass", exit=0, seconds=1)

    monkeypatch.setattr(loop, "execute", public)
    monkeypatch.setattr(cli, "execute", accept)
    monkeypatch.setattr(cli, "read_fixed", load_suite)
    cfg = SimpleNamespace(**vars(config), task="clamp", compare=True)
    provider = SimpleNamespace(digest="mock", propose=propose)
    with monkeypatch.context() as paths:
        paths.setattr(tools, "ROOT", tmp_path)
        artifacts = tools.Artifacts()
    with closing(artifacts) as out:
        read = out.patch_bytes

        def tamper(name):
            if name == "clamp-3.patch":
                (out.path / name).write_text("--- a/tasks/clamp/test_public.py\n")
            return read(name)

        monkeypatch.setattr(out, "patch_bytes", tamper)
        assert cli.evaluate(cfg, provider, out) == 1
        report = (out.path / "report.json").read_text()
        assert secret not in report
        first, second = json.loads(report)["results"]
        assert first["success"] and not second["success"]
        assert second["acceptance"]["status"] == "invalid_patch"
    assert events == ["model", "model", "read suite", "accept"]


def test_response_size_and_deadline(monkeypatch):
    import time

    class Stub:
        status = 200
        length = None

        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

        def request(self, *args):
            pass

        def getresponse(self):
            return self

        def read(self, n):
            return b"{}" + b" " * (n - 2)

    monkeypatch.setattr(providers.http.client, "HTTPConnection", Stub)
    with pytest.raises(ValueError, match="oversized"):
        providers.request("tags", None, 1)
    monkeypatch.setattr(Stub, "read", lambda *_: time.sleep(2))
    with pytest.raises(TimeoutError):
        providers.request("tags", None, 0.05)


@pytest.mark.parametrize(
    "name", ["pytest.ini", "conftest.py", "pyproject.toml", "test_public.py"]
)
def test_infrastructure_is_read_only(name):
    work = tools.Workspace("mean")
    with pytest.raises(ValueError):
        work.patch(dict(path=name, old="sum", new="other"))
    assert not work.diff()


def test_input_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "ROOT", tmp_path)
    source = tmp_path / "source"
    source.write_bytes(b"x" * (tools.LIMIT + 1))
    with pytest.raises(ValueError, match="too large"):
        tools.read_fixed((), "source")
    source.write_text("ok")
    (tmp_path / "alias").hardlink_to(source)
    with pytest.raises(ValueError, match="regular file"):
        tools.read_fixed((), "source")


def test_windows_loopback_pinning(monkeypatch):
    tag = dict(name="local:1", size=5, digest="pinned")

    def curl(cmd, **kwargs):
        assert cmd[:4] == ["curl.exe", "--disable", "--noproxy", "*"]
        assert cmd[-1].startswith("http://127.0.0.1:11434/api/")
        assert kwargs["timeout"] == 8 and "--max-filesize" in cmd
        reply = dict(models=[tag])
        if cmd[-1].endswith("generate"):
            assert "@-" in cmd and "sample" not in str(cmd)
            body = json.loads(kwargs["input"])
            assert body["think"] is False and body["options"]["num_predict"] == 17
            reply = dict(model="local:1", done=True, response="{}", eval_count=3)
        return SimpleNamespace(returncode=0, stdout=json.dumps(reply).encode())

    monkeypatch.setattr(providers.subprocess, "run", curl)
    with pytest.raises(ValueError):
        providers.Ollama("local:1", 8, True, "other")
    model = providers.Ollama("local:1", 8, True, "pinned")
    assert model.propose(0, {"public": "sample"}, 17, 8) == ("{}", None, 3)
    tag["digest"] = "changed"
    with pytest.raises(ValueError):
        model.propose(1, {}, 14, 8)


def test_overlapping_edit():
    work = tools.Workspace("dedup")
    work.source = "aaa\n"
    with pytest.raises(ValueError):
        work.patch({"path": "solution.py", "old": "aa", "new": "X"})
    assert work.source == "aaa\n"


@pytest.mark.parametrize(
    "log, status",
    [
        ("[[true,2,3],[3,1,2]]", "fail"),
        ("[[1.0,2,3],[3,1,2]]", "fail"),
        ("[[1,2,3],[1,2,3]]", "fail"),
        ("[[1,2,3],[3,1,2]]", "pass"),
    ],
)
def test_nested_integer_acceptance(monkeypatch, log, status):
    from unittest.mock import MagicMock

    monkeypatch.setattr(sandbox.subprocess, "Popen", MagicMock())
    monkeypatch.setattr(sandbox, "collect", lambda *_: (0, log))
    tests = tools.read_fixed(("acceptance",), "dedup.json")
    assert sandbox.execute("mock", 1, "", tests, hidden=True)["status"] == status


@pytest.mark.parametrize(
    "headers,body,error",
    [
        (b"Content-Length: 12", b"{}", ValueError),
        (b"Content-Length: 1048577", b"{}", ValueError),
        (b"Content-Length: 2", b"{}", None),
        (b"Content-Length: 1048576", b"{}" + b" " * 1048574, None),
        (b"Transfer-Encoding: chunked", b"2\r\n{}\r\n0\r\n\r\n", None),
        (b"Transfer-Encoding: chunked", b"2\r\n{}\r\n", http.client.IncompleteRead),
        (b"Connection: close", b"{}", None),
    ],
    ids=[
        "short",
        "oversized",
        "complete",
        "limit",
        "chunked",
        "truncated_chunk",
        "eof",
    ],
)
def test_native_framing(headers, body, error):
    from io import BytesIO
    from unittest.mock import patch

    def request():
        return providers.request("tags", None, 2)

    with patch("socket.create_connection") as connect:
        connect.return_value.makefile.return_value = BytesIO(
            b"HTTP/1.1 200 OK\r\n" + headers + b"\r\n\r\n" + body
        )
        if error:
            with pytest.raises(error):
                request()
        else:
            assert request() == {}


def run_row(limit, success, attempts, stop, acceptance, seconds, steps=()):
    return dict(
        limit=limit,
        success=success,
        attempts=attempts,
        stop=stop,
        acceptance=dict(status=acceptance),
        seconds=seconds,
        steps=list(steps),
    )


def test_summary_per_attempt_limit():
    from agent import __main__ as cli

    rows = [
        run_row(1, True, 1, "public_pass", "pass", 2.0),
        run_row(1, False, 1, "attempt_limit", "fail", 3.0),
        run_row(
            3,
            True,
            2,
            "public_pass",
            "pass",
            4.0,
            [
                dict(prompt_tokens=100, generated_tokens=20),
                dict(prompt_tokens=120, generated_tokens=25),
            ],
        ),
        run_row(3, False, 1, "provider_error", "fail", 1.0, [dict(error="OSError")]),
    ]
    summary = cli.summarize(rows)
    assert summary["1"] == dict(
        runs=2,
        successes=1,
        attempts=2,
        stops={"attempt_limit": 1, "public_pass": 1},
        acceptance={"fail": 1, "pass": 1},
        prompt_tokens=None,
        generated_tokens=None,
        seconds=5.0,
        mean_seconds=2.5,
    )
    assert summary["3"]["prompt_tokens"] == 220
    assert summary["3"]["generated_tokens"] == 45
    assert summary["3"]["stops"] == {"provider_error": 1, "public_pass": 1}


@pytest.mark.parametrize(
    "error, message",
    [
        (FileNotFoundError(), "Docker CLI not found"),
        (
            __import__("subprocess").CalledProcessError(1, "docker"),
            "tdca-tests:local is unavailable",
        ),
    ],
)
def test_missing_docker_or_image_is_explained(monkeypatch, capsys, error, message):
    from agent import __main__ as cli

    def inspect(*args, **kwargs):
        raise error

    monkeypatch.setattr(cli.subprocess, "check_output", inspect)
    monkeypatch.setattr("sys.argv", ["agent", "mean"])
    with pytest.raises(SystemExit) as exit_info:
        cli.main()
    assert exit_info.value.code == 2
    err = capsys.readouterr().err
    assert message in err and "Traceback" not in err


def test_regrade_v2_report_matches_saved_evidence():
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    rows = json.loads((root / "evidence/regrade-v2/report.json").read_text())["rows"]
    assert len(rows) == 12
    keys = [(r["source"], r["task"], r["limit"]) for r in rows]
    assert keys == sorted(keys) and len(set(keys)) == 12
    for row in rows:
        live = row["source"] == "live"
        base = root / "evidence" / ("live" if live else "")
        saved = json.loads((base / "report.json").read_text())["results"]
        verdict = next(
            r["acceptance"]["status"]
            for r in saved
            if (r["task"], r["limit"]) == (row["task"], row["limit"])
        )
        assert row["saved_verdict"] == verdict
        patch = base / f"{row['task']}-{row['limit']}.patch"
        assert row["patch_sha256"] == hashlib.sha256(patch.read_bytes()).hexdigest()
        if row["task"] == "mean":
            assert row["suite_sha256"] is None
            assert row["graded_under"] == "saved (no v2 for mean)"
            assert row["v2_verdict"] == verdict
        else:
            suite = (root / "acceptance/v2" / f"{row['task']}.json").read_bytes()
            assert row["suite_sha256"] == hashlib.sha256(suite).hexdigest()
            assert row["graded_under"] == "acceptance/v2"
            # Frozen, unchanged-result report: a fabricated or missing v2 verdict fails.
            assert row["v2_verdict"] == verdict


def test_live_rerun_evidence_matches_its_files_and_the_frozen_run():
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    new = json.loads((root / "evidence/live-rerun/report.json").read_text())
    old = json.loads((root / "evidence/live/report.json").read_text())
    assert len(new["results"]) == len(old["results"]) == 6
    for key in ("model_digest", "prompt_hash", "options", "frozen"):
        assert new[key] == old[key], key  # same model pin, prompt, options, task files
    for a, b in zip(new["results"], old["results"]):
        assert (a["task"], a["limit"]) == (b["task"], b["limit"])
        name = f"{a['task']}-{a['limit']}.patch"
        patch = (root / "evidence/live-rerun" / name).read_bytes()
        # The runner hashes the JSON-encoded patch text (agent.__main__.digest).
        encoded = json.dumps(patch.decode(), sort_keys=True).encode()
        assert a["patch_hash"] == hashlib.sha256(encoded).hexdigest(), name
        assert a["patch_hash"] == b["patch_hash"], name
        assert patch == (root / "evidence/live" / name).read_bytes(), name
        assert (a["attempts"], a["stop"], a["acceptance"]["status"]) == (
            1,
            "public_pass",
            "pass",
        ), name
        sa, sb = a["steps"][0], b["steps"][0]
        for key in ("raw_response", "edit", "generated_tokens"):
            assert sa[key] == sb[key], (name, key)
        # Only dedup moved to a new acceptance suite; clamp and mean are unchanged.
        same_suite = a["acceptance_hash"] == b["acceptance_hash"]
        assert same_suite == (a["task"] != "dedup"), name
