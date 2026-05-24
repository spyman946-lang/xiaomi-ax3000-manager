"""Окно локального управления Xiaomi AX3000 (без браузера)."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable

from ..client import MiWifiClient, MiWifiError
from ..config_store import load_config, patch_config
from ..resources import asset_path
from .. import favorites as fav_store
from . import theme as ui

MODE_NAMES = {0: "Маршрутизатор", 1: "Ретранслятор", 2: "Точка доступа", 3: "Mesh"}
APP_BYLINE = "(lyutikBY)"


def _fmt_speed(bps: Any) -> str:
    try:
        v = float(bps)
    except (TypeError, ValueError):
        return "—"
    if v < 1024:
        return f"{v:.0f} B/s"
    if v < 1024 * 1024:
        return f"{v / 1024:.1f} KB/s"
    return f"{v / 1024 / 1024:.1f} MB/s"


def _fmt_uptime(sec: Any) -> str:
    try:
        s = int(sec)
    except (TypeError, ValueError):
        return "—"
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} ч {m} мин"
    if m:
        return f"{m} мин {s} с"
    return f"{s} с"


def _wifi_index(info: dict[str, Any]) -> int:
    band = info.get("band")
    if band in (1, "1"):
        return 1
    if band in (2, "2"):
        return 2
    return int(info.get("wifiIndex", info.get("index", 1)))


def _band_label(wifi_index: int) -> str:
    return "2.4 GHz" if wifi_index == 1 else "5 GHz"


class RouterApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{ui.lbl('app', 'Xiaomi AX3000 — локальное управление')} {APP_BYLINE}")
        self.minsize(920, 620)
        self.geometry("1020x700")

        self.cfg = load_config()
        self.client: MiWifiClient | None = None
        self._connected = False
        self._connecting = False
        self._refresh_job: str | None = None
        self._auto_connect_job: str | None = None
        self._wifi_forms: dict[int, dict[str, Any]] = {}
        self._devices_by_mac: dict[str, dict[str, Any]] = {}
        self._tree_mac_col: dict[ttk.Treeview, int] = {}
        self._ctx_mac: str | None = None
        self._build_styles()
        self._set_window_icon()
        self._build_header()
        self._build_speed_bar()
        self._build_notebook()
        self._build_status_bar()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(300, self._try_auto_connect)
        self.after(350, self._fill_favorites)

    # --- UI setup ---

    def _build_styles(self) -> None:
        self.style = ttk.Style(self)
        ui.apply_theme(self, self.style)

    def _set_window_icon(self) -> None:
        """Иконка окна и панели задач (роутер)."""
        self._icon_image: tk.PhotoImage | None = None
        png = asset_path("router.png")
        ico = asset_path("router.ico")
        try:
            if png and png.is_file():
                self._icon_image = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._icon_image)
            if sys.platform == "win32" and ico and ico.is_file():
                self.iconbitmap(str(ico))
        except tk.TclError:
            pass

    def _btn(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        *,
        variant: str = "default",
    ) -> ttk.Button:
        return ui.button(parent, text, command, variant=variant)

    def _build_header(self) -> None:
        hdr = ttk.Frame(self, style="Header.TFrame", padding=12)
        hdr.pack(fill=tk.X)

        title_row = ttk.Frame(hdr, style="Header.TFrame")
        title_row.pack(fill=tk.X)
        ttk.Label(
            title_row,
            text=f"{ui.lbl('app', 'Xiaomi AX3000')} {APP_BYLINE}",
            style="HeaderTitle.TLabel",
        ).pack(side=tk.LEFT)
        ttk.Label(
            title_row,
            text="Локальное управление роутером",
            style="HeaderMuted.TLabel",
        ).pack(side=tk.LEFT, padx=(14, 0), pady=(3, 0))

        form = ttk.Frame(hdr, style="Header.TFrame")
        form.pack(fill=tk.X, pady=(12, 0))

        ttk.Label(form, text=ui.lbl("host", "Адрес:"), style="HeaderField.TLabel").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 6)
        )
        self.var_host = tk.StringVar(value=self.cfg.get("host", "http://192.168.100.1"))
        ttk.Entry(form, textvariable=self.var_host, width=28).grid(row=0, column=1, sticky=tk.W)

        ttk.Label(form, text=ui.lbl("password", "Пароль:"), style="HeaderField.TLabel").grid(
            row=0, column=2, sticky=tk.W, padx=(16, 6)
        )
        self.var_password = tk.StringVar(value=self.cfg.get("password", ""))
        ttk.Entry(form, textvariable=self.var_password, width=22, show="•").grid(
            row=0, column=3, sticky=tk.W
        )

        ttk.Label(form, text=ui.lbl("hash", "Хеш:"), style="HeaderField.TLabel").grid(
            row=0, column=4, sticky=tk.W, padx=(16, 6)
        )
        self.var_encryption = tk.StringVar(value=self.cfg.get("encryption", "auto"))
        ttk.Combobox(
            form,
            textvariable=self.var_encryption,
            values=("auto", "sha1", "sha256"),
            width=8,
            state="readonly",
        ).grid(row=0, column=5, sticky=tk.W)

        btn_frame = ttk.Frame(form, style="Header.TFrame")
        btn_frame.grid(row=0, column=6, padx=(20, 0))
        self._btn(
            btn_frame, ui.lbl("connect", "Подключиться"), self.connect, variant="accent"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            btn_frame, ui.lbl("disconnect", "Отключиться"), self.disconnect, variant="default"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            btn_frame, ui.lbl("refresh", "Обновить"), self.refresh_all, variant="primary"
        ).pack(side=tk.LEFT, padx=3)

        self.lbl_conn = ttk.Label(form, text="Не подключено", style="ConnOff.TLabel")
        self.lbl_conn.grid(row=1, column=0, columnspan=7, sticky=tk.W, pady=(8, 0))

        self.var_host.trace_add("write", self._on_credentials_changed)
        self.var_password.trace_add("write", self._on_credentials_changed)

    def _build_speed_bar(self) -> None:
        """Строка общей скорости интернета (WAN), как на главном экране Mi WiFi."""
        bar = ttk.Frame(self, style="SpeedCard.TFrame", padding=12)
        bar.pack(fill=tk.X, padx=8, pady=(0, 6))

        left = ttk.Frame(bar, style="SpeedCard.TFrame")
        left.pack(side=tk.LEFT, fill=tk.Y)
        ttk.Label(
            left,
            text=ui.lbl("network", "Скорость интернета"),
            style="SpeedTitle.TLabel",
        ).pack(anchor=tk.W)
        self.lbl_wan_hint = ttk.Label(
            left, text="Подключитесь к роутеру", style="SpeedHint.TLabel"
        )
        self.lbl_wan_hint.pack(anchor=tk.W, pady=(4, 0))

        metrics = ttk.Frame(bar, style="SpeedCard.TFrame")
        metrics.pack(side=tk.RIGHT)

        dl_col = ttk.Frame(metrics, style="SpeedCard.TFrame")
        dl_col.pack(side=tk.LEFT, padx=(0, 36))
        ttk.Label(
            dl_col, text=f"{ui.icon('download')} Загрузка", style="SpeedDir.TLabel"
        ).pack(anchor=tk.E)
        self.lbl_wan_down = ttk.Label(dl_col, text="—", style="SpeedValueDown.TLabel")
        self.lbl_wan_down.pack(anchor=tk.E)

        ul_col = ttk.Frame(metrics, style="SpeedCard.TFrame")
        ul_col.pack(side=tk.LEFT)
        ttk.Label(
            ul_col, text=f"{ui.icon('upload')} Отдача", style="SpeedDir.TLabel"
        ).pack(anchor=tk.E)
        self.lbl_wan_up = ttk.Label(ul_col, text="—", style="SpeedValueUp.TLabel")
        self.lbl_wan_up.pack(anchor=tk.E)

    def _update_speed_bar(self, data: dict[str, Any] | None = None) -> None:
        if not self._connected:
            self.lbl_wan_down.config(text="—")
            self.lbl_wan_up.config(text="—")
            self.lbl_wan_hint.config(text="Подключитесь к роутеру")
            return
        if not data:
            self.lbl_wan_down.config(text="—")
            self.lbl_wan_up.config(text="—")
            self.lbl_wan_hint.config(text="Нажмите «Обновить»")
            return

        speeds = MiWifiClient.extract_wan_speeds(
            data.get("status"),
            data.get("wan"),
            data.get("devices"),
        )
        self.lbl_wan_down.config(text=_fmt_speed(speeds["down"]))
        self.lbl_wan_up.config(text=_fmt_speed(speeds["up"]))

        parts: list[str] = []
        if speeds.get("connected", True):
            parts.append("WAN подключён")
        else:
            parts.append("WAN отключён")
        max_down = float(speeds.get("max_down") or 0)
        max_up = float(speeds.get("max_up") or 0)
        if max_down > 0 or max_up > 0:
            parts.append(
                f"пик ↓ {_fmt_speed(max_down)}  ↑ {_fmt_speed(max_up)}"
            )
        self.lbl_wan_hint.config(text="  ·  ".join(parts))

    def _build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        self.tab_devices = ttk.Frame(self.notebook, padding=10)
        self.tab_favorites = ttk.Frame(self.notebook, padding=10)
        self.tab_extra = ttk.Frame(self.notebook, padding=6)

        self.notebook.add(self.tab_favorites, text=ui.lbl("favorites", "Избранное"))
        self.notebook.add(self.tab_devices, text=ui.lbl("devices", "Устройства"))
        self.notebook.add(self.tab_extra, text=ui.lbl("extra", "Дополнительно"))

        self.notebook_extra = ttk.Notebook(self.tab_extra)
        self.notebook_extra.pack(fill=tk.BOTH, expand=True)

        self.tab_overview = ttk.Frame(self.notebook_extra, padding=10)
        self.tab_blacklist = ttk.Frame(self.notebook_extra, padding=10)
        self.tab_wifi = ttk.Frame(self.notebook_extra, padding=10)
        self.tab_network = ttk.Frame(self.notebook_extra, padding=10)
        self.tab_ports = ttk.Frame(self.notebook_extra, padding=10)
        self.tab_system = ttk.Frame(self.notebook_extra, padding=10)

        self.notebook_extra.add(self.tab_overview, text=ui.lbl("overview", "Обзор"))
        self.notebook_extra.add(self.tab_blacklist, text=ui.lbl("blacklist", "Чёрный список"))
        self.notebook_extra.add(self.tab_wifi, text=ui.lbl("wifi", "Wi-Fi"))
        self.notebook_extra.add(self.tab_network, text=ui.lbl("network", "Сеть"))
        self.notebook_extra.add(self.tab_ports, text=ui.lbl("ports", "Проброс портов"))
        self.notebook_extra.add(self.tab_system, text=ui.lbl("system", "Система"))

        self._build_devices_tab()
        self._build_favorites_tab()
        self._build_overview_tab()
        self._build_blacklist_tab()
        self._build_wifi_tab()
        self._build_network_tab()
        self._build_ports_tab()
        self._build_system_tab()
        self._setup_device_context_menus()

    def _build_status_bar(self) -> None:
        bar = ttk.Frame(self, style="StatusBar.TFrame", padding=8)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.var_status = tk.StringVar(value="✨ Готово")
        ttk.Label(bar, textvariable=self.var_status, style="StatusBar.TLabel").pack(side=tk.LEFT)
        self.var_auto = tk.IntVar(value=int(self.cfg.get("auto_refresh_sec", 15)))
        ttk.Label(bar, text=f"{ui.icon('refresh')} Автообновление (с):", style="StatusBar.TLabel").pack(
            side=tk.RIGHT, padx=(8, 4)
        )
        ttk.Spinbox(bar, from_=5, to=120, textvariable=self.var_auto, width=5).pack(side=tk.RIGHT)

    def _setup_device_context_menus(self) -> None:
        self._device_ctx_menu = tk.Menu(self, tearoff=0)
        for tree in (self.tree_devices, self.tree_favorites):
            tree.bind(
                "<Button-3>",
                lambda e, t=tree: self._on_device_tree_right_click(e, t),
                add="+",
            )

    def _mac_from_tree_row(self, tree: ttk.Treeview, row_id: str) -> str | None:
        mac_col = self._tree_mac_col.get(tree, 2)
        vals = tree.item(row_id, "values")
        if len(vals) <= mac_col:
            return None
        mac = str(vals[mac_col]).strip()
        if not mac or mac == "—":
            return None
        return mac

    def _on_device_tree_right_click(self, event: tk.Event, tree: ttk.Treeview) -> None:
        row = tree.identify_row(event.y)
        if not row:
            return
        tree.selection_set(row)
        tree.focus(row)
        mac = self._mac_from_tree_row(tree, row)
        if not mac:
            return
        self._ctx_mac = mac
        self._build_device_context_menu(mac)
        try:
            self._device_ctx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._device_ctx_menu.grab_release()

    def _is_favorite_mac(self, mac: str) -> bool:
        mac_n = fav_store.norm_mac(mac)
        return any(
            fav_store.norm_mac(f["mac"]) == mac_n for f in fav_store.load_favorites()
        )

    def _build_device_context_menu(self, mac: str) -> None:
        menu = self._device_ctx_menu
        menu.delete(0, tk.END)
        d = self._device_record(mac)
        wan_ok = d.get("wan_allowed", True)
        wifi_ok = d.get("wifi_allowed", True)
        in_net = d.get("in_network", True) is not False

        def add(
            icon_key: str,
            text: str,
            command: Callable[[], None],
            *,
            enabled: bool = True,
        ) -> None:
            state = tk.NORMAL if enabled else tk.DISABLED
            menu.add_command(
                label=ui.lbl(icon_key, text),
                command=command,
                state=state,
            )

        def heading(title: str) -> None:
            menu.add_command(label=f"— {title} —", state=tk.DISABLED)

        heading("Доступ в сеть")
        add(
            "block_net",
            "Блокировать интернет",
            lambda: self._block_device_internet(mac),
            enabled=wan_ok and in_net,
        )
        add(
            "unblock_net",
            "Разблокировать интернет",
            lambda: self._unblock_device_internet(mac),
            enabled=not wan_ok,
        )
        menu.add_separator()
        heading("Wi‑Fi")
        add(
            "block_wifi",
            "Блокировать Wi‑Fi",
            lambda: self._block_device_wifi(mac),
            enabled=wifi_ok and in_net,
        )
        add(
            "wifi_unblock",
            "Разблокировать Wi‑Fi",
            lambda: self._unblock_device_wifi(mac),
            enabled=not wifi_ok,
        )
        menu.add_separator()
        heading("Устройство")
        add(
            "rename",
            "Переименовать",
            lambda: self._rename_device_dialog_for(mac),
            enabled=in_net,
        )
        add(
            "speed",
            "Ограничить скорость…",
            lambda: self._qos_limit_dialog(mac),
            enabled=in_net and self._connected,
        )
        add(
            "speed_clear",
            "Снять ограничение скорости",
            lambda: self._clear_device_qos(mac),
            enabled=in_net and self._connected,
        )
        add(
            "pin",
            "Закрепить IP (MAC bind)…",
            lambda: self._mac_bind_dialog(mac),
            enabled=in_net and self._connected,
        )
        add(
            "unpin",
            "Отвязать закрепление IP",
            lambda: self._mac_unbind(mac),
            enabled=in_net and self._connected,
        )
        menu.add_separator()
        heading("Избранное")
        if self._is_favorite_mac(mac):
            add(
                "favorite_remove",
                "Удалить из избранного",
                lambda: self._remove_favorite_mac(mac),
            )
        else:
            add(
                "favorite_add",
                "Добавить в избранное",
                lambda: self._add_favorite_mac(mac),
            )
        menu.add_separator()
        heading("Сведения")
        add("info", "Просмотреть информацию", lambda: self._show_device_info_dialog(mac))
        add("copy", "Копировать MAC", lambda: self._copy_mac_to_clipboard(mac))

    def _copy_mac_to_clipboard(self, mac: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(mac)
        self.var_status.set(f"MAC скопирован: {mac}")

    def _add_favorite_mac(self, mac: str) -> None:
        d = self._device_record(mac)
        name = str(d.get("name", d.get("alias", "")))
        if fav_store.add_favorite(mac, device_name=name):
            self._fill_favorites()
            self.var_status.set(f"Добавлено в избранное: {name or mac}")
        else:
            messagebox.showinfo("Избранное", "Уже в избранном.", parent=self)

    def _remove_favorite_mac(self, mac: str) -> None:
        fav_store.remove_favorite(mac)
        self._fill_favorites()
        self.var_status.set("Удалено из избранного")

    def _block_device_wifi(self, mac: str) -> None:
        if not messagebox.askyesno(
            "Wi‑Fi",
            f"Запретить подключение к Wi‑Fi для\n{mac}?\nСеть Wi‑Fi может кратко перезапуститься.",
            parent=self,
        ):
            return

        def work() -> None:
            self._client_or_raise().block_device_wifi(mac)

        self._run_async(work, lambda _: self.refresh_all())

    def _unblock_device_wifi(self, mac: str) -> None:
        def work() -> None:
            try:
                self._client_or_raise().unblock_device_wifi(mac)
            except MiWifiError:
                pass

        self._run_async(work, lambda _: self.refresh_all())

    def _clear_device_qos(self, mac: str) -> None:
        def work() -> None:
            self._client_or_raise().clear_device_qos_limit(mac)

        self._run_async(
            work,
            lambda _: self._clear_busy("Ограничение скорости снято"),
        )

    def _qos_limit_dialog(self, mac: str) -> None:
        if not self._connected:
            messagebox.showinfo(
                "QoS", "Подключитесь к роутеру.", parent=self
            )
            return
        d = self._device_record(mac)
        dlg = tk.Toplevel(self)
        dlg.title(ui.lbl("speed", "Ограничение скорости"))
        dlg.transient(self)
        dlg.grab_set()
        ttk.Label(
            dlg,
            text=f"{d.get('name', mac)}\n{mac}",
            padding=8,
            justify=tk.CENTER,
        ).pack()
        ttk.Label(
            dlg,
            text="Процент от канала (1–100). QoS будет включён автоматически.",
            style="Hint.TLabel",
            wraplength=320,
        ).pack(padx=10)

        frm = ttk.Frame(dlg, padding=8)
        frm.pack()
        var_up = tk.StringVar(value="50")
        var_down = tk.StringVar(value="50")
        var_level = tk.StringVar(value="2")
        ttk.Label(frm, text="Отдача %:").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frm, textvariable=var_up, width=8).grid(row=0, column=1, padx=6)
        ttk.Label(frm, text="Загрузка %:").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frm, textvariable=var_down, width=8).grid(row=1, column=1, padx=6)
        ttk.Label(frm, text="Приоритет:").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            frm,
            textvariable=var_level,
            values=("1", "2", "3"),
            width=6,
            state="readonly",
        ).grid(row=2, column=1, padx=6)
        ttk.Label(frm, text="1=низкий 2=средний 3=высокий", style="Hint.TLabel").grid(
            row=3, column=0, columnspan=2, pady=(4, 0)
        )

        def apply() -> None:
            try:
                up = int(var_up.get())
                down = int(var_down.get())
                level = int(var_level.get())
            except ValueError:
                messagebox.showwarning("QoS", "Введите числа 1–100.", parent=dlg)
                return
            dlg.destroy()

            def work() -> None:
                self._client_or_raise().set_device_qos_limit(mac, up, down, level=level)

            self._run_async(work, lambda _: self._clear_busy("Ограничение скорости задано"))

        self._btn(dlg, ui.lbl("apply", "Применить"), apply, variant="accent").pack(pady=10)

    def _mac_bind_dialog(self, mac: str) -> None:
        if not self._connected:
            messagebox.showinfo("IP", "Подключитесь к роутеру.", parent=self)
            return
        d = self._device_record(mac)
        ip = d.get("ipaddr", d.get("ip", ""))
        if isinstance(ip, list) and ip:
            ip = ip[0].get("ip", "") if isinstance(ip[0], dict) else ""
        dlg = tk.Toplevel(self)
        dlg.title(ui.lbl("pin", "Закрепить IP"))
        dlg.transient(self)
        dlg.grab_set()
        ttk.Label(dlg, text=f"MAC: {mac}", padding=8).pack()
        var_ip = tk.StringVar(value=str(ip) if ip and ip != "—" else "")
        ttk.Label(dlg, text="Постоянный IP в LAN:").pack()
        ttk.Entry(dlg, textvariable=var_ip, width=18).pack(padx=12, pady=6)

        def apply() -> None:
            ip_val = var_ip.get().strip()
            if not ip_val:
                messagebox.showwarning("IP", "Укажите IP.", parent=dlg)
                return
            dlg.destroy()

            def work() -> None:
                self._client_or_raise().bind_device_ip(mac, ip_val)

            self._run_async(work, lambda _: self._clear_busy("IP закреплён"))

        self._btn(dlg, ui.lbl("apply", "Применить"), apply, variant="accent").pack(pady=10)

    def _mac_unbind(self, mac: str) -> None:
        if not messagebox.askyesno(
            "IP", f"Снять закрепление IP для {mac}?", parent=self
        ):
            return

        def work() -> None:
            self._client_or_raise().unbind_device_ip(mac)

        self._run_async(work, lambda _: self._clear_busy("Закрепление IP снято"))

    def _rename_device_dialog_for(self, mac: str) -> None:
        d = self._device_record(mac)
        old_name = str(d.get("name", d.get("devname", "")))
        dlg = tk.Toplevel(self)
        dlg.title(ui.lbl("rename", "Переименовать"))
        dlg.transient(self)
        dlg.grab_set()
        var = tk.StringVar(value=old_name)
        ttk.Label(dlg, text=f"MAC: {mac}", padding=8).pack()
        ttk.Entry(dlg, textvariable=var, width=36).pack(padx=12, pady=4)

        def save() -> None:
            name = var.get().strip()
            if not name:
                return
            dlg.destroy()

            def work() -> None:
                self._client_or_raise().rename_device(mac, name)

            self._run_async(work, lambda _: self.refresh_all())

        self._btn(dlg, ui.lbl("save", "Сохранить"), save, variant="accent").pack(pady=10)

    def _block_device_internet(self, mac: str) -> None:
        if not messagebox.askyesno(
            "Интернет",
            f"Заблокировать интернет для\n{mac}?",
            parent=self,
        ):
            return

        def work() -> None:
            self._client_or_raise().block_device_internet(mac)

        self._run_async(work, lambda _: self.refresh_all())

    def _unblock_device_internet(self, mac: str) -> None:
        def work() -> None:
            self._client_or_raise().unblock_device_internet(mac)

        self._run_async(work, lambda _: self.refresh_all())

    def _device_record(self, mac: str) -> dict[str, Any]:
        mac_n = fav_store.norm_mac(mac)
        live = self._devices_by_mac.get(mac_n)
        if live:
            return dict(live)
        for row in fav_store.merge_with_devices(
            fav_store.load_favorites(), self._devices_by_mac
        ):
            if fav_store.norm_mac(str(row.get("mac", ""))) == mac_n:
                return dict(row)
        return {"mac": mac_n}

    def _format_device_info(
        self, mac: str, extra_stats: dict[str, Any] | None = None
    ) -> str:
        d = self._device_record(mac)
        mac_n = fav_store.norm_mac(mac)
        alias = ""
        for fav in fav_store.load_favorites():
            if fav_store.norm_mac(fav["mac"]) == mac_n:
                alias = fav.get("alias", "")
                break

        auth = d.get("authority") if isinstance(d.get("authority"), dict) else {}
        stats = d.get("statistics") if isinstance(d.get("statistics"), dict) else {}
        wan_ok = d.get("wan_allowed", str(auth.get("wan", "1")) != "0")
        wifi_ok = d.get("wifi_allowed", True)

        if d.get("in_network") is False:
            status = "не в сети (только в избранном)"
        elif d.get("online", d.get("isonline")):
            status = "в сети (online)"
        else:
            status = "не в сети (offline)"

        ip = d.get("ipaddr", d.get("ip", "—"))
        if isinstance(ip, list) and ip:
            ip = ip[0].get("ip", "—") if isinstance(ip[0], dict) else "—"

        lines = [
            f"{'═' * 42}",
            f"  {ui.icon('info')}  Информация об устройстве",
            f"{'═' * 42}",
            "",
            f"  Имя в сети:     {d.get('name', d.get('devname', d.get('hostname', '—')))}",
        ]
        if alias:
            lines.append(f"  Избранное:      {alias}")
        lines.extend(
            [
                f"  MAC:            {d.get('mac', mac_n)}",
                f"  IP:             {ip}",
                f"  Статус:         {status}",
                "",
                "  — Доступ —",
                f"  Интернет:       {'разрешён' if wan_ok else 'заблокирован'}",
                f"  Wi‑Fi:          {'разрешён' if wifi_ok else 'заблокирован'}",
                "",
                "  — Трафик —",
                f"  Отдача:         {_fmt_speed(d.get('upspeed', stats.get('upspeed', 0)))}",
                f"  Загрузка:       {_fmt_speed(d.get('downspeed', stats.get('downspeed', 0)))}",
            ]
        )
        if d.get("type") is not None:
            lines.append(f"  Тип:            {d.get('type')}")
        if d.get("isguest") is not None:
            lines.append(f"  Гостевое:       {'да' if d.get('isguest') else 'нет'}")
        if d.get("parent"):
            lines.append(f"  Родитель:       {d.get('parent')}")
        stats_api = extra_stats or {}
        if stats_api:
            lines.extend(["", "  — Статистика (роутер) —"])
            for key in (
                "online",
                "downspeed",
                "upspeed",
                "download",
                "upload",
                "maxdownloadspeed",
                "maxuploadspeed",
            ):
                if key in stats_api and stats_api[key] not in (None, ""):
                    val = stats_api[key]
                    if "speed" in key or key in ("download", "upload"):
                        val = _fmt_speed(val)
                    elif key == "online":
                        val = f"{val} с"
                    lines.append(f"  {key}: {val}")
        if auth:
            lines.extend(["", "  — authority —", f"  {auth}"])
        return "\n".join(lines)

    def _show_device_info_dialog(self, mac: str) -> None:
        dlg = tk.Toplevel(self)
        dlg.title(ui.lbl("info", "Устройство"))
        dlg.transient(self)
        dlg.geometry("500x440")
        dlg.minsize(400, 320)

        txt = tk.Text(dlg, wrap=tk.WORD, font=("Cascadia Mono", 10))
        ui.style_text_widget(txt)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        txt.insert("1.0", self._format_device_info(mac) + "\n\n  Загрузка статистики…")

        def work() -> dict[str, Any]:
            if not self._connected:
                return {}
            try:
                data = self._client_or_raise().device_statistics(mac)
                stats = data.get("statistics")
                return stats if isinstance(stats, dict) else {}
            except (MiWifiError, Exception):  # noqa: BLE001
                return {}

        def on_ok(stats: dict[str, Any]) -> None:
            if not dlg.winfo_exists():
                return
            txt.configure(state=tk.NORMAL)
            txt.delete("1.0", tk.END)
            txt.insert(
                "1.0",
                self._format_device_info(mac, stats if isinstance(stats, dict) else {}),
            )
            txt.configure(state=tk.DISABLED)

        if self._connected:
            self._run_async(work, on_ok, silent=True)
        else:
            on_ok({})

        self._btn(dlg, "Закрыть", dlg.destroy, variant="primary").pack(pady=(0, 10))

    def _build_overview_tab(self) -> None:
        self.txt_overview = tk.Text(
            self.tab_overview, wrap=tk.WORD, height=24, font=("Cascadia Mono", 10)
        )
        ui.style_text_widget(self.txt_overview)
        scroll = ttk.Scrollbar(self.tab_overview, command=self.txt_overview.yview)
        self.txt_overview.configure(yscrollcommand=scroll.set)
        self.txt_overview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 2))
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _build_devices_tab(self) -> None:
        cols = ("name", "ip", "mac", "access", "up", "down", "online")
        self.tree_devices = ttk.Treeview(
            self.tab_devices, columns=cols, show="headings", height=18
        )
        heads = {
            "name": ("Имя", 160),
            "ip": ("IP", 110),
            "mac": ("MAC", 130),
            "access": ("Доступ", 100),
            "up": ("Отдача", 80),
            "down": ("Загрузка", 80),
            "online": ("Статус", 70),
        }
        for c, (title, w) in heads.items():
            self.tree_devices.heading(c, text=title)
            self.tree_devices.column(c, width=w, anchor=tk.W)
        ui.configure_tree(self.tree_devices)
        self.tree_devices.pack(fill=tk.BOTH, expand=True)
        self.tree_devices.bind("<Double-1>", self._rename_device_dialog)
        self._tree_mac_col[self.tree_devices] = 2

        bar = ttk.Frame(self.tab_devices)
        bar.pack(fill=tk.X, pady=(8, 0))
        self._btn(
            bar, ui.lbl("block_net", "Блок. интернет"), self._block_internet_selected, variant="danger"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar, ui.lbl("block_wifi", "Блок. Wi-Fi"), self._block_wifi_selected, variant="warning"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar, ui.lbl("unblock", "Снять блокировки"), self._unblock_selected, variant="success"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar, ui.lbl("favorite_add", "В избранное"), self._add_device_to_favorites, variant="accent"
        ).pack(side=tk.LEFT, padx=3)
        ttk.Label(
            bar,
            text=(
                f"  |  {ui.lbl('hint', 'ПКМ — меню устройства; двойной щелчок — переименовать')}"
            ),
            style="Hint.TLabel",
        ).pack(side=tk.LEFT, padx=8)

    def _build_favorites_tab(self) -> None:
        hint = ttk.Label(
            self.tab_favorites,
            text=ui.lbl(
                "hint",
                "Часто используемые устройства. ПКМ по строке — блокировка и информация. "
                "Двойной щелчок — переименовать.",
            ),
            style="Hint.TLabel",
            wraplength=900,
        )
        hint.pack(anchor=tk.W, pady=(0, 6))

        table_frame = ttk.Frame(self.tab_favorites)
        table_frame.pack(fill=tk.BOTH, expand=True)

        cols = ("alias", "name", "ip", "mac", "access", "internet", "up", "down", "status")
        self.tree_favorites = ttk.Treeview(
            table_frame, columns=cols, show="headings", height=16
        )
        heads = {
            "alias": ("Избранное", 120),
            "name": ("Имя в сети", 120),
            "ip": ("IP", 100),
            "mac": ("MAC", 125),
            "access": ("Доступ", 80),
            "internet": ("Интернет", 95),
            "up": ("Отдача", 72),
            "down": ("Загрузка", 72),
            "status": ("Статус", 72),
        }
        for c, (title, w) in heads.items():
            self.tree_favorites.heading(c, text=title)
            self.tree_favorites.column(c, width=w, anchor=tk.W)
        fav_scroll = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.tree_favorites.yview
        )
        ui.configure_tree(self.tree_favorites)
        self.tree_favorites.configure(yscrollcommand=fav_scroll.set)
        self.tree_favorites.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        fav_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_favorites.bind("<Double-1>", self._edit_favorite_alias_dialog)
        self._tree_mac_col[self.tree_favorites] = 3

        bar = ttk.Frame(self.tab_favorites)
        bar.pack(fill=tk.X, pady=(8, 0))
        self._btn(
            bar, ui.lbl("favorite_add", "Добавить"), self._add_device_to_favorites, variant="accent"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar, ui.lbl("favorite_remove", "Удалить"), self._remove_favorite_selected, variant="default"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar, ui.lbl("rename", "Переименовать"), self._edit_favorite_alias_dialog, variant="primary"
        ).pack(side=tk.LEFT, padx=3)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        self._btn(
            bar,
            ui.lbl("block_net", "Блокировать интернет"),
            self._fav_block_selected_internet,
            variant="danger",
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar,
            ui.lbl("unblock_net", "Разблокировать интернет"),
            self._fav_unblock_selected_internet,
            variant="success",
        ).pack(side=tk.LEFT, padx=3)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        self._btn(
            bar,
            ui.lbl("block_wifi", "Блок. Wi-Fi"),
            lambda: self._favorites_action("wifi"),
            variant="warning",
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            bar,
            ui.lbl("unblock", "Снять блок. Wi-Fi"),
            lambda: self._favorites_action("unblock_wifi"),
            variant="success",
        ).pack(side=tk.LEFT, padx=3)

    def _build_blacklist_tab(self) -> None:
        info = ttk.LabelFrame(
            self.tab_blacklist, text=f"{ui.icon('blacklist')} Режим фильтрации", padding=8
        )
        info.pack(fill=tk.X)
        self.lbl_bl_wan = ttk.Label(info, text="Интернет (WAN): —", style="Status.TLabel")
        self.lbl_bl_wan.pack(anchor=tk.W)
        self.lbl_bl_wifi = ttk.Label(info, text="Wi-Fi фильтр: —", style="Status.TLabel")
        self.lbl_bl_wifi.pack(anchor=tk.W)
        ttk.Label(
            info,
            text="«Блок. интернет» — устройство в сети, но без выхода в интернет. "
            "«Блок. Wi-Fi» — не подключится к Wi-Fi.",
            style="Hint.TLabel",
            wraplength=900,
        ).pack(anchor=tk.W, pady=(6, 0))

        cols = ("name", "ip", "mac", "blocks")
        self.tree_blacklist = ttk.Treeview(
            self.tab_blacklist, columns=cols, show="headings", height=16
        )
        for c, title, w in (
            ("name", "Имя", 200),
            ("ip", "IP", 120),
            ("mac", "MAC", 140),
            ("blocks", "Ограничения", 180),
        ):
            self.tree_blacklist.heading(c, text=title)
            self.tree_blacklist.column(c, width=w)
        ui.configure_tree(self.tree_blacklist)
        self.tree_blacklist.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        bar = ttk.Frame(self.tab_blacklist)
        bar.pack(fill=tk.X, pady=8)
        self._btn(
            bar,
            ui.lbl("unblock", "Убрать выбранное"),
            self._unblock_blacklist_selected,
            variant="success",
        ).pack(side=tk.LEFT, padx=3)

    def _build_wifi_tab(self) -> None:
        container = ttk.Frame(self.tab_wifi)
        container.pack(fill=tk.BOTH, expand=True)

        for idx in (1, 2):
            frame = ttk.LabelFrame(
                container, text=f"{ui.icon('wifi')} {_band_label(idx)}", padding=10
            )
            frame.pack(fill=tk.X, pady=6)

            var_on = tk.BooleanVar()
            var_ssid = tk.StringVar()
            var_pwd = tk.StringVar()
            var_channel = tk.StringVar(value="0")
            var_hidden = tk.BooleanVar()

            row = 0
            ttk.Checkbutton(frame, text="Wi‑Fi включён", variable=var_on).grid(
                row=row, column=0, columnspan=2, sticky=tk.W
            )
            row += 1
            ttk.Label(frame, text="SSID:").grid(row=row, column=0, sticky=tk.W, pady=4)
            ttk.Entry(frame, textvariable=var_ssid, width=40).grid(
                row=row, column=1, sticky=tk.W, pady=4
            )
            row += 1
            ttk.Label(frame, text="Пароль:").grid(row=row, column=0, sticky=tk.W, pady=4)
            ttk.Entry(frame, textvariable=var_pwd, width=40, show="•").grid(
                row=row, column=1, sticky=tk.W, pady=4
            )
            row += 1
            ttk.Label(frame, text="Канал (0=авто):").grid(row=row, column=0, sticky=tk.W, pady=4)
            ttk.Entry(frame, textvariable=var_channel, width=8).grid(
                row=row, column=1, sticky=tk.W, pady=4
            )
            row += 1
            ttk.Checkbutton(frame, text="Скрытая сеть", variable=var_hidden).grid(
                row=row, column=0, columnspan=2, sticky=tk.W
            )

            btn = self._btn(
                frame,
                ui.lbl("apply", f"Применить {_band_label(idx)}"),
                command=lambda i=idx: self._apply_wifi(i),
                variant="accent",
            )
            btn.grid(row=row + 1, column=0, columnspan=2, pady=(8, 0), sticky=tk.W)

            self._wifi_forms[idx] = {
                "on": var_on,
                "ssid": var_ssid,
                "pwd": var_pwd,
                "channel": var_channel,
                "hidden": var_hidden,
                "encryption": "psk2",
            }

        ttk.Label(
            self.tab_wifi,
            text="После смены Wi‑Fi соединение может кратковременно прерваться.",
            style="Status.TLabel",
        ).pack(anchor=tk.W, pady=(4, 0))

    def _build_network_tab(self) -> None:
        self.txt_network = tk.Text(
            self.tab_network, wrap=tk.WORD, height=14, font=("Cascadia Mono", 10)
        )
        ui.style_text_widget(self.txt_network)
        self.txt_network.pack(fill=tk.BOTH, expand=True)

        opts = ttk.LabelFrame(
            self.tab_network, text=f"{ui.icon('network')} Быстрые действия", padding=10
        )
        opts.pack(fill=tk.X, pady=(8, 0))

        self.var_led = tk.BooleanVar()
        ttk.Checkbutton(
            opts, text="Индикатор на корпусе", variable=self.var_led, command=self._toggle_led
        ).pack(side=tk.LEFT, padx=(0, 20))

        self.var_qos = tk.BooleanVar()
        self.chk_qos = ttk.Checkbutton(
            opts, text="QoS (приоритизация)", variable=self.var_qos, command=self._toggle_qos
        )
        self.chk_qos.pack(side=tk.LEFT)

    def _build_ports_tab(self) -> None:
        cols = ("name", "wan", "lan", "proto")
        self.tree_ports = ttk.Treeview(self.tab_ports, columns=cols, show="headings", height=10)
        for c, title, w in (
            ("name", "Имя", 120),
            ("wan", "Внешний порт", 100),
            ("lan", "Внутренний адрес", 200),
            ("proto", "Протокол", 80),
        ):
            self.tree_ports.heading(c, text=title)
            self.tree_ports.column(c, width=w)
        ui.configure_tree(self.tree_ports)
        self.tree_ports.pack(fill=tk.BOTH, expand=True)

        form = ttk.LabelFrame(
            self.tab_ports, text=f"{ui.icon('add')} Добавить правило", padding=8
        )
        form.pack(fill=tk.X, pady=(8, 0))

        self.var_pf_name = tk.StringVar()
        self.var_pf_sport = tk.StringVar()
        self.var_pf_ip = tk.StringVar()
        self.var_pf_dport = tk.StringVar()
        self.var_pf_proto = tk.StringVar(value="1")

        grid = form
        ttk.Label(grid, text="Имя").grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(grid, textvariable=self.var_pf_name, width=16).grid(row=0, column=1, padx=4)
        ttk.Label(grid, text="WAN порт").grid(row=0, column=2, sticky=tk.W)
        ttk.Entry(grid, textvariable=self.var_pf_sport, width=8).grid(row=0, column=3, padx=4)
        ttk.Label(grid, text="IP устройства").grid(row=0, column=4, sticky=tk.W)
        ttk.Entry(grid, textvariable=self.var_pf_ip, width=14).grid(row=0, column=5, padx=4)
        ttk.Label(grid, text="LAN порт").grid(row=0, column=6, sticky=tk.W)
        ttk.Entry(grid, textvariable=self.var_pf_dport, width=8).grid(row=0, column=7, padx=4)
        ttk.Label(grid, text="Протокол").grid(row=0, column=8, sticky=tk.W)
        ttk.Combobox(
            grid,
            textvariable=self.var_pf_proto,
            values=("1", "2"),
            width=4,
            state="readonly",
        ).grid(row=0, column=9, padx=4)
        ttk.Label(grid, text="1=TCP 2=UDP", style="Status.TLabel").grid(row=0, column=10)

        btns = ttk.Frame(self.tab_ports)
        btns.pack(fill=tk.X, pady=6)
        self._btn(btns, ui.lbl("add", "Добавить"), self._add_port_forward, variant="success").pack(
            side=tk.LEFT, padx=3
        )
        self._btn(
            btns, ui.lbl("remove", "Удалить"), self._delete_port_forward, variant="danger"
        ).pack(side=tk.LEFT, padx=3)

    def _build_system_tab(self) -> None:
        self.txt_system = tk.Text(
            self.tab_system, wrap=tk.WORD, height=12, font=("Cascadia Mono", 10)
        )
        ui.style_text_widget(self.txt_system)
        self.txt_system.pack(fill=tk.BOTH, expand=True)

        btns = ttk.Frame(self.tab_system)
        btns.pack(fill=tk.X, pady=8)
        self._btn(
            btns, ui.lbl("firmware", "Проверить прошивку"), self._check_firmware, variant="primary"
        ).pack(side=tk.LEFT, padx=3)
        self._btn(
            btns, ui.lbl("reboot", "Перезагрузить"), self._reboot_router, variant="danger"
        ).pack(side=tk.LEFT, padx=3)

        dmz = ttk.LabelFrame(self.tab_system, text=f"{ui.icon('dmz')} DMZ", padding=8)
        dmz.pack(fill=tk.X)
        self.var_dmz_ip = tk.StringVar()
        ttk.Label(dmz, text="IP устройства в DMZ:").pack(side=tk.LEFT)
        ttk.Entry(dmz, textvariable=self.var_dmz_ip, width=16).pack(side=tk.LEFT, padx=6)
        self._btn(dmz, ui.lbl("add", "Включить DMZ"), self._enable_dmz, variant="warning").pack(
            side=tk.LEFT, padx=3
        )
        self._btn(dmz, ui.lbl("remove", "Выключить DMZ"), self._disable_dmz, variant="default").pack(
            side=tk.LEFT, padx=3
        )

    # --- threading helpers ---

    def _run_async(
        self,
        work: Callable[[], Any],
        on_ok: Callable[[Any], None],
        *,
        silent: bool = False,
    ) -> None:
        def task() -> None:
            try:
                result = work()
            except MiWifiError as exc:
                msg = str(exc)
                self.after(0, lambda m=msg, s=silent: self._on_error(m, silent=s))
            except Exception as exc:  # noqa: BLE001
                msg = f"Ошибка: {exc}"
                self.after(0, lambda m=msg, s=silent: self._on_error(m, silent=s))
            else:
                self.after(0, lambda r=result: on_ok(r))

        threading.Thread(target=task, daemon=True).start()

    def _set_busy(self, msg: str) -> None:
        self.var_status.set(msg)
        self.config(cursor="watch")
        self.update_idletasks()

    def _clear_busy(self, msg: str = "Готово") -> None:
        self.var_status.set(f"✨ {msg}" if not msg.startswith(("✨", "⚠", "❌")) else msg)
        self.config(cursor="")

    def _on_error(self, msg: str, *, silent: bool = False) -> None:
        self._connecting = False
        if not self._connected:
            ui.set_connection_label(self.lbl_conn, connected=False, text="Не подключено")
        self._clear_busy("Ошибка")
        if silent:
            self.var_status.set(msg[:80])
            return
        messagebox.showerror("Ошибка", msg, parent=self)

    # --- connection ---

    def _client_or_raise(self) -> MiWifiClient:
        if not self.client or not self._connected:
            raise MiWifiError("Сначала подключитесь к роутеру.")
        return self.client

    def connect(self, *, silent: bool = False) -> None:
        if self._connecting:
            return
        if self._connected:
            return

        host = self.var_host.get().strip()
        password = self.var_password.get()
        if not host:
            if not silent:
                messagebox.showwarning("Подключение", "Укажите адрес роутера.", parent=self)
            return
        if not password:
            if not silent:
                messagebox.showwarning(
                    "Подключение", "Укажите пароль администратора.", parent=self
                )
            return

        self._connecting = True
        ui.set_connection_busy(self.lbl_conn, "Подключение…")
        self._set_busy("Подключение…")
        self.cfg = patch_config(
            {
                "host": host,
                "password": password,
                "encryption": self.var_encryption.get(),
                "auto_refresh_sec": int(self.var_auto.get() or 15),
            }
        )

        client = MiWifiClient(
            host=host,
            password=password,
            encryption=self.var_encryption.get(),
            key=self.cfg.get("key"),
            device_id=self.cfg.get("device_id"),
        )

        def work() -> MiWifiClient:
            client.login()
            return client

        def on_ok(c: MiWifiClient) -> None:
            self._connecting = False
            self.client = c
            self._connected = True
            self.cfg["encryption"] = c.encryption
            self.var_encryption.set(c.encryption)
            hw = ""
            try:
                info = c.safe_get("xqsystem/init_info")
                hw = info.get("hardware", "")
            except Exception:  # noqa: BLE001
                pass
            extra = f", {hw}" if hw else ""
            ui.set_connection_label(
                self.lbl_conn,
                connected=True,
                text=f"Подключено: {host} (шифрование: {c.encryption}{extra})",
            )
            self._clear_busy("Подключено")
            self._schedule_refresh()
            self.refresh_all()

        self._run_async(work, on_ok, silent=silent)

    def _on_credentials_changed(self, *_args: object) -> None:
        """Автоподключение после ввода адреса и пароля (с паузой)."""
        if self._auto_connect_job:
            self.after_cancel(self._auto_connect_job)
        self._auto_connect_job = self.after(800, self._try_auto_connect)

    def disconnect(self) -> None:
        if self._refresh_job:
            self.after_cancel(self._refresh_job)
            self._refresh_job = None
        if self.client:
            try:
                self.client.logout()
            except Exception:  # noqa: BLE001
                pass
        self.client = None
        self._connected = False
        self._update_speed_bar()
        ui.set_connection_label(self.lbl_conn, connected=False, text="Не подключено")
        self._clear_busy("Отключено")

    def _try_auto_connect(self) -> None:
        self._auto_connect_job = None
        if self._connected or self._connecting:
            return
        host = self.var_host.get().strip()
        password = self.var_password.get()
        if not host or not password:
            return
        patch_config(
            {
                "host": host,
                "password": password,
                "encryption": self.var_encryption.get(),
                "auto_refresh_sec": int(self.var_auto.get() or 15),
            }
        )
        self.connect(silent=True)

    def _schedule_refresh(self) -> None:
        if self._refresh_job:
            self.after_cancel(self._refresh_job)

        def tick() -> None:
            if self._connected:
                self.refresh_all(silent=True)
            sec = max(5, int(self.var_auto.get() or 15))
            self._refresh_job = self.after(sec * 1000, tick)

        sec = max(5, int(self.var_auto.get() or 15))
        self._refresh_job = self.after(sec * 1000, tick)

    def refresh_all(self, silent: bool = False) -> None:
        if not self._connected:
            if not silent:
                messagebox.showinfo("Обновление", "Сначала подключитесь к роутеру.", parent=self)
            return
        if not silent:
            self._set_busy("Загрузка данных…")

        def work() -> dict[str, Any]:
            c = self._client_or_raise()
            data = c.fetch_dashboard()
            try:
                data["ports"] = c.port_forward_list()
            except MiWifiError:
                data["ports"] = {"list": [], "unsupported": True}
            try:
                data["qos"] = c.qos_info()
            except MiWifiError:
                data["qos"] = {}
            try:
                data["led"] = c.raw("misystem/led")
            except MiWifiError:
                data["led"] = {}
            try:
                data["blacklist"] = c.get_blacklist_summary()
            except MiWifiError:
                data["blacklist"] = {"blocked": [], "devices": {"list": []}}
            return data

        def on_ok(data: dict[str, Any]) -> None:
            self._apply_dashboard(data)
            if not silent:
                self._clear_busy("Данные обновлены")

        self._run_async(work, on_ok, silent=silent)

    # --- render data ---

    def _apply_dashboard(self, data: dict[str, Any]) -> None:
        self._update_speed_bar(data)
        init = data.get("init", {})
        st = data.get("status", {})
        wan = data.get("wan", {})
        lan = data.get("lan", {})
        mode = data.get("mode", {})
        wifi = data.get("wifi", {})
        devices = data.get("devices", {})

        hw = init.get("hardware", init.get("model", "Xiaomi AX3000"))
        rom = init.get("romversion", init.get("version", "—"))
        mode_name = MODE_NAMES.get(int(mode.get("mode", 0)), "—")

        cpu = st.get("cpu", "—")
        mem = st.get("mem", "—")
        temp = st.get("temperature", "—")
        uptime = _fmt_uptime(st.get("uptime", st.get("upTime")))
        count = st.get("count", st.get("devicenum", "—"))

        lines = [
            f"Модель:        {hw}",
            f"Прошивка:      {rom}",
            f"Режим:         {mode_name}",
            f"Время работы:  {uptime}",
            f"CPU:           {cpu}%",
            f"Память:        {mem}%",
            f"Температура:   {temp}",
            f"Устройств:     {count}",
            "",
            "— WAN —",
            f"  IP:      {wan.get('ipaddr', wan.get('ip', '—'))}",
            f"  Шлюз:    {wan.get('gateway', '—')}",
            f"  DNS:     {wan.get('dns', wan.get('dnsserver', '—'))}",
            f"  Статус:  {wan.get('status', wan.get('code', '—'))}",
            "",
            "— LAN —",
            f"  IP:      {lan.get('ipaddr', lan.get('ip', '—'))}",
            f"  Маска:   {lan.get('mask', lan.get('netmask', '—'))}",
        ]
        self._set_text(self.txt_overview, "\n".join(lines))

        net_lines = [
            "WAN:",
            f"  {wan.get('ipaddr', wan.get('ip', '—'))}  gw {wan.get('gateway', '—')}",
            "",
            "LAN:",
            f"  {lan.get('ipaddr', lan.get('ip', '—'))} / {lan.get('mask', lan.get('netmask', '—'))}",
        ]
        self._set_text(self.txt_network, "\n".join(net_lines))

        qos = data.get("qos", {})
        if qos.get("unsupported"):
            self.chk_qos.state(["disabled"])
        else:
            self.chk_qos.state(["!disabled"])
            if "on" in qos:
                self.var_qos.set(str(qos.get("on")) in ("1", "true", "True"))
        led = data.get("led", {})
        if "on" in led:
            self.var_led.set(str(led.get("on")) in ("1", "true", "True"))

        bl = data.get("blacklist", {})
        dev_list = bl.get("devices", {}).get("list") if bl.get("devices") else None
        dev_data = devices if not dev_list else bl["devices"]
        self._fill_devices(dev_data)
        self._fill_favorites()
        self._fill_blacklist(bl)
        self._fill_wifi(wifi)
        self._fill_ports(data.get("ports", {}))

        sys_lines = [f"Прошивка: {rom}", f"Модель: {hw}"]
        self._set_text(self.txt_system, "\n".join(sys_lines))

    def _index_devices(self, data: dict[str, Any]) -> None:
        self._devices_by_mac.clear()
        devs = data.get("list", data.get("devices", []))
        if isinstance(devs, dict):
            devs = list(devs.values())
        for d in devs:
            if isinstance(d, dict) and d.get("mac"):
                self._devices_by_mac[fav_store.norm_mac(str(d["mac"]))] = d

    def _fill_devices(self, data: dict[str, Any]) -> None:
        self._index_devices(data)
        for item in self.tree_devices.get_children():
            self.tree_devices.delete(item)
        devs = data.get("list", data.get("devices", []))
        if isinstance(devs, dict):
            devs = list(devs.values())
        for i, d in enumerate(devs):
            if not isinstance(d, dict):
                continue
            name = d.get("name", d.get("devname", d.get("hostname", "—")))
            ip = d.get("ipaddr", d.get("ip", "—"))
            if isinstance(ip, list):
                ip = ip[0].get("ip", "—") if ip and isinstance(ip[0], dict) else "—"
            mac = d.get("mac", d.get("macaddr", "—"))
            stats = d.get("statistics") if isinstance(d.get("statistics"), dict) else {}
            up = _fmt_speed(
                d.get("upspeed", stats.get("upspeed", 0))
            )
            down = _fmt_speed(
                d.get("downspeed", stats.get("downspeed", 0))
            )
            is_online = bool(d.get("online", d.get("isonline")))
            online = ui.format_online_status(is_online)
            access = self._format_access(d)
            tags = list(ui.device_tags(d))
            if i % 2:
                tags.append("alt")
            self.tree_devices.insert(
                "",
                tk.END,
                values=(name, ip, mac, access, up, down, online),
                tags=tuple(tags),
            )

    @staticmethod
    def _format_access(device: dict[str, Any]) -> str:
        parts = []
        if device.get("wan_allowed", True):
            parts.append("NET")
        else:
            parts.append("NET×")
        if device.get("wifi_allowed", True):
            parts.append("WiFi")
        else:
            parts.append("WiFi×")
        return " ".join(parts)

    def _fill_favorites(self) -> None:
        selected_mac: str | None = None
        sel = self.tree_favorites.selection()
        if sel:
            vals = self.tree_favorites.item(sel[0])["values"]
            if len(vals) > 3:
                selected_mac = str(vals[3])

        for item in self.tree_favorites.get_children():
            self.tree_favorites.delete(item)

        rows = fav_store.merge_with_devices(
            fav_store.load_favorites(), self._devices_by_mac
        )
        restore_iid: str | None = None
        for i, row in enumerate(rows):
            mac = str(row.get("mac", ""))
            in_network = bool(row.get("in_network"))
            online = ui.format_online_status(bool(row.get("online")), in_network=in_network)
            access = self._format_access(row)
            net_blocked = not row.get("wan_allowed", True)
            internet = ui.format_internet_status(net_blocked)
            tags = list(ui.favorite_tags(row))
            if i % 2:
                tags.append("alt")
            iid = self.tree_favorites.insert(
                "",
                tk.END,
                values=(
                    row.get("alias", "—"),
                    row.get("name", "—"),
                    row.get("ip", "—"),
                    mac,
                    access,
                    internet,
                    _fmt_speed(row.get("upspeed", 0)),
                    _fmt_speed(row.get("downspeed", 0)),
                    online,
                ),
                tags=tuple(tags),
            )
            if selected_mac and fav_store.norm_mac(mac) == fav_store.norm_mac(selected_mac):
                restore_iid = iid

        if restore_iid:
            self.tree_favorites.selection_set(restore_iid)
            self.tree_favorites.see(restore_iid)

    def _selected_favorite_mac(self) -> str | None:
        sel = self.tree_favorites.selection()
        if not sel:
            messagebox.showinfo(
                "Избранное", "Выберите устройство в таблице.", parent=self
            )
            return None
        vals = self.tree_favorites.item(sel[0])["values"]
        return str(vals[3]) if len(vals) > 3 else None

    def _fav_block_selected_internet(self) -> None:
        mac = self._selected_favorite_mac()
        if mac:
            self._fav_block_internet(mac)

    def _fav_unblock_selected_internet(self) -> None:
        mac = self._selected_favorite_mac()
        if mac:
            self._fav_unblock_internet(mac)

    def _fav_block_internet(self, mac: str) -> None:
        self._block_device_internet(mac)

    def _fav_unblock_internet(self, mac: str) -> None:
        self._unblock_device_internet(mac)

    def _add_device_to_favorites(self) -> None:
        sel = self.tree_devices.selection()
        if not sel:
            messagebox.showinfo(
                "Избранное",
                "Выберите устройство на вкладке «Устройства».",
                parent=self,
            )
            return
        vals = self.tree_devices.item(sel[0])["values"]
        name = str(vals[0]) if vals else ""
        mac = str(vals[2]) if len(vals) > 2 else ""
        if not mac:
            return
        if fav_store.add_favorite(mac, device_name=name):
            self._fill_favorites()
            self.var_status.set(f"Добавлено в избранное: {name or mac}")
        else:
            messagebox.showinfo(
                "Избранное", "Это устройство уже в избранном.", parent=self
            )

    def _remove_favorite_selected(self) -> None:
        mac = self._selected_favorite_mac()
        if not mac:
            return
        fav_store.remove_favorite(mac)
        self._fill_favorites()
        self.var_status.set("Удалено из избранного")

    def _edit_favorite_alias_dialog(self, _event: object = None) -> None:
        mac = self._selected_favorite_mac()
        if not mac:
            return
        current = ""
        for item in fav_store.load_favorites():
            if fav_store.norm_mac(item["mac"]) == fav_store.norm_mac(mac):
                current = item.get("alias", "")
                break

        dlg = tk.Toplevel(self)
        dlg.title("Название в избранном")
        dlg.transient(self)
        dlg.grab_set()
        var = tk.StringVar(value=current)
        ttk.Label(dlg, text=f"MAC: {mac}", padding=8).pack()
        ttk.Entry(dlg, textvariable=var, width=36).pack(padx=12, pady=4)

        def save() -> None:
            fav_store.set_favorite_alias(mac, var.get())
            dlg.destroy()
            self._fill_favorites()

        self._btn(dlg, ui.lbl("save", "Сохранить"), save, variant="accent").pack(pady=10)

    def _favorites_action(self, action: str) -> None:
        mac = self._selected_favorite_mac()
        if not mac:
            return

        def work() -> None:
            c = self._client_or_raise()
            if action == "wifi":
                c.block_device_wifi(mac)
            else:
                try:
                    c.unblock_device_wifi(mac)
                except MiWifiError:
                    pass

        if action == "wifi" and not messagebox.askyesno(
            "Избранное", f"Запретить Wi-Fi для {mac}?", parent=self
        ):
            return

        self._run_async(work, lambda _: self.refresh_all())

    def _fill_blacklist(self, data: dict[str, Any]) -> None:
        wan_mode = data.get("wan_mode", "?")
        wan_txt = "чёрный список" if wan_mode == "black" else str(wan_mode)
        self.lbl_bl_wan.config(text=f"Интернет (WAN): режим «{wan_txt}»")

        wifi_on = data.get("wifi_filter_enabled")
        wifi_model = data.get("wifi_filter_model")
        if wifi_on is None:
            wifi_txt = "—"
        else:
            kind = "чёрный" if str(wifi_model) == "0" else "белый"
            wifi_txt = f"{'вкл' if wifi_on else 'выкл'}, {kind} список"
        self.lbl_bl_wifi.config(text=f"Wi-Fi фильтр: {wifi_txt}")

        for item in self.tree_blacklist.get_children():
            self.tree_blacklist.delete(item)
        labels = {"internet": "нет интернета", "wifi": "нет Wi-Fi"}
        for row in data.get("blocked", []):
            blocks = ", ".join(labels.get(b, b) for b in row.get("blocks", []))
            self.tree_blacklist.insert(
                "",
                tk.END,
                values=(row.get("name", "—"), row.get("ip", "—"), row.get("mac", "—"), blocks),
                tags=("blocked",),
            )

    def _selected_device_mac(self) -> str | None:
        sel = self.tree_devices.selection()
        if not sel:
            messagebox.showinfo("Устройства", "Выберите устройство в списке.", parent=self)
            return None
        vals = self.tree_devices.item(sel[0])["values"]
        return str(vals[2]) if len(vals) > 2 else None

    def _block_internet_selected(self) -> None:
        mac = self._selected_device_mac()
        if mac:
            self._block_device_internet(mac)

    def _block_wifi_selected(self) -> None:
        mac = self._selected_device_mac()
        if not mac:
            return
        if not messagebox.askyesno(
            "Чёрный список",
            f"Запретить Wi-Fi для {mac}? Wi-Fi перезапустится.",
            parent=self,
        ):
            return

        def work() -> None:
            self._client_or_raise().block_device_wifi(mac)

        self._run_async(work, lambda _: self.refresh_all())

    def _unblock_selected(self) -> None:
        mac = self._selected_device_mac()
        if not mac:
            return

        def work() -> None:
            c = self._client_or_raise()
            c.unblock_device_internet(mac)
            try:
                c.unblock_device_wifi(mac)
            except MiWifiError:
                pass

        self._run_async(work, lambda _: self.refresh_all())

    def _unblock_blacklist_selected(self) -> None:
        sel = self.tree_blacklist.selection()
        if not sel:
            messagebox.showinfo("Чёрный список", "Выберите запись.", parent=self)
            return
        vals = self.tree_blacklist.item(sel[0])["values"]
        mac = str(vals[2])
        blocks = str(vals[3])

        def work() -> None:
            c = self._client_or_raise()
            if "интернет" in blocks:
                c.unblock_device_internet(mac)
            if "Wi-Fi" in blocks:
                c.unblock_device_wifi(mac)

        self._run_async(work, lambda _: self.refresh_all())

    def _fill_wifi(self, data: dict[str, Any]) -> None:
        for info in data.get("info", []):
            idx = _wifi_index(info)
            if idx not in self._wifi_forms:
                continue
            form = self._wifi_forms[idx]
            form["ssid"].set(info.get("ssid", ""))
            pwd = info.get("password", info.get("pwd", ""))
            if pwd:
                form["pwd"].set(pwd)
            form["on"].set(bool(info.get("status", info.get("enabled", True))))
            form["channel"].set(str(info.get("channel", "0")))
            form["hidden"].set(bool(int(info.get("hidden", 0) or 0)))
            enc = info.get("encryption", "psk2")
            if enc:
                form["encryption"] = str(enc)

    def _fill_ports(self, data: dict[str, Any]) -> None:
        for item in self.tree_ports.get_children():
            self.tree_ports.delete(item)
        if data.get("unsupported"):
            return
        for r in data.get("list", []):
            proto = "TCP" if str(r.get("proto", 1)) == "1" else "UDP"
            lan = f"{r.get('destip')}:{r.get('destport')}"
            self.tree_ports.insert(
                "",
                tk.END,
                values=(r.get("name", "—"), r.get("srcport"), lan, proto),
                tags=(str(r.get("srcport")), str(r.get("proto", 1))),
            )

    @staticmethod
    def _set_text(widget: tk.Text, content: str) -> None:
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert(tk.END, content)
        widget.configure(state=tk.DISABLED)

    # --- actions ---

    def _apply_wifi(self, wifi_index: int) -> None:
        form = self._wifi_forms[wifi_index]
        params: dict[str, Any] = {
            "wifiIndex": wifi_index,
            "ssid": form["ssid"].get().strip(),
            "pwd": form["pwd"].get(),
            "channel": form["channel"].get().strip() or "0",
            "on": 1 if form["on"].get() else 0,
            "hidden": 1 if form["hidden"].get() else 0,
            "encryption": form.get("encryption", "psk2"),
            "bandwidth": "0",
        }
        if not params["ssid"]:
            messagebox.showwarning("Wi‑Fi", "SSID не может быть пустым.", parent=self)
            return
        if not messagebox.askyesno(
            "Wi‑Fi",
            f"Применить настройки {_band_label(wifi_index)}? Wi‑Fi может перезапуститься.",
            parent=self,
        ):
            return

        self._set_busy("Сохранение Wi‑Fi…")

        def work() -> None:
            self._client_or_raise().set_wifi(params)

        def on_ok(_: None) -> None:
            self._clear_busy("Wi‑Fi сохранён")
            messagebox.showinfo("Wi‑Fi", "Настройки отправлены на роутер.", parent=self)

        self._run_async(work, on_ok)

    def _toggle_led(self) -> None:
        on = self.var_led.get()

        def work() -> None:
            self._client_or_raise().set_led(on)

        self._run_async(work, lambda _: self._clear_busy("Индикатор обновлён"))

    def _toggle_qos(self) -> None:
        on = self.var_qos.get()

        def work() -> None:
            self._client_or_raise().qos_switch(on)

        self._run_async(work, lambda _: self._clear_busy("QoS обновлён"))

    def _add_port_forward(self) -> None:
        try:
            sport = int(self.var_pf_sport.get())
            dport = int(self.var_pf_dport.get())
            proto = int(self.var_pf_proto.get())
        except ValueError:
            messagebox.showwarning("Порты", "Порты должны быть числами.", parent=self)
            return
        name = self.var_pf_name.get().strip() or "rule"
        ip = self.var_pf_ip.get().strip()
        if not ip:
            messagebox.showwarning("Порты", "Укажите IP устройства.", parent=self)
            return

        def work() -> None:
            c = self._client_or_raise()
            c.port_forward_add(name, proto, sport, ip, dport)
            c.port_forward_apply()

        def on_ok(_: None) -> None:
            self.refresh_all()

        self._run_async(work, on_ok)

    def _delete_port_forward(self) -> None:
        sel = self.tree_ports.selection()
        if not sel:
            messagebox.showinfo("Порты", "Выберите правило в списке.", parent=self)
            return
        item = self.tree_ports.item(sel[0])
        port = int(item["values"][1])
        tags = item.get("tags", ("1",))
        proto = int(tags[1]) if len(tags) > 1 else 1

        if not messagebox.askyesno("Порты", f"Удалить проброс порта {port}?", parent=self):
            return

        def work() -> None:
            c = self._client_or_raise()
            c.port_forward_delete(port, proto)
            c.port_forward_apply()

        def on_ok(_: None) -> None:
            self.refresh_all()

        self._run_async(work, on_ok)

    def _rename_device_dialog(self, _event: object = None) -> None:
        sel = self.tree_devices.selection()
        if not sel:
            return
        vals = self.tree_devices.item(sel[0])["values"]
        old_name, _ip, mac = vals[0], vals[1], vals[2]

        dlg = tk.Toplevel(self)
        dlg.title("Переименовать устройство")
        dlg.transient(self)
        dlg.grab_set()
        var = tk.StringVar(value=old_name)
        ttk.Label(dlg, text=f"MAC: {mac}", padding=8).pack()
        ttk.Entry(dlg, textvariable=var, width=36).pack(padx=12, pady=4)

        def save() -> None:
            name = var.get().strip()
            if not name:
                return
            dlg.destroy()

            def work() -> None:
                self._client_or_raise().rename_device(mac, name)

            self._run_async(work, lambda _: self.refresh_all())

        self._btn(dlg, ui.lbl("save", "Сохранить"), save, variant="accent").pack(pady=10)

    def _check_firmware(self) -> None:
        def work() -> dict[str, Any]:
            return self._client_or_raise().check_rom_update()

        def on_ok(data: dict[str, Any]) -> None:
            latest = data.get("latest", data.get("version", "—"))
            cur = data.get("current", "—")
            msg = f"Текущая: {cur}\nДоступная: {latest}"
            if data.get("needUpdate") or data.get("need_update"):
                msg += "\n\nДоступно обновление."
            messagebox.showinfo("Прошивка", msg, parent=self)

        self._run_async(work, on_ok)

    def _reboot_router(self) -> None:
        if not messagebox.askyesno(
            "Перезагрузка", "Перезагрузить роутер? Сеть пропадёт на 1–2 минуты.", parent=self
        ):
            return

        def work() -> None:
            self._client_or_raise().reboot()

        def on_ok(_: None) -> None:
            messagebox.showinfo("Перезагрузка", "Команда отправлена.", parent=self)

        self._run_async(work, on_ok)

    def _enable_dmz(self) -> None:
        ip = self.var_dmz_ip.get().strip()
        if not ip:
            messagebox.showwarning("DMZ", "Укажите IP.", parent=self)
            return

        def work() -> None:
            self._client_or_raise().set_dmz(ip)

        self._run_async(work, lambda _: messagebox.showinfo("DMZ", "DMZ включён.", parent=self))

    def _disable_dmz(self) -> None:
        def work() -> None:
            self._client_or_raise().disable_dmz()

        self._run_async(work, lambda _: messagebox.showinfo("DMZ", "DMZ выключен.", parent=self))

    def _on_close(self) -> None:
        self.disconnect()
        self.destroy()


def run_app() -> None:
    # Tk/ttk на Windows с русской локалью иногда получает "6,0" вместо "6.0"
    import locale

    try:
        locale.setlocale(locale.LC_NUMERIC, "C")
    except locale.Error:
        pass

    app = RouterApp()
    app.mainloop()
