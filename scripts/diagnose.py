#!/usr/bin/env python3
"""Пошаговая диагностика подключения (без вывода пароля)."""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ax3000.client import MiWifiClient, MiWifiError
from ax3000.config_store import load_config


def step(name: str, fn) -> bool:
    print(f"\n--- {name} ---")
    try:
        result = fn()
        if isinstance(result, dict):
            code = result.get("code", "ok")
            keys = list(result.keys())[:8]
            print(f"OK  code={code}  keys={keys}")
        else:
            print(f"OK  {result!r}")
        return True
    except MiWifiError as e:
        print(f"FAIL  {e}")
        return False
    except Exception as e:
        print(f"ERROR {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


def main() -> None:
    cfg = load_config()
    host = cfg.get("host", "http://192.168.100.1")
    password = cfg.get("password", "")
    enc = cfg.get("encryption", "auto")

    print(f"Host: {host}")
    print(f"Encryption setting: {enc}")
    print(f"Password length: {len(password)} chars")

    c = MiWifiClient(host, password, encryption=enc)

    step("detect_encryption", c.detect_encryption)

    def do_login():
        return c.login()

    if not step("login", do_login):
        print("\n>>> Ошибка на этапе ВХОДА. Дальнейшие шаги пропущены.")
        return

    print(f"Token prefix: {(c.token or '')[:12]}...")
    print(f"Encryption used: {c.encryption}")

    endpoints = [
        ("xqsystem/init_info", lambda: c.get("xqsystem/init_info")),
        ("misystem/status", lambda: c.get("misystem/status")),
        ("misystem/newstatus", lambda: c.get("misystem/newstatus")),
        ("misystem/devicelist", lambda: c.get("misystem/devicelist")),
        ("xqnetwork/wan_info", lambda: c.get("xqnetwork/wan_info")),
        ("xqnetwork/lan_info", lambda: c.get("xqnetwork/lan_info")),
        ("xqnetwork/mode", lambda: c.get("xqnetwork/mode")),
        ("xqnetwork/wifi_detail_all", lambda: c.get("xqnetwork/wifi_detail_all")),
        ("xqnetwork/portforward", lambda: c.get("xqnetwork/portforward", {"ftype": "1"})),
        ("misystem/led", lambda: c.get("misystem/led")),
        ("xqnetwork/qos_info", lambda: c.get("xqnetwork/qos_info")),
    ]

    failed = []
    for name, fn in endpoints:
        if not step(name, fn):
            failed.append(name)

    print("\n--- fetch_dashboard ---")
    try:
        dash = c.fetch_dashboard()
        print("OK  keys:", list(dash.keys()))
        print("  encryption_used:", dash.get("encryption_used"))
    except MiWifiError as e:
        print(f"FAIL  {e}")

    if failed:
        print(f"\n>>> Первые сбои API: {', '.join(failed)}")
    else:
        print("\n>>> Все проверенные запросы прошли успешно.")

    try:
        c.logout()
    except Exception:
        pass


if __name__ == "__main__":
    main()
