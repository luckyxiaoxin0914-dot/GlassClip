<div align="center">

# GlassClip

**简体中文** · [English](./README_EN.md)

**Windows 10 / 11 苹果风磨砂玻璃「实时系统状态监控 + 无限剪贴板历史」一体化桌面小工具**  
*Apple-style frosted glass Windows 10/11 widget: real-time system monitor & unlimited clipboard history*

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D4?style=flat-square)](https://github.com/topics/windows)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-PySide6%20%2B%20DWM%20Acrylic-41CD52?style=flat-square)](https://doc.qt.io/qtforpython-6/)
[![License](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)](./LICENSE)

轻量级悬浮小窗 · 原生 DWM 实时毛玻璃 · 零上限 SQLite 持久化 · 支持 `Alt+Z` 全局呼出与四边无极缩放

</div>

---

<p align="center">
  <img src="./assets/preview.png" alt="GlassClip 界面预览" width="460" />
</p>

---

## 核心特性

### 1. 同屏实时系统运行状态（2×2 磨砂仪表卡片，可一键折叠）
- **CPU**：实时占用率（%）与当前主频（GHz）。
- **GPU（NVIDIA 显卡原生直连）**：直连驱动自带 `nvml.dll`（零子进程、零闪烁），实时读取占用率（%）、核心温度（°C）与显存占用；未检测到 `nvml.dll` 时自动回退 `nvidia-smi`。
- **内存**：实时占用率（%）与物理内存用量。
- **网络**：实时上行（`↑`）、下行（`↓`）网速与**今日累计总流量**（每天本地 `00:00` 自动归零，本地持久化，重启电脑后继续累计；自动过滤 Loopback 回环网卡）。
- **智能省电**：窗口隐藏或监控面板折叠时，后台采集线程自动降频，仅轻量统计今日流量。

### 2. 无限容量剪贴板历史
- **文本 + 图片全支持**：自动捕获文本、微信/QQ/系统截图（`Win+Shift+S`），带格式文本优先存为纯净文本；图片按 SHA-256 去重保存并带缩略图内存 LRU 缓存。
- **置顶收藏与分类筛选**：支持置顶收藏（★）、分段筛选（全部 / 置顶 / 文本 / 图片）以及关键词实时搜索。
- **长文本查看与编辑**：截断的长文本卡片自带展开按钮（任意文本卡片右键也可打开），支持在弹窗内查看全文、实时统计字数/行数、直接修改保存或一键复制。
- **清空非置顶记录**：支持一键清理所有临时复制记录与孤立图片，同时完整保留所有已置顶收藏。
- **SQLite WAL 持久化**：不设条数上限，永不随开关机清空，并在启动/退出时自动收拢 WAL 日志。

### 3. 苹果风原生磨砂玻璃与便捷操控
- **Windows DWM 实时毛玻璃 + 系统圆角**：提供「高透冰晶 / 标准苹果磨砂 / 柔和雾面」三档通透度即时切换。
- **四边 & 四角无极缩放**：自动记忆窗口位置与尺寸，确保重启后依然停留在屏幕可用区域内。
- **复制后自动隐藏（可选）**：可在设置菜单或托盘开启「复制后自动隐藏窗口」，点完即走、打字不断档。
- **中英双语界面（自动识别 + 一键切换）**：启动自动跟随 Windows 系统语言，也可在设置或托盘菜单随时无缝切换 **简体中文 / English**。
- **全局热键 `Alt+Z` & 开机自启**：随时一键呼出/隐藏；支持一键开启或关闭 Windows 当前用户开机自启（无需管理员权限）。

---

## 快速开始

### 方式一：直接运行独立可执行文件（推荐普通用户）
前往本仓库的 **[Releases](../../releases)** 页面下载最新的 `GlassClip-v1.1.0-win-x64.exe`（或便携压缩包），双击即可运行，无需安装 Python 环境。

### 方式二：从源码运行（Python 3.10+）
1. 下载或克隆本仓库：
   ```bash
   git clone https://github.com/luckyxiaoxin0914-dot/GlassClip.git
   cd GlassClip
   ```
2. 双击 **`install_and_run.bat`**（会自动检测/安装 `PySide6` 与 `psutil` 依赖并无黑框启动）。
3. 日常静默启动可双击 **`run_silent.vbs`**，排查日志可运行 **`debug_run.bat`**。

### 方式三：自行打包独立 EXE
确保已安装 Python 3.10+ 后，双击 **`build_exe.bat`**，即可在 `dist\GlassClip.exe` 生成带图标的单文件可执行程序。

---

## 快捷键与操作速查

| 操作 | 作用 |
| :--- | :--- |
| `Alt + Z` | 全局快捷键：快速呼出 / 隐藏悬浮窗 |
| 左键单击卡片 | 复制该条内容到剪贴板（开启「复制后自动隐藏」后会自动收起） |
| 右键单击卡片 | 打开菜单：复制 / 置顶收藏 / 查看或编辑全文 / 查看大图 / 删除 |
| 点击长文本展开图标 | 打开「查看 / 编辑全文」弹窗 |
| 拖拽窗口四边或四角 | 像素级无极缩放窗口大小 |
| 托盘右键 / 右上角设置菜单 | 切换磨砂通透度、语言（简体中文 / English）、置顶悬浮、复制后自动隐藏、清空非置顶记录、开机自启 |

---

## 本地持久化数据目录

所有个人数据均保存在本地 `%LOCALAPPDATA%\GlassClip\`（不会上传任何网络服务）：

- `history.db` & `images/`：无限剪贴板历史数据库与去重图片仓库
- `net_stats.json`：今日累计网络流量（每天 00:00 自动归零）
- `config.json`：窗口位置、大小、磨砂通透度、置顶与自启配置

---

## 开发与测试

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

---

## 开源协议与致谢

- 本项目源码基于 **[MIT License](./LICENSE)** 开源。
- 第三方核心依赖：
  - [PySide6](https://doc.qt.io/qtforpython-6/)（LGPL-3.0）
  - [psutil](https://github.com/giampaolo/psutil)（BSD-3-Clause）
