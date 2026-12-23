"""Fail-closed path confinement for disposable Aria QA data."""
from __future__ import annotations

import os
import stat
from pathlib import Path


def _reject_symlink_components(path: Path) -> None:
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode):
            raise ValueError(f"QA path contains a symbolic link: {current}")


def confine_qa_path(value: str | Path, label: str) -> Path:
    candidate = Path(value).expanduser()
    if os.getenv("ARIA_QA_MODE") != "1":
        return candidate

    root_value = os.getenv("ARIA_QA_ROOT")
    if not root_value or not Path(root_value).is_absolute():
        raise RuntimeError("ARIA_QA_ROOT is required for persistent paths in QA mode")
    root = Path(root_value)
    if root != root.resolve(strict=True) or not root.is_dir():
        raise RuntimeError("ARIA_QA_ROOT must be an existing normalized directory")
    _reject_symlink_components(root)

    if not candidate.is_absolute():
        candidate = root / candidate
    _reject_symlink_components(candidate)
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError(f"{label} must remain inside the current QA run directory") from error
    _reject_symlink_components(resolved)
    return resolved
