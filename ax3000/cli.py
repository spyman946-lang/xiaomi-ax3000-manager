"""Командная строка для локального управления Xiaomi AX3000."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .client import MiWifiClient, MiWifiError

CONFIG_NAME = "config.json"
MODE_NAMES = {
    0: "маршрутизатор",
    1: "ретранслятор (repeater)",
    2: "точка доступа",
    3: "Mesh",
}


def _config_path() -> Path:
    return Path(__file__).resolve().parent.parent / CONFIG_NAME


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = path or _config_path()
    if not cfg_path.is_file():
        example = cfg_path.parent / "config.example.json"
        raise MiWifiError(
            f"Нет файла {cfg_path}. Скопируйте {example} в {cfg_path} "
            "и укажите пароль администратора роутера."
        )
    with cfg_path.open(encoding="utf-8") as f:
        return json.load(f)


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _fmt_bytes(n: int | float | None) -> str:
    if n is None:
        return "—"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def cmd_status(client: MiWifiClient, _: argparse.Namespace) -> None:
    info = client.init_info()
    st = client.status()
    mode = client.network_mode()

    hardware = info.get("hardware", info.get("model", "?"))
    rom = info.get("romversion", info.get("version", "?"))
    mode_id = int(mode.get("mode", 0))
    mode_name = MODE_NAMES.get(mode_id, f"режим {mode_id}")

    print(f"Модель:     {hardware}")
    print(f"Прошивка:   {rom}")
    print(f"Режим:      {mode_name}")
    print(f"Время работы: {st.get('uptime', '—')} с")
    print(f"Память:     {st.get('mem', '—')}%")
    print(f"CPU:        {st.get('cpu', '—')}%")
    if "temperature" in st:
        print(f"Температура: {st.get('temperature')}°C")
    print(f"Устройств:  {st.get('count', st.get('devicenum', '—'))}")


def cmd_devices(client: MiWifiClient, args: argparse.Namespace) -> None:
    data = client.device_list()
    devices = data.get("list", data.get("devices", []))
    if args.json:
        _print_json(data)
        return
    if not devices:
        print("Подключённых устройств не найдено.")
        return
    print(f"{'IP':<16} {'MAC':<18} {'Имя':<20} {'Отдача':>10} {'Загрузка':>10}  Статус")
    print("-" * 78)
    for d in devices:
        ip = d.get("ipaddr", d.get("ip", "—"))
        if isinstance(ip, list) and ip:
            ip = ip[0].get("ip", "—") if isinstance(ip[0], dict) else "—"
        mac = d.get("mac", d.get("macaddr", "—"))
        name = d.get("name", d.get("hostname", "—"))[:24]
        stats = d.get("statistics") if isinstance(d.get("statistics"), dict) else {}
        up = d.get("upspeed", stats.get("upspeed", 0))
        down = d.get("downspeed", stats.get("downspeed", 0))
        online = "online" if d.get("online", d.get("isonline")) else "offline"
        print(f"{str(ip):<16} {mac:<18} {name:<20} ↑{up} ↓{down} {online}")


def cmd_wifi(client: MiWifiClient, args: argparse.Namespace) -> None:
    data = client.wifi_detail_all()
    if args.json:
        _print_json(data)
        return
    for info in data.get("info", []):
        band = "2.4 GHz" if info.get("band") == 1 else "5 GHz"
        enabled = "вкл" if info.get("status") else "выкл"
        ssid = info.get("ssid", "—")
        channel = info.get("channel", "—")
        print(f"{band}: SSID={ssid!r}, канал={channel}, {enabled}")


def cmd_wan(client: MiWifiClient, args: argparse.Namespace) -> None:
    wan = client.wan_info()
    lan = client.lan_info()
    if args.json:
        _print_json({"wan": wan, "lan": lan})
        return
    print("WAN:")
    print(f"  IP:      {wan.get('ipaddr', wan.get('ip', '—'))}")
    print(f"  Шлюз:    {wan.get('gateway', '—')}")
    print(f"  DNS:     {wan.get('dns', wan.get('dnsserver', '—'))}")
    print(f"  Статус:  {wan.get('status', wan.get('code', '—'))}")
    print("LAN:")
    print(f"  IP:      {lan.get('ipaddr', lan.get('ip', '—'))}")
    print(f"  Маска:   {lan.get('mask', lan.get('netmask', '—'))}")


def cmd_ports(client: MiWifiClient, args: argparse.Namespace) -> None:
    if args.action == "list":
        data = client.port_forward_list()
        if args.json:
            _print_json(data)
            return
        rules = data.get("list", [])
        if not rules:
            print("Правил проброса портов нет.")
            return
        for r in rules:
            print(
                f"{r.get('name', '—')}: "
                f"WAN:{r.get('srcport')} -> {r.get('destip')}:{r.get('destport')} "
                f"(proto={r.get('proto', 1)})"
            )
        return

    if args.action == "add":
        client.port_forward_add(
            args.name,
            args.proto,
            args.src_port,
            args.dest_ip,
            args.dest_port,
        )
        client.port_forward_apply()
        print("Правило добавлено и применено.")
        return

    if args.action == "del":
        client.port_forward_delete(args.port, args.proto)
        client.port_forward_apply()
        print("Правило удалено.")


def cmd_reboot(client: MiWifiClient, args: argparse.Namespace) -> None:
    if not args.yes:
        answer = input("Перезагрузить роутер? [y/N]: ").strip().lower()
        if answer not in ("y", "yes", "д", "да"):
            print("Отменено.")
            return
    client.reboot()
    print("Команда перезагрузки отправлена.")


def cmd_led(client: MiWifiClient, args: argparse.Namespace) -> None:
    client.set_led(args.state == "on")
    print(f"Индикатор: {'включён' if args.state == 'on' else 'выключен'}.")


def cmd_raw(client: MiWifiClient, args: argparse.Namespace) -> None:
    params = {}
    if args.params:
        params = json.loads(args.params)
    _print_json(client.raw(args.path, params or None))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Локальное управление Xiaomi Router AX3000 (MiWiFi API)",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        help=f"Путь к config.json (по умолчанию {_config_path()})",
    )
    parser.add_argument("--host", help="URL роутера, например http://192.168.100.1")
    parser.add_argument("--password", "-p", help="Пароль администратора")
    parser.add_argument(
        "--encryption",
        choices=("auto", "sha1", "sha256"),
        help="Алгоритм хеша пароля (auto — определить по роутеру)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Состояние роутера").set_defaults(func=cmd_status)
    sub.add_parser("devices", help="Список устройств в сети").set_defaults(
        func=cmd_devices
    )

    p_wifi = sub.add_parser("wifi", help="Параметры Wi-Fi")
    p_wifi.add_argument("--json", action="store_true")
    p_wifi.set_defaults(func=cmd_wifi)

    p_wan = sub.add_parser("wan", help="WAN и LAN")
    p_wan.add_argument("--json", action="store_true")
    p_wan.set_defaults(func=cmd_wan)

    p_ports = sub.add_parser("ports", help="Проброс портов")
    p_ports.add_argument("--json", action="store_true")
    ports_sub = p_ports.add_subparsers(dest="action", required=True)

    ports_sub.add_parser("list", help="Список правил")
    p_add = ports_sub.add_parser("add", help="Добавить правило")
    p_add.add_argument("name")
    p_add.add_argument("src_port", type=int)
    p_add.add_argument("dest_ip")
    p_add.add_argument("dest_port", type=int)
    p_add.add_argument("--proto", type=int, default=1, help="1=TCP, 2=UDP")
    p_del = ports_sub.add_parser("del", help="Удалить правило")
    p_del.add_argument("port", type=int, help="Внешний порт правила")
    p_del.add_argument("--proto", type=int, default=1)
    p_ports.set_defaults(func=cmd_ports)

    p_reboot = sub.add_parser("reboot", help="Перезагрузка")
    p_reboot.add_argument("-y", "--yes", action="store_true")
    p_reboot.set_defaults(func=cmd_reboot)

    p_led = sub.add_parser("led", help="Индикатор на корпусе")
    p_led.add_argument("state", choices=("on", "off"))
    p_led.set_defaults(func=cmd_led)

    p_raw = sub.add_parser("raw", help="Произвольный API-запрос (GET)")
    p_raw.add_argument("path", help="Например misystem/newstatus")
    p_raw.add_argument("--params", help='JSON-параметры, напр. {"wifiIndex":1}')
    p_raw.set_defaults(func=cmd_raw)

    p_dev = sub.choices["devices"]
    p_dev.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except MiWifiError as exc:
        print(exc, file=sys.stderr)
        return 1

    host = args.host or cfg.get("host", "http://192.168.100.1")
    password = args.password or cfg.get("password") or os.environ.get("MIWIFI_PASSWORD")
    if not password:
        print(
            "Укажите пароль в config.json, --password или переменной MIWIFI_PASSWORD.",
            file=sys.stderr,
        )
        return 1

    client = MiWifiClient(
        host=host,
        password=password,
        encryption=args.encryption or cfg.get("encryption", "auto"),
        key=cfg.get("key"),
        device_id=cfg.get("device_id"),
    )

    try:
        client.login()
        args.func(client, args)
        return 0
    except MiWifiError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    finally:
        client.logout()


if __name__ == "__main__":
    raise SystemExit(main())
