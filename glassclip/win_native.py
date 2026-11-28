"""Windows 原生能力封装：真·磨砂玻璃实时模糊、系统圆角、全局热键 Alt+Z、双保险开机自启、无极缩放"""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Optional, Tuple

from .i18n import tr

IS_WINDOWS = sys.platform == "win32"

WM_HOTKEY = 0x0312
WM_NCHITTEST = 0x0084

MOD_ALT = 0x0001
MOD_NOREPEAT = 0x4000
VK_Z = 0x5A
HOTKEY_TOGGLE_ID = 0x4743

HTCLIENT = 1
HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17

AUTOSTART_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE_NAME = "GlassClip"
AUTOSTART_VBS_NAME = "GlassClip_AutoStart.vbs"


if IS_WINDOWS:
    from ctypes import wintypes

    class ACCENT_POLICY(ctypes.Structure):
        _fields_ = [
            ("AccentState", ctypes.c_int),
            ("AccentFlags", ctypes.c_int),
            ("GradientColor", ctypes.c_uint32),
            ("AnimationId", ctypes.c_int),
        ]

    class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
        _fields_ = [
            ("Attribute", ctypes.c_int),
            ("Data", ctypes.c_void_p),
            ("SizeOfData", ctypes.c_size_t),
        ]

    class MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]


def _make_abgr(r: int, g: int, b: int, a: int) -> int:
    return ((a & 0xFF) << 24) | ((b & 0xFF) << 16) | ((g & 0xFF) << 8) | (r & 0xFF)


def apply_frosted_glass(
    hwnd: int,
    glass_level: str = "apple",
) -> bool:
    """为窗口启用真实的 Windows 10/11 原生浅色实时磨砂玻璃（DWM Acrylic Blur）+ 圆角。"""
    if not IS_WINDOWS or not hwnd:
        return False

    success = False
    try:
        dwmapi = ctypes.windll.dwmapi

        margins = MARGINS(-1, -1, -1, -1)
        dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(hwnd), ctypes.byref(margins))

        corner_pref = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            ctypes.c_uint(33),
            ctypes.byref(corner_pref),
            ctypes.sizeof(corner_pref),
        )

        dark_val = ctypes.c_int(0)
        dwmapi.DwmSetWindowAttribute(
            wintypes.HWND(hwnd),
            ctypes.c_uint(20),
            ctypes.byref(dark_val),
            ctypes.sizeof(dark_val),
        )
    except Exception:
        pass

    alpha_map = {"clear": 0x18, "apple": 0x30, "frosted": 0x56}
    tint = _make_abgr(248, 250, 255, alpha_map.get(glass_level, 0x30))

    try:
        user32 = ctypes.windll.user32
        set_wca = user32.SetWindowCompositionAttribute
        set_wca.argtypes = [wintypes.HWND, ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA)]
        set_wca.restype = ctypes.c_bool

        accent = ACCENT_POLICY()
        accent.AccentState = 4  # ACCENT_ENABLE_ACRYLICBLURBEHIND
        accent.AccentFlags = 0
        accent.GradientColor = tint
        accent.AnimationId = 0

        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = 19  # WCA_ACCENT_POLICY
        data.Data = ctypes.addressof(accent)
        data.SizeOfData = ctypes.sizeof(accent)

        if set_wca(wintypes.HWND(hwnd), ctypes.byref(data)):
            success = True
    except Exception:
        pass

    return success


def register_alt_z_hotkey(hwnd: int) -> bool:
    if not IS_WINDOWS or not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        ok = user32.RegisterHotKey(
            wintypes.HWND(hwnd),
            HOTKEY_TOGGLE_ID,
            MOD_ALT | MOD_NOREPEAT,
            VK_Z,
        )
        return bool(ok)
    except Exception:
        return False


def unregister_alt_z_hotkey(hwnd: int) -> None:
    if not IS_WINDOWS or not hwnd:
        return
    try:
        ctypes.windll.user32.UnregisterHotKey(wintypes.HWND(hwnd), HOTKEY_TOGGLE_ID)
    except Exception:
        pass


