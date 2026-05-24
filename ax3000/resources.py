"""Пути к ресурсам (иконки) в разработке и в собранном .exe."""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def asset_path(name: str) -> Path | None:
    """Иконка/картинка из папки assets."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / name)
    candidates.append(project_root() / "assets" / name)
    for path in candidates:
        if path.is_file():
            return path
    return None
