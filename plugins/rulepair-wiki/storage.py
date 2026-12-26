"""Owner-only project stores, outside the code being documented."""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import stat
import tempfile
import time
from pathlib import Path

from history import digest


def private(path, create=True):
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise RuntimeError("Expected a private directory owned by this account (0700).")
    return path


def directory(root, create=True):
    root = root.expanduser().resolve(strict=True)
    parent = Path(
        os.environ.get("RULEPAIR_HOME", Path.home() / ".rulepair-wiki")
    ).expanduser()
    if (
        not parent.is_absolute()
        or not root.is_dir()
        or root in (Path("/"), Path.home())
    ):
        raise RuntimeError(
            "Select a project root, not the home directory or filesystem root."
        )
    path = parent / digest(str(root))
    if not create and not path.exists():
        return None
    if parent.resolve().is_relative_to(root) or parent.resolve().is_relative_to(
        Path(__file__).resolve().parent
    ):
        raise RuntimeError(
            "Keep the private data directory outside the project and plugin."
        )
    private(parent, create)
    return private(path, create)


def read(file, default=None):
    if not file.exists():
        return default
    st = file.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise RuntimeError("Unexpected private file permissions.")
    return json.loads(file.read_bytes())


def save(file, obj):
    private(file.parent)
    data = (
        obj
        if isinstance(obj, str)
        else json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf8", dir=file.parent, delete=False
        ) as stream:
            tmp = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, file)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


@contextlib.contextmanager
def lock(p, wait=False):
    fd = os.open(p / "editor.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield
    finally:
        os.close(fd)


def load(p):
    return read(p / "state.json", dict(schema=1, seen={}, notes=[], threads={}))


def active(p):
    return read(p / "enabled.json", {})


def now():
    return int(time.time() * 1000)


def metric(p, kind, **counts):
    # Aggregate troubleshooting trail. Never log prompt text, output or absolute paths.
    fd = os.open(
        p / "activity.jsonl",
        os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW,
        0o600,
    )
    try:
        os.write(fd, (json.dumps(dict(at=now(), kind=kind, **counts)) + "\n").encode())
    finally:
        os.close(fd)
