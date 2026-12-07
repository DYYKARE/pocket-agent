"""Safety helpers: keep the agent inside its folder."""

from __future__ import annotations

from pathlib import Path


def is_inside(root: Path, path: Path) -> bool:
    """True if `path` (after resolving '..' and symlinks) is inside `root`."""
    root = Path(root).resolve()
    try:
        Path(path).resolve().relative_to(root)
        return True
    except ValueError:
        return False
