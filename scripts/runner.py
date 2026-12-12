import json
import os
import sys
from pathlib import Path

os.chdir("/tmp")
source, suite = json.load(sys.stdin)
Path("solution.py").write_text(source)
sys.path.insert(0, "/tmp")

if isinstance(suite, dict):
    import solution

    function = getattr(solution, suite["function"])
    print(json.dumps([function(*args) for args in suite["inputs"]], allow_nan=False))
else:
    sys.path.insert(0, "/opt/packages")
    import pytest

    Path("test_case.py").write_text(suite)
    sys.exit(
        pytest.main(
            [
                "-c",
                "/dev/null",
                "--noconftest",
                "--disable-plugin-autoload",
                "-p",
                "no:cacheprovider",
                "-s",
                "-v",
                "--tb=short",
                "test_case.py",
            ]
        )
    )
