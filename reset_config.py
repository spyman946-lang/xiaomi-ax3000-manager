#!/usr/bin/env python3
"""Сброс config.json: пароль, избранное и прочие настройки по умолчанию."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "host": "http://192.168.100.1",
    "password": "",
    "encryption": "auto",
    "key": None,
    "device_id": None,
    "auto_refresh_sec": 15,
    "favorites": [],
}


def config_paths(root: Path) -> list[Path]:
    paths = [root / "config.json"]
    portable = root / "dist" / "XiaomiAX3000" / "config.json"
    if portable.parent.is_dir():
        paths.append(portable)
    return paths


def reset_config(root: Path | None = None) -> list[Path]:
    root = root or Path(__file__).resolve().parent
    written: list[Path] = []
    text = json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + "\n"
    for path in config_paths(root):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Сброс настроек Xiaomi AX3000 Manager")
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="без подтверждения (для вызова из .bat)",
    )
    args = parser.parse_args()

    if not args.yes:
        print("Будут сброшены все локальные настройки:")
        print("  • адрес роутера (останется http://192.168.100.1)")
        print("  • пароль администратора")
        print("  • алгоритм хеширования")
        print("  • избранные устройства")
        print("  • интервал автообновления")
        print()
        answer = input("Продолжить? (Y/N): ").strip().lower()
        if answer not in ("y", "д", "yes", "да"):
            print("Отменено.")
            return 1

    paths = reset_config()
    for p in paths:
        print(f"OK: {p}")
    print("\nГотово. При следующем запуске введите пароль роутера заново.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
