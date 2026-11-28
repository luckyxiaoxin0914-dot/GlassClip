<div align="center">

# GlassClip

[简体中文](./README.md) · **English**

**An Apple-style frosted glass Windows 10/11 desktop widget combining a real-time system monitor and unlimited clipboard history**

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D4?style=flat-square)](https://github.com/topics/windows)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-PySide6%20%2B%20DWM%20Acrylic-41CD52?style=flat-square)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)](./LICENSE)

Lightweight floating window · Native DWM Acrylic blur · Unlimited SQLite persistence · Global `Alt+Z` toggle & pixel-level edge resizing

</div>

---

<p align="center">
  <img src="./assets/preview.png" alt="GlassClip Preview" width="460" />
</p>

---

## Core Features

### 1. Real-Time 2×2 System Status Monitor (Collapsible)
- **CPU**: Live usage percentage (%) and current clock speed (GHz).
- **GPU (Native NVIDIA Integration)**: Connects directly to driver-bundled `nvml.dll` (zero subprocesses, zero flicker) for real-time utilization (%), core temperature (°C), and VRAM usage; falls back to `nvidia-smi` if `nvml.dll` is unavailable.
- **RAM**: Live usage percentage (%) and used/total physical memory.
- **Network**: Real-time upload (`↑`) and download (`↓`) speeds plus **Today's Total Traffic** (auto-resets at `00:00` local time, persisted across reboots, loopback interfaces excluded).
- **Smart Power Saving**: Automatically throttles polling when the window is hidden or the monitor panel is collapsed, keeping only lightweight daily traffic counting active.

### 2. Unlimited Clipboard History
- **Text & Screenshots**: Automatically captures plain/rich text (preferring clean text over formatted snapshots) and images/screenshots (`Win+Shift+S`, etc.) with SHA-256 deduplication and an in-memory LRU thumbnail cache.
- **Pin, Filter & Search**: Pin important snippets (★), switch between segments (`All` / `Pinned` / `Text` / `Images`), and search instantly with keyword matching.
- **Full-Text Viewer & Editor**: Truncated long text cards provide an expand button (and all text cards support `View / Edit Full Text` via right-click) with live character/line counters, one-click copy, and in-place saving.
- **One-Click Clear Unpinned**: Remove all temporary unpinned entries and orphaned local images in one click while keeping every pinned favorite intact.
- **SQLite WAL Persistence**: No item cap, never wiped on shutdown/reboot, with automatic WAL checkpointing.

### 3. Apple-Style Native Frosted Glass & Ergonomic Controls
- **Native Windows DWM Acrylic Blur + Rounded Corners**: Switch seamlessly across three translucency presets (`Clear` / `Apple Frosted` / `Soft Matte`).
- **Pixel-Level Resizing**: Resize freely from any edge or corner; automatically remembers geometry and keeps the window within visible screen bounds.
- **Hide After Copy (Optional)**: Toggle `Hide window after copying` from the settings menu or tray icon to return focus immediately to your active app.
- **Built-In Bilingual UI (Auto-Detect + Live Switch)**: Automatically matches your Windows display language on startup, and lets you switch between **English / 简体中文** anytime without restarting.
- **Global `Alt+Z` & Autostart**: Toggle visibility anytime with `Alt+Z`; enable or disable Windows current-user autostart in one click without admin privileges.

---

## Quick Start

### Option 1: Standalone Executable (Recommended)
Download `GlassClip-v1.1.0-win-x64.exe` (or the portable zip) from **[Releases](../../releases)** and double-click to run—no Python installation required.

### Option 2: Run from Source (Python 3.10+)
1. Clone this repository:
   ```bash
   git clone https://github.com/luckyxiaoxin0914-dot/GlassClip.git
   cd GlassClip
   ```
2. Double-click **`install_and_run.bat`** (automatically installs `PySide6` & `psutil` if needed and launches without a console window).
3. For silent daily launch, double-click **`run_silent.vbs`**, or use **`debug_run.bat`** to inspect console logs.

### Option 3: Build Standalone EXE Yourself
With Python 3.10+ installed, double-click **`build_exe.bat`** to generate a single-file executable with icon at `dist\GlassClip.exe`.

---

## Shortcuts & Controls

| Action | Behavior |
| :--- | :--- |
| `Alt + Z` | Global hotkey to show or hide GlassClip |
| Left-click a card | Copy item to clipboard (auto-hides if `Hide after copy` is enabled) |
| Right-click a card | Context menu: Copy / Pin / View or Edit Full Text / Preview Image / Delete |
| Click expand icon on long text | Open the `View / Edit Full Text` dialog |
| Drag any window edge or corner | Smooth pixel-level resizing |
| Tray right-click / Top-right menu | Switch translucency, language (English / 简体中文), always-on-top, hide-after-copy, clear unpinned, autostart |

---

## Local Data Storage

All personal data stays 100% local under `%LOCALAPPDATA%\GlassClip\` (nothing is ever uploaded):

- `history.db` & `images/`: Unlimited clipboard SQLite database and deduplicated PNG store
- `net_stats.json`: Daily network traffic counters (auto-resets at midnight)
- `config.json`: Window geometry, translucency preset, always-on-top, and autostart preferences

---

## Development & Testing

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

---

## License & Acknowledgements

- Licensed under the **[MIT License](./LICENSE)**.
- Core third-party libraries:
  - [PySide6](https://doc.qt.io/qtforpython-6/) (LGPL-3.0)
  - [psutil](https://github.com/giampaolo/psutil) (BSD-3-Clause)
