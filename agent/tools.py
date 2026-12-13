import difflib
import io
import os
import stat
import subprocess
import tempfile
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
        for text in (self.source, self.tests):
            if not text.endswith("\n") or "\r" in text or "\0" in text:
                raise ValueError("expected LF-terminated text")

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
            or old not in self.source
            or self.source.find(old) != self.source.rfind(old)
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
                io.StringIO(self.original).readlines(),
                io.StringIO(self.source).readlines(),
                "a/" + path,
                "b/" + path,
            )
        )

    def replay(self, patch):
        """Apply only the exact generated diff to a private copy of the baseline."""
        if not patch or patch != self.diff().encode():
            raise ValueError("missing or changed patch")
        with tempfile.TemporaryDirectory() as root:
            target = Path(root, "tasks", self.task, "solution.py")
            target.parent.mkdir(parents=True)
            target.write_bytes(self.original.encode())
            subprocess.run(
                ["git", "apply", "--whitespace=nowarn", "-"],
                cwd=root,
                env={
                    "PATH": os.environ["PATH"],
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": "/dev/null",
                    "GIT_CEILING_DIRECTORIES": str(Path(root).parent),
                },
                input=patch,
                check=True,
                capture_output=True,
                timeout=5,
            )
            source = target.read_bytes()
            if source != self.source.encode():
                raise ValueError("replay mismatch")
            return source.decode()


class Artifacts:
    """Pin output directories and never reopen existing files for writing."""

    def __init__(self):
        import uuid

        name = uuid.uuid4().hex
        root = ROOT / "runs"
        root.mkdir(exist_ok=True)
        flags = os.O_DIRECTORY | os.O_NOFOLLOW
        parent = os.open(root, flags)
        try:
            os.mkdir(name, 0o700, dir_fd=parent)
            self.fd = os.open(name, flags, dir_fd=parent)
        finally:
            os.close(parent)
        self.path = root / name

    def write(self, name, data):
        if "/" in name or name in ("", ".", ".."):
            raise ValueError("invalid artifact path")
        fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=self.fd,
        )
        with os.fdopen(fd, "wb") as file:
            file.write(data.encode())

    def patch_bytes(self, name):
        if "/" in name:
            raise ValueError("invalid patch path")
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.fd)
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("invalid patch file")
            return file.read(5 * LIMIT)

    def close(self):
        os.close(self.fd)
