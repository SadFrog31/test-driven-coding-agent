import difflib
import os
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 16384


def read_fixed(directory, name):
    """Callers supply fixed, single-component names. Never follow links."""
    if any(part in ("", ".", "..") or "/" in part for part in (*directory, name)):
        raise ValueError("invalid path")
    fd = os.open(ROOT, os.O_DIRECTORY)
    try:
        for part in directory:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        with os.fdopen(
            os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), "rb"
        ) as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("expected private regular file")
            data = file.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError("file too large")
            return data.decode()
    finally:
        os.close(fd)


class Workspace:
    def __init__(self, task):
        self.task = task
        self.original = self.source = read_fixed(("tasks", task), "solution.py")
        self.tests = read_fixed(("tasks", task), "test_public.py")

    def read(self, path):
        if path == "solution.py":
            return self.source
        if path == "test_public.py":
            return self.tests
        raise ValueError("unauthorized read")

    def patch(self, edit):
        if (
            not isinstance(edit, dict)
            or set(edit) != {"path", "old", "new"}
            or not all(isinstance(s, str) for s in edit.values())
        ):
            raise ValueError("expected path, old and new strings")
        old, new = edit["old"], edit["new"]
        if (
            edit["path"] != "solution.py"
            or not old
            or old == new
            or self.source.count(old) != 1
        ):
            raise ValueError("require one unique replacement in solution.py")
        candidate = self.source.replace(old, new, 1)
        if (
            len(candidate.encode()) > LIMIT
            or not candidate.endswith("\n")
            or "\0" in candidate
            or "\r" in candidate
        ):
            raise ValueError("invalid source")
        self.source = candidate

    def diff(self):
        path = f"tasks/{self.task}/solution.py"
        return "".join(
            difflib.unified_diff(
                self.original.splitlines(True),
                self.source.splitlines(True),
                "a/" + path,
                "b/" + path,
            )
        )
