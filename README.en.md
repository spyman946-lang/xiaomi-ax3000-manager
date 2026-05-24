# Xiaomi AX3000 Manager

[Русский](README.md) · **English**

A desktop application for managing **Xiaomi Router AX3000** / **Redmi AX3000** (MiWiFi firmware, e.g. **RA80V2**) at `http://192.168.100.1` (or your router’s LAN IP).

It uses the official local LuCI web API (`/cgi-bin/luci/api/...`) — **no browser required**. Passwords and favorites are stored only on your PC in `config.json`.

### Clone from GitHub

```powershell
git clone https://github.com/lyutikBY/xiaomi-ax3000-manager.git
cd xiaomi-ax3000-manager
copy config.example.json config.json
pip install -r requirements.txt
python app.py
```

Replace the repository URL if you use a fork.

![Icon](assets/router.png)

---

## Table of contents

- [Features](#features)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Portable build (no Python)](#portable-build-no-python)
- [config.json](#configjson)
- [User interface](#user-interface)
- [Device context menu](#device-context-menu)
- [Command-line interface](#command-line-interface)
- [Reset settings](#reset-settings)
- [Build and development](#build-and-development)
- [Troubleshooting](#troubleshooting)
- [Security](#security)
- [Project structure](#project-structure)
- [Limitations](#limitations)

---

## Features

### Monitoring

- Model, firmware, operating mode (router / repeater / access point / Mesh)
- CPU load, memory, temperature, uptime
- WAN and LAN status (IP, gateway, netmask)
- Connected devices with **upload and download speeds**
- Online / offline status, access flags (internet / Wi‑Fi)

### Device management

- Block and unblock **internet** (WAN MAC filter / blacklist)
- Block and unblock **Wi‑Fi** (MAC filter)
- Rename devices on the router
- Per-device **speed limit** (QoS, percentage of bandwidth)
- **Static IP** (MAC bind / DHCP reservation)
- **Favorites** for frequently used devices
- Color **context menu** (right-click on a table row)

### Network and router

- Wi‑Fi 2.4 GHz and 5 GHz (SSID, password, channel, hidden SSID)
- LED on/off
- Global QoS toggle
- Port forwarding (if supported by firmware)
- Firmware update check, reboot
- DMZ

### Convenience

- Auto-connect when password is saved
- Auto-refresh (configurable interval, default 15 s)
- **Portable** Windows build without Python
- Xiaomi-style application icon

---

## Requirements

| Mode | Requirements |
|------|----------------|
| **Portable** | Windows 10/11, folder `dist\XiaomiAX3000\` |
| **From source** | Python 3.10+, package `requests` |
| **Build exe** | Python 3.10+, `pip install -r requirements-build.txt` |

PC and router must be on the **same local network**. You need the **router web admin password** (not Xiaomi / Mi Account).

---

## Quick start

### 1. Install (development)

```powershell
cd path\to\xiaomi-ax3000-manager
python -m pip install -r requirements.txt
copy config.example.json config.json
```

### 2. Password

Edit `config.json` and set the password from the router login page (`http://192.168.100.1`):

```json
{
  "host": "http://192.168.100.1",
  "password": "your_password",
  "encryption": "auto"
}
```

### 3. Run

```powershell
python app.py
```

or:

```powershell
python main.py
```

If `config.json` already contains a password, the app will **connect automatically** about 0.8 s after you enter host and password in the header.

---

## Portable build (no Python)

1. Run **`build_portable.bat`** in the project root (Python needed only on the build machine).
2. Output folder: **`dist\XiaomiAX3000\`**
3. Copy the **entire folder** to a USB drive or another PC (including `_internal`).
4. Start with:
   - **`Запуск.bat`** (Launch.bat), or
   - **`XiaomiAX3000.exe`**

On first run, edit `config.json` in that folder (admin password).

Also included:

| File | Purpose |
|------|---------|
| `reset_settings.bat` | Reset password and all settings |
| `config.example.json` | Sample configuration |
| `assets\router.ico` | Application icon |

---

## config.json

| Field | Description | Default |
|-------|-------------|---------|
| `host` | Router URL | `http://192.168.100.1` |
| `password` | MiWiFi admin password | `""` |
| `encryption` | Password hash: `auto`, `sha1`, `sha256` | `auto` |
| `key` | Encryption key (usually auto) | `null` |
| `device_id` | Device ID for login (usually auto) | `null` |
| `auto_refresh_sec` | Auto-refresh interval, seconds (5–120) | `15` |
| `favorites` | Favorite devices `[{mac, alias}, ...]` | `[]` |

For **AX3000 V2 (RA80V2)** keep `"encryption": "auto"` — the app will pick **SHA256** automatically.

Favorites example:

```json
"favorites": [
  { "mac": "AA:BB:CC:DD:EE:FF", "alias": "Laptop" }
]
```

---

## User interface

### Header

- Router address, password, hash algorithm
- **Connect** / **Disconnect** / **Refresh**
- Connection status indicator

### Main tabs

| Tab | Description |
|-----|-------------|
| **Favorites** | Pinned devices with quick actions (opens first) |
| **Devices** | All clients: name, IP, MAC, access, speeds, status |
| **Advanced** | Nested tabs for extended settings |

### “Advanced” tab

| Sub-tab | Description |
|---------|-------------|
| **Overview** | Summary: model, firmware, CPU, memory, WAN/LAN |
| **Blacklist** | Devices blocked from internet and/or Wi‑Fi |
| **Wi‑Fi** | 2.4 and 5 GHz settings, Apply button |
| **Network** | WAN/LAN, LED, QoS |
| **Port forwarding** | Rules list, add / delete |
| **System** | Firmware, reboot, DMZ |

Data is refreshed with **Refresh** and on a timer (see “Auto-refresh” at the bottom).

### “Devices” tab

- Full device table
- Toolbar: block internet / Wi‑Fi, unblock, **Add to favorites**
- Double-click — rename
- **Right-click** — context menu

### “Favorites” tab

- Table with alias, internet status, speeds
- Toolbar actions for selected row
- **Right-click** — same context menu as Devices

---

## Device context menu

**Right-click** a row in **Devices** or **Favorites** to open a styled menu:

| Section | Actions |
|---------|---------|
| **Network access** | Block / unblock internet |
| **Wi‑Fi** | Block / unblock Wi‑Fi |
| **Device** | Rename, speed limit, bind IP |
| **Favorites** | Add / remove from favorites |
| **Info** | View device details, copy MAC |

The menu header shows device name, MAC, and status badges (online, blocks).

Unavailable actions are grayed out (e.g. “Unblock internet” when access is already allowed).

---

## Command-line interface

CLI mode: any argument to `main.py` runs without the GUI window.

```powershell
python main.py <command> [options]
```

| Command | Description |
|---------|-------------|
| `status` | Router status |
| `devices` | Device list (`--json` for JSON) |
| `wifi` | Wi‑Fi settings |
| `wan` | WAN and LAN |
| `ports list` | Port forwarding rules |
| `ports add <name> <wan_port> <ip> <lan_port> [--proto 1\|2]` | Add rule |
| `ports del <wan_port> [--proto 1\|2]` | Delete rule |
| `led on` / `led off` | LED |
| `reboot` | Reboot (`-y` no prompt) |
| `raw <path>` | Arbitrary GET, e.g. `misystem/newstatus` |

Global options:

```text
-c, --config PATH     path to config.json
--host URL            router URL
-p, --password        password
--encryption auto|sha1|sha256
```

Examples:

```powershell
python main.py status
python main.py devices
python main.py devices --json
python main.py wifi
python main.py ports list
python main.py raw misystem/devicelist
```

Environment variable: `MIWIFI_PASSWORD` (if password is not in config).

---

## Reset settings

Removes saved password, favorites, and restores defaults.

**Windows (recommended):**

```text
reset_settings.bat
```

Confirm with `Y`. Works without Python (uses PowerShell).

**From command line:**

```powershell
python reset_config.py
python reset_config.py --yes
```

Resets `config.json` in the project root and in `dist\XiaomiAX3000\` if present.

---

## Build and development

### Dependencies

```text
requirements.txt          — runtime (requests)
requirements-build.txt    — PyInstaller for builds
```

### Portable build

```powershell
build_portable.bat
```

The script may generate the icon (`scripts\generate_icon.py`, requires Pillow) and builds the exe via `xiaomi-ax3000.spec`.

### Icon

```powershell
pip install Pillow
python scripts\generate_icon.py
```

Creates `assets\router.ico` and `assets\router.png`.

### Diagnostics and API tests

```powershell
python scripts\diagnose.py
python scripts\test_device_apis.py
```

`diagnose.py` — step-by-step login and API check. `test_device_apis.py` — read-only device endpoints. Requires `config.json` with your password.

---

## Troubleshooting

### Cannot connect

1. PC is on the same network as the router.
2. Browser opens `http://192.168.100.1` — use the **same password** as the web login.
3. Set hash to **auto** (AX3000 V2 needs SHA256).
4. Check antivirus / firewall.
5. Disconnect and re-enter the password.
6. Run `python scripts\diagnose.py` to see which step fails.

### “Request failed” / code=401

- Wrong password or expired session — reconnect.
- Try `encryption` manually: `sha256` or `sha1`.

### Port forwarding empty or HTTP 404

On some firmware (including RA80V2) `xqnetwork/portforward` is unavailable — router limitation, not the app.

### Speed limit does not apply

- QoS must be enabled on the router (the app tries to enable it).
- Error `1607` — QoS disabled or unsupported.

### Wi‑Fi block

Wi‑Fi may **restart briefly** after blocking a device — normal MiWiFi behavior.

---

## Security

- `config.json` stores the password in **plain text** — keep it on a trusted PC only.
- Do not share `config.json` or upload it to the cloud.
- The app works **only on the local network**, without Xiaomi cloud.
- Run `reset_settings.bat` before giving the app folder to someone else.

---

## Project structure

```text
xiaomi-ax3000-manager/
├── app.py
├── main.py
├── config.example.json
├── requirements.txt
├── requirements-build.txt
├── build_portable.bat      # → dist/ (not committed)
├── reset_settings.bat
├── reset_config.py
├── reset_config.ps1
├── xiaomi-ax3000.spec
├── LICENSE
├── assets/
│   ├── router.ico
│   └── router.png
├── scripts/
│   ├── generate_icon.py
│   ├── diagnose.py
│   └── test_device_apis.py
└── ax3000/
    ├── client.py
    ├── config_store.py
    ├── favorites.py
    ├── resources.py
    ├── cli.py
    └── gui/
        ├── app.py
        └── theme.py
```

`config.json`, `build/`, and `dist/` are listed in `.gitignore`.

---

## Limitations

- Targets routers with **MiWiFi LuCI** API; tested on **Xiaomi AX3000 V2 (RA80V2)**. Other Xiaomi / Redmi models may work partially.
- **Parental controls** (schedules, URL filter) from the mobile app are **not** included (cloud-dependent).
- Some features depend on firmware (port forwarding, QoS, DMZ).
- Portable build is **Windows-only**; GUI from source may run on Linux/macOS with tkinter.

---

## License and disclaimer

Released under the [MIT License](LICENSE).

Not affiliated with Xiaomi. Use at your own risk. The author is not responsible for router misconfiguration, loss of network access, or locking yourself out via blacklist settings.
