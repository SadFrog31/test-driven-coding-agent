import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "/opt/packages")
import pytest  # noqa: E402

os.chdir("/tmp")
source, tests = json.load(sys.stdin)
Path("solution.py").write_text(source)
Path("test_case.py").write_text(tests)
sys.path.insert(0, "/tmp")
sys.exit(pytest.main(["-p", "no:cacheprovider", "-v", "--tb=short", "test_case.py"]))
