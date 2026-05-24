"""Сохранение настроек подключения (рядом с .exe в переносной версии)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def app_dir() -> Path:
    """Папка программы: рядом с exe (переносная) или корень проекта (разработка)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


CONFIG_FILE = app_dir() / "config.json"
EXAMPLE_FILE = app_dir() / "config.example.json"


def load_config() -> dict[str, Any]:
    path = CONFIG_FILE if CONFIG_FILE.is_file() else EXAMPLE_FILE
    if not path.is_file():
        return {
            "host": "http://192.168.100.1",
            "password": "",
            "encryption": "auto",
            "key": None,
            "device_id": None,
            "auto_refresh_sec": 15,
        }
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("host", "http://192.168.100.1")
    data.setdefault("encryption", "auto")
    data.setdefault("auto_refresh_sec", 15)
    data.setdefault("favorites", [])
    return data


def save_config(data: dict[str, Any]) -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def patch_config(updates: dict[str, Any]) -> dict[str, Any]:
    """Обновить часть настроек, не затирая остальные (например избранное)."""
    data = load_config()
    data.update(updates)
    save_config(data)
    return data
