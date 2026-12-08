"""Durable filesystem primitives for local storage."""
import os
from pathlib import Path


def fsync_directory(path: Path) -> None:
    """Persist directory-entry changes on POSIX filesystems."""
    if os.name == "nt":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    fd = os.open(path, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def ensure_directory(path: Path, mode: int = 0o700) -> Path:
    """Create missing directory components and persist each parent entry."""
    path = Path(path)
    missing = []
    current = path
    while not current.exists():
        missing.append(current)
        if current.parent == current:
            break
        current = current.parent

    for directory in reversed(missing):
        try:
            directory.mkdir(mode=mode)
        except FileExistsError:
            if not directory.is_dir():
                raise NotADirectoryError(str(directory))
        fsync_directory(directory.parent)

    if not path.is_dir():
        raise NotADirectoryError(str(path))
    if os.name != "nt":
        path.chmod(mode)
        fsync_directory(path)
    return path
