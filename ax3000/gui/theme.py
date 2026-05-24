"""Тема оформления: цвета, иконки и стили ttk для Xiaomi AX3000 Manager."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

# Палитра в духе Xiaomi (оранжевый акцент + тёмная шапка)
COLORS: dict[str, str] = {
    "bg": "#EEF2F7",
    "surface": "#FFFFFF",
    "header_bg": "#152238",
    "header_fg": "#F8FAFC",
    "header_muted": "#94A3B8",
    "accent": "#FF6700",
    "accent_hover": "#FF8533",
    "accent_pressed": "#E85C00",
    "primary": "#2563EB",
    "primary_hover": "#3B82F6",
    "primary_pressed": "#1D4ED8",
    "success": "#16A34A",
    "success_hover": "#22C55E",
    "success_pressed": "#15803D",
    "danger": "#DC2626",
    "danger_hover": "#EF4444",
    "danger_pressed": "#B91C1C",
    "warning": "#EA580C",
    "warning_hover": "#F97316",
    "muted": "#64748B",
    "text": "#0F172A",
    "border": "#CBD5E1",
    "tab_selected": "#FFFFFF",
    "tab_idle": "#DDE4EE",
    "row_alt": "#F1F5F9",
    "online": "#15803D",
    "offline": "#94A3B8",
    "blocked_bg": "#FEE2E2",
    "blocked_fg": "#B91C1C",
    "status_bar": "#DCE4EF",
    "hint": "#475569",
}

ICONS: dict[str, str] = {
    "app": "📡",
    "overview": "📊",
    "devices": "💻",
    "favorites": "⭐",
    "blacklist": "🚫",
    "wifi": "📶",
    "network": "🌐",
    "download": "⬇️",
    "upload": "⬆️",
    "ports": "🔀",
    "system": "⚙️",
    "connect": "🔌",
    "disconnect": "⏏️",
    "refresh": "🔄",
    "block_net": "🔒",
    "unblock_net": "🔓",
    "block_wifi": "📵",
    "unblock": "✅",
    "favorite_add": "➕",
    "favorite_remove": "🗑️",
    "rename": "✏️",
    "add": "➕",
    "remove": "➖",
    "save": "💾",
    "reboot": "🔁",
    "firmware": "📦",
    "dmz": "🎯",
    "apply": "✔️",
    "host": "🏠",
    "password": "🔑",
    "hash": "🔐",
    "online": "🟢",
    "offline": "⚫",
    "blocked": "🔴",
    "hint": "💡",
    "extra": "📂",
    "info": "ℹ️",
    "pin": "📌",
    "speed": "🐢",
    "copy": "📋",
    "wifi_unblock": "📶",
    "speed_clear": "⏱️",
    "unpin": "📍",
    "menu": "☰",
}

def icon(key: str) -> str:
    return ICONS.get(key, "")


def lbl(key: str, text: str) -> str:
    sym = ICONS.get(key, "")
    return f"{sym}  {text}" if sym else text


def apply_theme(root: tk.Tk, style: ttk.Style) -> None:
    """Настраивает тему clam и все пользовательские стили."""
    if "clam" in style.theme_names():
        style.theme_use("clam")

    c = COLORS
    root.configure(bg=c["bg"])

    base_font = ("Segoe UI", 10)
    style.configure(".", background=c["bg"], foreground=c["text"], font=base_font)
    style.configure("TFrame", background=c["bg"])
    style.configure("TLabel", background=c["bg"], foreground=c["text"])
    style.configure("TLabelframe", background=c["bg"], foreground=c["text"])
    style.configure("TLabelframe.Label", background=c["bg"], foreground=c["accent"], font=("Segoe UI", 10, "bold"))
    style.configure("TEntry", fieldbackground=c["surface"], foreground=c["text"])
    style.configure("TCombobox", fieldbackground=c["surface"], foreground=c["text"])
    style.configure("TSpinbox", fieldbackground=c["surface"], foreground=c["text"])
    style.configure("TCheckbutton", background=c["bg"], foreground=c["text"])
    style.configure("TSeparator", background=c["border"])

    style.configure(
        "TNotebook",
        background=c["bg"],
        borderwidth=0,
        tabmargins=[4, 6, 4, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=c["tab_idle"],
        foreground=c["text"],
        padding=10,
        font=("Segoe UI", 10),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", c["tab_selected"]), ("active", c["surface"])],
        foreground=[("selected", c["accent"])],
        expand=[("selected", [1, 1, 1, 0])],
    )

    style.configure(
        "Treeview",
        background=c["surface"],
        fieldbackground=c["surface"],
        foreground=c["text"],
        rowheight=26,
        bordercolor=c["border"],
        lightcolor=c["border"],
        darkcolor=c["border"],
    )
    style.configure(
        "Treeview.Heading",
        background=c["header_bg"],
        foreground=c["header_fg"],
        font=("Segoe UI", 9, "bold"),
        relief=tk.FLAT,
    )
    style.map("Treeview.Heading", background=[("active", c["primary"])])
    style.map("Treeview", background=[("selected", c["primary"])], foreground=[("selected", "#FFFFFF")])

    _btn_style(style, "TButton", c["surface"], c["text"], c["border"], c["tab_idle"])
    _btn_style(style, "Primary.TButton", c["primary"], "#FFFFFF", c["primary"], c["primary_hover"], c["primary_pressed"])
    _btn_style(style, "Accent.TButton", c["accent"], "#FFFFFF", c["accent"], c["accent_hover"], c["accent_pressed"])
    _btn_style(style, "Success.TButton", c["success"], "#FFFFFF", c["success"], c["success_hover"], c["success_pressed"])
    _btn_style(style, "Danger.TButton", c["danger"], "#FFFFFF", c["danger"], c["danger_hover"], c["danger_pressed"])
    _btn_style(style, "Warning.TButton", c["warning"], "#FFFFFF", c["warning"], c["warning_hover"], c["warning"])

    style.configure("Header.TFrame", background=c["header_bg"])
    style.configure(
        "Header.TLabel",
        background=c["header_bg"],
        foreground=c["header_fg"],
        font=("Segoe UI", 10),
    )
    style.configure(
        "HeaderTitle.TLabel",
        background=c["header_bg"],
        foreground="#FFFFFF",
        font=("Segoe UI", 15, "bold"),
    )
    style.configure(
        "HeaderMuted.TLabel",
        background=c["header_bg"],
        foreground=c["header_muted"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "HeaderField.TLabel",
        background=c["header_bg"],
        foreground=c["header_fg"],
        font=("Segoe UI", 9),
    )

    style.configure("Title.TLabel", font=("Segoe UI", 11, "bold"), foreground=c["accent"])
    style.configure("Status.TLabel", font=("Segoe UI", 9), foreground=c["hint"])
    style.configure("Hint.TLabel", font=("Segoe UI", 9), foreground=c["hint"])
    style.configure("ConnOk.TLabel", font=("Segoe UI", 10, "bold"), foreground=c["success"])
    style.configure("ConnOff.TLabel", font=("Segoe UI", 10), foreground=c["muted"])
    style.configure("ConnBusy.TLabel", font=("Segoe UI", 10), foreground=c["warning"])

    style.configure("StatusBar.TFrame", background=c["status_bar"])
    style.configure(
        "StatusBar.TLabel",
        background=c["status_bar"],
        foreground=c["text"],
        font=("Segoe UI", 9),
    )

    style.configure("Card.TFrame", background=c["surface"], relief=tk.FLAT)
    style.configure(
        "SpeedCard.TFrame",
        background=c["surface"],
        relief=tk.FLAT,
        borderwidth=1,
    )
    style.configure(
        "SpeedDir.TLabel",
        background=c["surface"],
        foreground=c["hint"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "SpeedValueDown.TLabel",
        background=c["surface"],
        foreground=c["primary"],
        font=("Segoe UI", 22, "bold"),
    )
    style.configure(
        "SpeedValueUp.TLabel",
        background=c["surface"],
        foreground=c["accent"],
        font=("Segoe UI", 22, "bold"),
    )
    style.configure(
        "SpeedHint.TLabel",
        background=c["surface"],
        foreground=c["hint"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "SpeedTitle.TLabel",
        background=c["surface"],
        foreground=c["text"],
        font=("Segoe UI", 11, "bold"),
    )


def _btn_style(
    style: ttk.Style,
    name: str,
    bg: str,
    fg: str,
    border: str,
    active: str | None = None,
    pressed: str | None = None,
) -> None:
    style.configure(
        name,
        background=bg,
        foreground=fg,
        bordercolor=border,
        lightcolor=border,
        darkcolor=border,
        focusthickness=2,
        focuscolor=COLORS["accent"],
        padding=8,
        font=("Segoe UI", 9),
    )
    if active and pressed:
        style.map(
            name,
            background=[("active", active), ("pressed", pressed)],
            foreground=[("disabled", COLORS["offline"])],
        )


def button(
    parent: tk.Misc,
    text: str,
    command: Any = None,
    *,
    variant: str = "default",
) -> ttk.Button:
    styles = {
        "primary": "Primary.TButton",
        "accent": "Accent.TButton",
        "success": "Success.TButton",
        "danger": "Danger.TButton",
        "warning": "Warning.TButton",
    }
    style_name = styles.get(variant, "TButton")
    return ttk.Button(parent, text=text, command=command, style=style_name)


def configure_tree(tree: ttk.Treeview) -> None:
    c = COLORS
    tree.tag_configure("online", foreground=c["online"])
    tree.tag_configure("offline", foreground=c["offline"])
    tree.tag_configure(
        "blocked",
        background=c["blocked_bg"],
        foreground=c["blocked_fg"],
    )
    tree.tag_configure("alt", background=c["row_alt"])
    tree.tag_configure("net_blocked", foreground=c["blocked_fg"])


def device_tags(device: dict[str, Any]) -> tuple[str, ...]:
    tags: list[str] = []
    if not device.get("wan_allowed", True) or not device.get("wifi_allowed", True):
        tags.append("blocked")
    if device.get("in_network") is False:
        tags.append("offline")
    elif device.get("online", device.get("isonline")):
        tags.append("online")
    else:
        tags.append("offline")
    return tuple(tags)


def favorite_tags(row: dict[str, Any]) -> tuple[str, ...]:
    tags: list[str] = []
    if not row.get("wan_allowed", True):
        tags.append("net_blocked")
        tags.append("blocked")
    if row.get("in_network") is False:
        tags.append("offline")
    elif row.get("online"):
        tags.append("online")
    else:
        tags.append("offline")
    return tuple(tags)


def style_text_widget(widget: tk.Text) -> None:
    c = COLORS
    widget.configure(
        bg=c["surface"],
        fg=c["text"],
        insertbackground=c["accent"],
        selectbackground=c["primary"],
        selectforeground="#FFFFFF",
        relief=tk.FLAT,
        padx=10,
        pady=10,
        highlightthickness=1,
        highlightbackground=c["border"],
        highlightcolor=c["accent"],
    )


def format_online_status(online: bool | Any, *, in_network: bool = True) -> str:
    if not in_network:
        return f"{icon('offline')} не в сети"
    if online:
        return f"{icon('online')} online"
    return f"{icon('offline')} offline"


def format_internet_status(blocked: bool) -> str:
    if blocked:
        return f"{icon('blocked')} заблокирован"
    return f"{icon('unblock')} разрешён"


def set_connection_label(lbl: ttk.Label, *, connected: bool, text: str) -> None:
    if connected:
        lbl.configure(text=f"{icon('online')} {text}", style="ConnOk.TLabel")
    else:
        lbl.configure(text=f"{icon('offline')} {text}", style="ConnOff.TLabel")


def set_connection_busy(lbl: ttk.Label, text: str) -> None:
    lbl.configure(text=f"{icon('refresh')} {text}", style="ConnBusy.TLabel")
