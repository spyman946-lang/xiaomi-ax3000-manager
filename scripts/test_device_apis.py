#!/usr/bin/env python3
"""Проверка API устройств (без изменения настроек, кроме read-only)."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ax3000.client import MiWifiClient, MiWifiError
from ax3000.config_store import load_config

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    cfg = load_config()
    c = MiWifiClient(
        cfg["host"],
        cfg["password"],
        encryption=cfg.get("encryption", "auto"),
    )
    c.login()
    print("OK login, encryption=", c.encryption)

    tests: list[tuple[str, callable]] = [
        ("misystem/devicelist", lambda: c.get("misystem/devicelist")),
        ("xqnetwork/macbind_info", lambda: c.mac_bind_info()),
        ("xqnetwork/qos_info", lambda: c.qos_info()),
        ("xqnetwork/device_statistics", lambda: None),
    ]

    mac = ""
    dl = c.get("misystem/devicelist")
    lst = dl.get("list") or []
    if lst and isinstance(lst[0], dict):
        mac = str(lst[0].get("mac", ""))
        print("sample device:", lst[0].get("name"), mac)

    for name, fn in tests:
        print(f"\n--- {name} ---")
        try:
            if name == "xqnetwork/device_statistics":
                if not mac:
                    print("skip: no device")
                    continue
                r = c.device_statistics(mac)
            else:
                r = fn()
            code = r.get("code", "?")
            keys = list(r.keys())[:12]
            print(f"code={code} keys={keys}")
        except MiWifiError as e:
            print("FAIL:", e)

    c.logout()
    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
