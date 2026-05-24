"""Клиент локального API Xiaomi MiWiFi (LuCI) для AX3000."""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import time
import uuid
from typing import Any
from urllib.parse import urlencode

import requests

DEFAULT_KEY = "a2ffa5c9be07488bbb04a3a47d3c5f6a"
DEFAULT_TIMEOUT = 15
# На части прошивок Xiaomi успешное edit_device возвращает code=1591, а не 0.
API_OK_CODES = frozenset({0, 1591, 1592, 1593})


class MiWifiError(Exception):
    """Ошибка работы с роутером."""


class MiWifiClient:
    """Управление роутером через веб-API MiWiFi (без облака)."""

    def __init__(
        self,
        host: str = "http://192.168.100.1",
        password: str = "",
        *,
        encryption: str = "sha1",
        key: str | None = None,
        device_id: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.host = host.rstrip("/")
        self.password = password
        self.encryption = encryption.lower()
        self.key = key
        self.device_id = device_id
        self.timeout = timeout
        self.token: str | None = None
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0) XiaomiAX3000-Manager/1.1",
                "Accept": "application/json, text/plain, */*",
                "Referer": f"{self.host}/cgi-bin/luci/web",
            }
        )

    # --- auth ---

    def detect_encryption(self) -> str:
        """Определить sha1/sha256 по init_info (AX3000 V2 = sha256)."""
        try:
            resp = self._session.get(
                f"{self.host}/cgi-bin/luci/api/xqsystem/init_info",
                timeout=self.timeout,
            )
            data = resp.json()
        except (requests.RequestException, json.JSONDecodeError):
            return "sha1"
        if data.get("newEncryptMode") in (1, "1") or data.get("encryptmode") in (
            1,
            "1",
        ):
            return "sha256"
        return "sha1"

    def _hash(self, value: str) -> str:
        if self.encryption == "sha256":
            return hashlib.sha256(value.encode()).hexdigest()
        return hashlib.sha1(value.encode()).hexdigest()

    @staticmethod
    def _mac_nonce() -> str:
        node = f"{uuid.getnode():012x}"
        return ":".join(node[i : i + 2] for i in range(0, 12, 2))

    def _fetch_web_params(self) -> None:
        url = f"{self.host}/cgi-bin/luci/web"
        try:
            html = self._session.get(url, timeout=self.timeout).text
        except requests.RequestException as exc:
            raise MiWifiError(
                f"Не удалось открыть {url}. Проверьте IP и что ПК в сети роутера."
            ) from exc

        if not self.key:
            match = re.search(r"key:\s*['\"]([^'\"]+)['\"]", html)
            if match:
                self.key = match.group(1)

        if not self.device_id:
            match = re.search(r"var\s+deviceId\s*=\s*['\"]([^'\"]+)['\"]", html)
            if match:
                self.device_id = match.group(1)

        if not self.key:
            self.key = DEFAULT_KEY

        if not self.device_id:
            self.device_id = self._mac_nonce()

    def _make_nonce(self) -> str:
        ts = math.floor(time.time())
        rnd = math.floor(random.randint(1, 10000))
        return f"0_{self.device_id}_{ts}_{rnd}"

    def _password_hash(self, nonce: str) -> str:
        inner = self._hash(self.password + self.key)
        return self._hash(nonce + inner)

    def _login_once(self) -> dict[str, Any]:
        nonce = self._make_nonce()
        url = f"{self.host}/cgi-bin/luci/api/xqsystem/login"
        data = {
            "username": "admin",
            "password": self._password_hash(nonce),
            "logtype": "2",
            "nonce": nonce,
        }
        try:
            resp = self._session.post(url, data=data, timeout=self.timeout)
            body = self._json_or_raise(resp, "xqsystem/login")
        except requests.RequestException as exc:
            raise MiWifiError(
                "Ошибка входа: роутер недоступен. Проверьте IP и сеть."
            ) from exc

        if resp.status_code != 200 or "token" not in body:
            code = body.get("code", "?")
            raise MiWifiError(
                f"Вход не выполнен (HTTP {resp.status_code}, code={code}, "
                f"алгоритм {self.encryption}). Проверьте пароль."
            )

        self.token = body["token"]
        return body

    def login(self, *, try_both_encryption: bool = True) -> dict[str, Any]:
        self._fetch_web_params()

        if self.encryption in ("auto", ""):
            modes = [self.detect_encryption()]
            if try_both_encryption:
                alt = "sha1" if modes[0] == "sha256" else "sha256"
                if alt not in modes:
                    modes.append(alt)
        else:
            modes = [self.encryption]
            if try_both_encryption:
                alt = "sha1" if self.encryption == "sha256" else "sha256"
                modes.append(alt)

        last_err: MiWifiError | None = None
        for mode in modes:
            self.encryption = mode
            try:
                return self._login_once()
            except MiWifiError as exc:
                last_err = exc
                if "code=401" not in str(exc) and "not auth" not in str(exc).lower():
                    raise

        assert last_err is not None
        raise MiWifiError(
            f"{last_err} Попробованы алгоритмы: {', '.join(modes)}."
        ) from last_err

    def logout(self) -> None:
        if not self.token:
            return
        url = f"{self.host}/cgi-bin/luci/;stok={self.token}/web/logout"
        try:
            self._session.get(url, timeout=self.timeout)
        except requests.RequestException:
            pass
        finally:
            self.token = None

    def _api_url(self, path: str) -> str:
        if not self.token:
            raise MiWifiError("Сначала выполните вход (login).")
        path = path.lstrip("/")
        return f"{self.host}/cgi-bin/luci/;stok={self.token}/api/{path}"

    @staticmethod
    def _json_or_raise(resp: requests.Response, path: str) -> dict[str, Any]:
        text = (resp.text or "").strip()
        if not text:
            raise MiWifiError(
                f"Пустой ответ от {path} (HTTP {resp.status_code})."
            )
        if text[0] not in "{[":
            snippet = text[:160].replace("\n", " ")
            raise MiWifiError(
                f"Ответ {path} не JSON (HTTP {resp.status_code}): {snippet}"
            )
        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            raise MiWifiError(f"Не удалось разобрать JSON от {path}.") from exc
        if not isinstance(data, dict):
            return {"code": 0, "data": data}
        return data

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        url = self._api_url(path)
        fn = self._session.get if method == "GET" else self._session.post
        try:
            resp = fn(url, timeout=self.timeout, **kwargs)
            data = self._json_or_raise(resp, path)
        except requests.RequestException as exc:
            raise MiWifiError(
                f"Сеть: запрос {path.split('?')[0]} не выполнен ({exc})."
            ) from exc

        if data.get("code") == 401:
            self.login(try_both_encryption=False)
            return self._request(method, path, **kwargs)

        code = data.get("code", 0)
        if code not in API_OK_CODES and code is not None:
            msg = data.get("msg") or data.get("message") or "неизвестная ошибка"
            raise MiWifiError(f"API {path.split('?')[0]}: code={code} — {msg}")

        return data

    def safe_get(
        self, path: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            return self.get(path, params)
        except MiWifiError:
            return {}

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if params:
            path = f"{path}?{urlencode(params, doseq=True)}"
        return self._request("GET", path)

    def post(self, path: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request("POST", path, data=data or {})

    # --- high-level API ---

    def init_info(self) -> dict[str, Any]:
        return self.get("xqsystem/init_info")

    def status(self) -> dict[str, Any]:
        try:
            return self.get("misystem/status")
        except MiWifiError:
            return self.get("misystem/newstatus")

    def new_status(self) -> dict[str, Any]:
        return self.get("misystem/newstatus")

    @staticmethod
    def _norm_mac(mac: str) -> str:
        return (mac or "").strip().lower()

    @staticmethod
    def _pick_speed(*values: Any) -> Any:
        for v in values:
            if v is None or v == "":
                continue
            try:
                if float(v) >= 0:
                    return v
            except (TypeError, ValueError):
                continue
        return 0

    @staticmethod
    def _max_speed(*values: Any) -> float:
        best = 0.0
        for v in values:
            if v is None or v == "":
                continue
            try:
                best = max(best, float(v))
            except (TypeError, ValueError):
                continue
        return best

    @classmethod
    def extract_wan_speeds(
        cls,
        status: dict[str, Any] | None,
        wan_info: dict[str, Any] | None = None,
        devices: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Текущая скорость WAN (как на главном экране Mi WiFi)."""
        wan: dict[str, Any] = {}
        if status and isinstance(status.get("wan"), dict):
            wan = status["wan"]
        elif wan_info and isinstance(wan_info, dict):
            wan = wan_info

        down = cls._pick_speed(
            wan.get("downspeed"),
            wan.get("download_speed"),
            (wan_info or {}).get("downspeed"),
            (wan_info or {}).get("download_speed"),
        )
        up = cls._pick_speed(
            wan.get("upspeed"),
            wan.get("upload_speed"),
            (wan_info or {}).get("upspeed"),
            (wan_info or {}).get("upload_speed"),
        )
        max_down = cls._max_speed(
            wan.get("maxdownloadspeed"),
            (wan_info or {}).get("maxdownloadspeed"),
        )
        max_up = cls._max_speed(
            wan.get("maxuploadspeed"),
            (wan_info or {}).get("maxuploadspeed"),
        )

        if float(down) == 0 and float(up) == 0 and devices:
            total_down = total_up = 0.0
            devs = devices.get("list", devices.get("devices", []))
            if isinstance(devs, dict):
                devs = list(devs.values())
            for d in devs:
                if not isinstance(d, dict):
                    continue
                stats = d.get("statistics") if isinstance(d.get("statistics"), dict) else {}
                total_down += float(cls._pick_speed(d.get("downspeed"), stats.get("downspeed")) or 0)
                total_up += float(cls._pick_speed(d.get("upspeed"), stats.get("upspeed")) or 0)
            if total_down or total_up:
                down, up = total_down, total_up

        connect = wan.get("connect", wan.get("status"))
        if connect is None and wan_info:
            connect = wan_info.get("connect", wan_info.get("status", wan_info.get("code")))
        connected = True
        if connect is not None:
            s = str(connect).strip().lower()
            connected = s in ("1", "true", "up", "connected", "ok", "link") or connect == 1

        return {
            "down": down,
            "up": up,
            "max_down": max_down,
            "max_up": max_up,
            "connected": connected,
        }

    def normalize_device_list(
        self,
        devicelist: dict[str, Any],
        status: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """RA80V2: скорости в statistics/ip[] и misystem/status.dev."""
        raw = devicelist.get("list", devicelist.get("devices", []))
        if isinstance(raw, dict):
            raw = list(raw.values())

        status_map: dict[str, dict[str, Any]] = {}
        if status:
            for entry in status.get("dev", []):
                if isinstance(entry, dict) and entry.get("mac"):
                    status_map[self._norm_mac(str(entry["mac"]))] = entry

        merged: list[dict[str, Any]] = []
        for d in raw:
            if not isinstance(d, dict):
                continue
            item = dict(d)
            mac = self._norm_mac(str(d.get("mac", "")))
            st = status_map.get(mac, {})
            stats = d.get("statistics") if isinstance(d.get("statistics"), dict) else {}

            ip_val = d.get("ip")
            ip_str = "—"
            ip_up = ip_down = None
            if isinstance(ip_val, list) and ip_val:
                entry = ip_val[0] if isinstance(ip_val[0], dict) else {}
                ip_str = str(entry.get("ip", "—"))
                ip_up = entry.get("upspeed")
                ip_down = entry.get("downspeed")
            elif isinstance(ip_val, str):
                ip_str = ip_val

            item["ipaddr"] = ip_str
            item["upspeed"] = self._pick_speed(
                st.get("upspeed"),
                ip_up,
                stats.get("upspeed"),
                d.get("upspeed"),
            )
            item["downspeed"] = self._pick_speed(
                st.get("downspeed"),
                ip_down,
                stats.get("downspeed"),
                d.get("downspeed"),
            )
            if not item.get("name"):
                item["name"] = st.get("devname", d.get("oname", "—"))
            merged.append(item)

        listed = {self._norm_mac(str(x.get("mac", ""))) for x in merged}
        for mac, st in status_map.items():
            if mac in listed:
                continue
            merged.append(
                {
                    "mac": st.get("mac"),
                    "name": st.get("devname", "—"),
                    "ipaddr": st.get("ip", "—"),
                    "upspeed": st.get("upspeed", 0),
                    "downspeed": st.get("downspeed", 0),
                    "online": 1,
                }
            )

        return {"list": merged, "code": devicelist.get("code", 0)}

    def device_list(self) -> dict[str, Any]:
        devicelist = self.get("misystem/devicelist")
        try:
            status = self.get("misystem/status")
        except MiWifiError:
            status = None
        return self.normalize_device_list(devicelist, status)

    def wifi_detail_all(self) -> dict[str, Any]:
        return self.get("xqnetwork/wifi_detail_all")

    def wan_info(self) -> dict[str, Any]:
        return self.get("xqnetwork/wan_info")

    def lan_info(self) -> dict[str, Any]:
        return self.get("xqnetwork/lan_info")

    def network_mode(self) -> dict[str, Any]:
        try:
            return self.get("xqnetwork/mode")
        except MiWifiError:
            return {"mode": 0, "code": 0}

    def port_forward_list(self) -> dict[str, Any]:
        try:
            return self.get("xqnetwork/portforward", {"ftype": "1"})
        except MiWifiError:
            # RA80V2 и часть прошивок не регистрируют этот API (HTTP 404)
            return {"list": [], "code": 0, "unsupported": True}

    def port_forward_apply(self) -> dict[str, Any]:
        return self.get("xqnetwork/redirect_apply")

    def port_forward_add(
        self,
        name: str,
        proto: int,
        src_port: int,
        dest_ip: str,
        dest_port: int,
    ) -> dict[str, Any]:
        return self.post(
            "xqnetwork/add_redirect",
            {
                "name": name,
                "proto": proto,
                "sport": src_port,
                "ip": dest_ip,
                "dport": dest_port,
            },
        )

    def port_forward_delete(self, port: int, proto: int = 1) -> dict[str, Any]:
        return self.post(
            "xqnetwork/delete_redirect",
            {"port": port, "proto": proto},
        )

    def reboot(self) -> dict[str, Any]:
        return self.get("xqsystem/reboot")

    def set_led(self, on: bool) -> dict[str, Any]:
        return self.get("misystem/led", {"on": 1 if on else 0})

    def check_rom_update(self) -> dict[str, Any]:
        return self.get("xqsystem/check_rom_update")

    def available_channels(self, wifi_index: int = 1) -> dict[str, Any]:
        return self.get("xqnetwork/avaliable_channels", {"wifiIndex": wifi_index})

    def guest_wifi_detail(self) -> dict[str, Any]:
        return self.get("xqnetwork/wifi_diag_detail_all")

    def lan_dhcp(self) -> dict[str, Any]:
        return self.get("xqnetwork/lan_dhcp")

    def qos_info(self) -> dict[str, Any]:
        try:
            return self.get("xqnetwork/qos_info")
        except MiWifiError:
            return {"on": 0, "code": 0, "unsupported": True}

    def qos_switch(self, enabled: bool) -> dict[str, Any]:
        return self.get("xqnetwork/qos_switch", {"on": 1 if enabled else 0})

    def upnp_status(self) -> dict[str, Any]:
        return self.get("xqsystem/upnp")

    def dmz_info(self) -> dict[str, Any]:
        return self.get("xqnetwork/dmz")

    def set_dmz(self, ip: str) -> dict[str, Any]:
        return self.get("xqnetwork/set_dmz", {"ip": ip})

    def disable_dmz(self) -> dict[str, Any]:
        return self.get("xqnetwork/dmz_off")

    def wifi_up(self, wifi_index: int) -> dict[str, Any]:
        return self.get("xqnetwork/wifi_up", {"wifiIndex": wifi_index})

    def wifi_down(self, wifi_index: int) -> dict[str, Any]:
        return self.get("xqnetwork/wifi_down", {"wifiIndex": wifi_index})

    def set_wifi(self, params: dict[str, Any]) -> dict[str, Any]:
        """wifiIndex: 1=2.4GHz, 2=5GHz; поля: ssid, pwd, channel, on, hidden, encryption, bandwidth, txpwr."""
        return self.get("xqnetwork/set_wifi", params)

    def set_guest_wifi(self, params: dict[str, Any]) -> dict[str, Any]:
        return self.get("xqnetwork/set_wifi_without_restart", params)

    def rename_device(self, mac: str, name: str) -> dict[str, Any]:
        return self.get(
            "xqsystem/set_device_nickname",
            {"mac": self._format_mac(mac), "name": name},
        )

    def device_statistics(self, mac: str) -> dict[str, Any]:
        """Статистика трафика устройства (как в приложении Mi WiFi)."""
        try:
            return self.get(
                "xqnetwork/device_statistics",
                {"mac": self._format_mac(mac)},
            )
        except MiWifiError:
            return {}

    def mac_bind_info(self) -> dict[str, Any]:
        try:
            return self.get("xqnetwork/macbind_info")
        except MiWifiError:
            return {"list": []}

    def bind_device_ip(self, mac: str, ip: str) -> dict[str, Any]:
        """Закрепить IP за MAC (DHCP reservation)."""
        result = self.get(
            "xqnetwork/mac_bind",
            {"mac": self._format_mac(mac), "ip": ip.strip()},
        )
        try:
            self.get("xqnetwork/savebind")
        except MiWifiError:
            pass
        return result

    def unbind_device_ip(self, mac: str) -> dict[str, Any]:
        result = self.get("xqnetwork/mac_unbind", {"mac": self._format_mac(mac)})
        try:
            self.get("xqnetwork/savebind")
        except MiWifiError:
            pass
        return result

    def ensure_qos_enabled(self) -> None:
        info = self.qos_info()
        if info.get("unsupported"):
            raise MiWifiError("QoS не поддерживается на этой прошивке.")
        if str(info.get("on", "0")) not in ("1", "true", "True"):
            self.qos_switch(True)

    def set_device_qos_limit(
        self,
        mac: str,
        upload_percent: int,
        download_percent: int,
        *,
        level: int = 2,
    ) -> dict[str, Any]:
        """Ограничение скорости: upload/download 1–100 %, level 1=низкий 2=средний 3=высокий."""
        upload = max(1, min(100, int(upload_percent)))
        download = max(1, min(100, int(download_percent)))
        level = max(1, min(3, int(level)))
        self.ensure_qos_enabled()
        return self.get(
            "xqnetwork/qos_limit",
            {
                "mac": self._format_mac(mac),
                "upload": str(upload),
                "download": str(download),
                "level": str(level),
            },
        )

    def clear_device_qos_limit(self, mac: str) -> dict[str, Any]:
        self.ensure_qos_enabled()
        return self.get("xqnetwork/qos_offlimit", {"mac": self._format_mac(mac)})

    # --- чёрный список (интернет / Wi‑Fi) ---

    @staticmethod
    def _format_mac(mac: str) -> str:
        """MAC в формате AA:BB:CC:DD:EE:FF для API роутера."""
        cleaned = mac.strip().replace("-", ":").upper()
        parts = [p for p in cleaned.split(":") if p]
        if len(parts) == 6:
            return ":".join(p.zfill(2)[-2:] for p in parts)
        return cleaned

    def wan_filter_mode(self) -> dict[str, Any]:
        return self.get("xqsystem/mode", {"filter": "wan"})

    def set_wan_filter_mode(self, blacklist: bool = True) -> dict[str, Any]:
        """Режим WAN: 0/«black» — чёрный список, 1/«white» — белый."""
        want = "black" if blacklist else "white"
        try:
            current = self.wan_filter_mode().get("mode")
            if current == want:
                return {"code": 0, "mode": current, "unchanged": True}
        except MiWifiError:
            pass
        try:
            return self.get(
                "xqsystem/set_mode",
                {"filter": "wan", "mode": 0 if blacklist else 1},
            )
        except MiWifiError as exc:
            # 1575 — режим уже установлен (типично для RA80V2)
            if "code=1575" in str(exc):
                return {"code": 0, "mode": want, "unchanged": True}
            raise

    def set_device_internet_access(self, mac: str, allow: bool) -> dict[str, Any]:
        """allow=False — запретить доступ в интернет (WAN)."""
        return self.get(
            "xqsystem/set_mac_filter",
            {"mac": self._format_mac(mac), "wan": 1 if allow else 0},
        )

    def wifi_macfilter_info(self, blacklist: bool = True) -> dict[str, Any]:
        model = 0 if blacklist else 1
        return self.get("xqnetwork/wifi_macfilter_info", {"model": model})

    def set_wifi_macfilter_mode(
        self, enabled: bool, blacklist: bool = True
    ) -> dict[str, Any]:
        try:
            info = self.wifi_macfilter_info(blacklist=blacklist)
            want_model = 0 if blacklist else 1
            if (
                bool(info.get("enable")) == enabled
                and int(info.get("model", want_model)) == want_model
            ):
                return {"code": 0, "unchanged": True}
        except MiWifiError:
            pass
        return self.get(
            "xqnetwork/set_wifi_macfilter",
            {"enable": 1 if enabled else 0, "model": 0 if blacklist else 1},
        )

    def wifi_macfilter_edit(
        self, mac: str, add: bool, blacklist: bool = True
    ) -> dict[str, Any]:
        """add=True — в список, False — убрать (option 1/2 на прошивке MiWiFi)."""
        return self.get(
            "xqnetwork/edit_device",
            {
                "mac": self._format_mac(mac),
                "model": 0 if blacklist else 1,
                "option": 1 if add else 2,
            },
        )

    def get_blacklist_summary(self) -> dict[str, Any]:
        devicelist = self.safe_get("misystem/devicelist")
        status = self.safe_get("misystem/status")
        devices = (
            self.normalize_device_list(devicelist, status)
            if devicelist
            else {"list": []}
        )

        wifi_info: dict[str, Any] = {}
        try:
            wifi_info = self.wifi_macfilter_info(blacklist=True)
        except MiWifiError:
            pass

        wifi_blocked: set[str] = set()
        for mac in wifi_info.get("macfilter") or wifi_info.get("weblist") or []:
            wifi_blocked.add(self._norm_mac(str(mac)))
        for item in wifi_info.get("flist") or wifi_info.get("list") or []:
            if item.get("added"):
                wifi_blocked.add(self._norm_mac(str(item.get("mac", ""))))

        rows: list[dict[str, Any]] = []
        for d in devices.get("list", []):
            mac = self._norm_mac(str(d.get("mac", "")))
            auth = d.get("authority") if isinstance(d.get("authority"), dict) else {}
            wan_ok = str(auth.get("wan", "1")) != "0"
            wifi_ok = mac not in wifi_blocked
            flags = []
            if not wan_ok:
                flags.append("internet")
            if not wifi_ok:
                flags.append("wifi")
            if flags:
                ip = d.get("ipaddr", d.get("ip", "—"))
                rows.append(
                    {
                        "mac": d.get("mac", mac),
                        "name": d.get("name", d.get("devname", "—")),
                        "ip": ip,
                        "blocks": flags,
                    }
                )
            d["wan_allowed"] = wan_ok
            d["wifi_allowed"] = wifi_ok

        wan_mode = self.safe_get("xqsystem/mode", {"filter": "wan"}).get("mode", "?")

        return {
            "wan_mode": wan_mode,
            "wifi_filter_enabled": bool(wifi_info.get("enable")),
            "wifi_filter_model": wifi_info.get("model"),
            "blocked": rows,
            "devices": devices,
            "wifi_info": wifi_info,
        }

    def block_device_internet(self, mac: str) -> dict[str, Any]:
        self.set_wan_filter_mode(blacklist=True)
        return self.set_device_internet_access(mac, allow=False)

    def unblock_device_internet(self, mac: str) -> dict[str, Any]:
        return self.set_device_internet_access(mac, allow=True)

    def block_device_wifi(self, mac: str) -> dict[str, Any]:
        self.set_wifi_macfilter_mode(enabled=True, blacklist=True)
        return self.wifi_macfilter_edit(mac, add=True, blacklist=True)

    def unblock_device_wifi(self, mac: str) -> dict[str, Any]:
        return self.wifi_macfilter_edit(mac, add=False, blacklist=True)

    def raw(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Произвольный GET к API, например xqnetwork/wifi_connect_devices."""
        return self.get(path, params)

    def fetch_dashboard(self) -> dict[str, Any]:
        """Сводка для главного экрана GUI."""
        init_info = self.safe_get("xqsystem/init_info")
        if not init_info:
            init_info = self.init_info()
        status = self.safe_get("misystem/status") or self.safe_get("misystem/newstatus")
        devicelist = self.safe_get("misystem/devicelist")
        devices = (
            self.normalize_device_list(devicelist, status)
            if devicelist
            else {"list": []}
        )
        return {
            "init": init_info,
            "status": status,
            "wan": self.safe_get("xqnetwork/wan_info"),
            "lan": self.safe_get("xqnetwork/lan_info"),
            "mode": self.network_mode(),
            "wifi": self.safe_get("xqnetwork/wifi_detail_all"),
            "devices": devices,
            "encryption_used": self.encryption,
        }
