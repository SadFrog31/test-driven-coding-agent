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
        return dict(response="{}", eval_count=2, prompt_eval_count=50)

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
