"""Избранные устройства (сохраняются в config.json)."""

from __future__ import annotations

from typing import Any

from .config_store import load_config, save_config


def norm_mac(mac: str) -> str:
    return mac.strip().upper().replace("-", ":")


def load_favorites() -> list[dict[str, Any]]:
    items = load_config().get("favorites", [])
    if not isinstance(items, list):
        return []
    result: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, dict) and item.get("mac"):
            result.append(
                {
                    "mac": norm_mac(str(item["mac"])),
                    "alias": str(item.get("alias", "")).strip(),
                }
            )
    return result


def save_favorites(items: list[dict[str, Any]]) -> None:
    cfg = load_config()
    cfg["favorites"] = items
    save_config(cfg)


def add_favorite(mac: str, alias: str = "", device_name: str = "") -> bool:
    """Добавить в избранное. False если уже есть."""
    mac_n = norm_mac(mac)
    items = load_favorites()
    if any(norm_mac(x["mac"]) == mac_n for x in items):
        return False
    label = alias.strip() or device_name.strip() or mac_n
    items.append({"mac": mac_n, "alias": label})
    save_favorites(items)
    return True


def remove_favorite(mac: str) -> None:
    mac_n = norm_mac(mac)
    items = [x for x in load_favorites() if norm_mac(x["mac"]) != mac_n]
    save_favorites(items)


def set_favorite_alias(mac: str, alias: str) -> None:
    mac_n = norm_mac(mac)
    items = load_favorites()
    for item in items:
        if norm_mac(item["mac"]) == mac_n:
            item["alias"] = alias.strip()
    save_favorites(items)


def merge_with_devices(
    favorites: list[dict[str, Any]],
    devices_by_mac: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Объединить избранное с актуальными данными роутера."""
    merged: list[dict[str, Any]] = []
    for fav in favorites:
        mac = norm_mac(fav["mac"])
        live = devices_by_mac.get(mac, {})
        name = live.get("name", live.get("devname", "—"))
        ip = live.get("ipaddr", live.get("ip", "—"))
        if isinstance(ip, list) and ip:
            ip = ip[0].get("ip", "—") if isinstance(ip[0], dict) else "—"
        stats = live.get("statistics") if isinstance(live.get("statistics"), dict) else {}
        merged.append(
            {
                "mac": mac,
                "alias": fav.get("alias") or name,
                "name": name,
                "ip": ip,
                "online": live.get("online", live.get("isonline")),
                "upspeed": live.get("upspeed", stats.get("upspeed", 0)),
                "downspeed": live.get("downspeed", stats.get("downspeed", 0)),
                "wan_allowed": live.get("wan_allowed", True),
                "wifi_allowed": live.get("wifi_allowed", True),
                "in_network": bool(live),
            }
        )
    return merged
