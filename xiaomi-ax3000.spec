# -*- mode: python ; coding: utf-8 -*-
"""Сборка переносной версии: pyinstaller xiaomi-ax3000.spec"""

import sys
from pathlib import Path

root = Path(SPECPATH)

a = Analysis(
    [str(root / "app.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / "config.example.json"), "."),
        (str(root / "assets"), "assets"),
    ],
    hiddenimports=[
        "ax3000",
        "ax3000.gui",
        "ax3000.gui.app",
        "ax3000.gui.theme",
        "ax3000.client",
        "ax3000.config_store",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="XiaomiAX3000",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(root / "assets" / "router.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="XiaomiAX3000",
)