def hit_test_resize_edges(
    hwnd: int, lparam: int, border_px: int = 7
) -> Optional[int]:
    if not IS_WINDOWS or not hwnd:
        return None
    try:
        rect = RECT()
        if not ctypes.windll.user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return None

        x = ctypes.c_short(lparam & 0xFFFF).value
        y = ctypes.c_short((lparam >> 16) & 0xFFFF).value

        left = x - rect.left < border_px
        right = rect.right - x < border_px
        top = y - rect.top < border_px
        bottom = rect.bottom - y < border_px

        if top and left:
            return HTTOPLEFT
        if top and right:
            return HTTOPRIGHT
        if bottom and left:
            return HTBOTTOMLEFT
        if bottom and right:
            return HTBOTTOMRIGHT
        if left:
            return HTLEFT
        if right:
            return HTRIGHT
        if top:
            return HTTOP
        if bottom:
            return HTBOTTOM
    except Exception:
        return None
    return None


def _get_autostart_command() -> str:
    """构建开机自启命令行（携带 --autostart 标记，适配打包后的 exe 或 pythonw 无黑框运行）。"""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}" --autostart'

    python_exe = Path(sys.executable).resolve()
    pythonw = python_exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else python_exe
    entry_script = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{runner}" "{entry_script}" --autostart'


def _get_startup_vbs_path() -> Optional[Path]:
    """获取 Windows 当前用户 Startup 启动文件夹中的自启脚本路径。"""
    if not IS_WINDOWS:
        return None
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    startup_dir = (
        Path(appdata)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
    )
    if not startup_dir.exists():
        try:
            startup_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
    return startup_dir / AUTOSTART_VBS_NAME


def _write_startup_vbs(cmd: str) -> bool:
    vbs_path = _get_startup_vbs_path()
    if vbs_path is None:
        return False
    escaped = cmd.replace('"', '""')
    work_dir = str(Path(__file__).resolve().parent.parent).replace('"', '""')
    content = (
        'Set WshShell = CreateObject("WScript.Shell")\r\n'
        f'WshShell.CurrentDirectory = "{work_dir}"\r\n'
        f'WshShell.Run "{escaped}", 0, False\r\n'
    )
    try:
        # 使用系统本地编码（如 GBK / UTF-16LE）保存 VBS，确保中文路径不会乱码
        vbs_path.write_bytes(content.encode("utf-16"))
        return True
    except OSError:
        return False


def _remove_startup_vbs() -> bool:
    vbs_path = _get_startup_vbs_path()
    if vbs_path is None or not vbs_path.exists():
        return True
    try:
        vbs_path.unlink()
        return True
    except OSError:
        return False


def is_autostart_enabled() -> bool:
    """检查当前是否已配置 Windows 开机自启（注册表或启动文件夹任一存在即生效）。"""
    if not IS_WINDOWS:
        return False

    vbs_path = _get_startup_vbs_path()
    if vbs_path is not None and vbs_path.exists():
        return True

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, AUTOSTART_REG_PATH, 0, winreg.KEY_READ
        ) as key:
            val, _ = winreg.QueryValueEx(key, AUTOSTART_VALUE_NAME)
            return bool(val)
    except OSError:
        return False


def set_autostart(enabled: bool, lang: str = "zh") -> Tuple[bool, str]:
    """
    开启或关闭 Windows 当前用户开机自启（双保险：启动文件夹 VBS + 注册表 Run，无需管理员权限）。
    """
    if not IS_WINDOWS:
        return False, tr("autostart_windows_only", lang)

    cmd = _get_autostart_command()
    reg_ok = False
    vbs_ok = False
    last_err = ""

    if enabled:
        vbs_ok = _write_startup_vbs(cmd)
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                AUTOSTART_REG_PATH,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.SetValueEx(key, AUTOSTART_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                reg_ok = True
        except OSError as exc:
            last_err = str(exc)

        if vbs_ok or reg_ok:
            return True, tr("autostart_enabled", lang)
        return False, tr(
            "autostart_enable_failed",
            lang,
            err=last_err or tr("autostart_perm_denied", lang),
        )

    # 关闭开机自启：两处一起彻底清除
    vbs_ok = _remove_startup_vbs()
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            AUTOSTART_REG_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            try:
                winreg.DeleteValue(key, AUTOSTART_VALUE_NAME)
            except FileNotFoundError:
                pass
            reg_ok = True
    except OSError as exc:
        last_err = str(exc)

    if vbs_ok and reg_ok:
        return True, tr("autostart_disabled", lang)
    return False, tr("autostart_disable_failed", lang, err=last_err)
