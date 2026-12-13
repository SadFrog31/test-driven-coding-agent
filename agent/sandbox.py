"""Docker is the only executor. Task strings are data on the host."""

import json
import os
import re
import selectors
import subprocess
import tempfile
import time
import uuid

DOCKER = [
    "docker",
    "--config=/var/empty/tdca",
    "--host=unix:///var/run/docker.sock",
]


def command(name, image):
    return [
        *DOCKER,
        "run",
        "--rm",
        "-i",
        "--name",
        name,
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--memory=256m",
        "--memory-swap=256m",
        "--pids-limit=32",
        "--cpus=1",
        "--ulimit=nofile=128:128",
        "--log-driver=none",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        image,
    ]


def collect(process, deadline):
    output = bytearray()
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            left = deadline - time.monotonic()
            if left <= 0 or not selector.select(left):
                raise TimeoutError
            chunk = os.read(process.stdout.fileno(), 8192)
            if not chunk:
                break
            output.extend(chunk)
            if len(output) > 65536:
                raise OverflowError
    return process.wait(timeout=max(0, deadline - time.monotonic())), output.decode(
        errors="replace"
    )


def matches(actual, expected):
    """Match nested JSON results without treating booleans as numbers."""
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(matches(a, e) for a, e in zip(actual, expected, strict=True))
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(matches(actual[k], v) for k, v in expected.items())
        )
    if type(expected) is float:
        return type(actual) in (int, float) and actual == expected
    return type(actual) is type(expected) and actual == expected


def execute(image, seconds, source, tests, *, hidden=False):
    started = time.monotonic()
    name = "tdca-" + uuid.uuid4().hex
    if hidden:
        suite = json.loads(tests)
        expected = suite["expected"]
        tests = {"function": suite["function"], "inputs": suite["inputs"]}
        if not tests["inputs"] or len(tests["inputs"]) != len(expected):
            raise ValueError("invalid acceptance suite")
    with tempfile.TemporaryFile() as payload:
        payload.write(json.dumps([source, tests]).encode())
        payload.seek(0)
        with subprocess.Popen(
            command(name, image),
            stdin=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        ) as process:
            try:
                code, log = collect(process, started + seconds)
                status = {
                    0: "pass",
                    1: "fail",
                    2: "collection_error",
                    5: "no_tests",
                    137: "killed",
                }.get(code, "runner_error")
                if hidden and code == 0:
                    try:
                        if not matches(json.loads(log), expected):
                            status = "fail"
                    except (ValueError, RecursionError):
                        status = "fail"
                elif code == 0 and not re.search(
                    r"(?m)^=+ [1-9]\d* passed in [\d.]+s =+\s*\Z", log
                ):
                    status = "invalid_summary"
            except (TimeoutError, subprocess.TimeoutExpired, OverflowError) as error:
                status = (
                    "output_limit" if isinstance(error, OverflowError) else "timeout"
                )
                code, log = None, ""
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                    subprocess.run(
                        [*DOCKER, "rm", "-f", name], capture_output=True, timeout=10
                    )
    result = dict(
        status=status, exit=code, seconds=round(time.monotonic() - started, 3)
    )
    if not hidden:
        result["log"] = log
    return result
