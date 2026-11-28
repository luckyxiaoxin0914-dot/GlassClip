"""GlassClip 应用入口（支持默认开机自启同步、单实例互斥锁与异常日志捕获）"""

from __future__ import annotations

import ctypes
import sys
import time
import traceback
from pathlib import Path


def _show_fatal_error(title: str, detail: str, log_path: Path | None = None) -> None:
    if log_path is not None:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(detail, encoding="utf-8")
        except Exception:
            pass

    if sys.platform == "win32":
        try:
            msg = detail
            if log_path is not None:
                msg += f"\n\n错误日志已保存至:\n{log_path}"
            ctypes.windll.user32.MessageBoxW(0, msg, title, 0x10)
        except Exception:
            pass
    else:
        print(f"[{title}]\n{detail}", file=sys.stderr)


def main() -> int:
    is_autostart_launch = "--autostart" in sys.argv

    # 开机自启时稍等 1.5 秒，让 Windows 桌面、托盘与显卡驱动就绪
    if is_autostart_launch:
        time.sleep(1.5)

    from glassclip.config import ConfigManager, get_app_data_dir

    data_dir = get_app_data_dir()
    log_path = data_dir / "error.log"

    try:
        from PySide6.QtCore import QLockFile
        from PySide6.QtWidgets import QApplication
    except Exception:
        _show_fatal_error(
            "GlassClip 缺少运行依赖",
            "未检测到 PySide6，请先运行 install_and_run.bat 或手动执行:\n"
            "python -m pip install PySide6 psutil\n\n"
            + traceback.format_exc(),
            log_path,
        )
        return 1

    try:
        app = QApplication(sys.argv)
        app.setApplicationName("GlassClip")
        app.setQuitOnLastWindowClosed(False)

        # 单实例锁：避免双保险自启或误双击产生多个进程
        lock_file = QLockFile(str(data_dir / "glassclip.lock"))
        lock_file.setStaleLockTime(0)
        if not lock_file.tryLock(100):
            # 开机自启重复触发时静默退出，仅手动双击时弹窗提示
            if sys.platform == "win32" and not is_autostart_launch:
                ctypes.windll.user32.MessageBoxW(
                    0,
                    "GlassClip 已在后台运行！\n请按 Alt+Z 呼出窗口，或在右下角系统托盘点击图标。",
                    "GlassClip 已在运行",
                    0x40,
                )
            return 0

        from glassclip.clipboard_watcher import ClipboardWatcher
        from glassclip.main_window import GlassClipWindow
        from glassclip.storage import ClipboardStorage
        from glassclip.win_native import IS_WINDOWS, set_autostart

        config = ConfigManager(data_dir=data_dir)

        # 默认自动开启开机自启，并在每次启动时同步刷新当前路径（防移动文件夹后失效）
        if IS_WINDOWS and bool(config.get("autostart_enabled", True)):
            set_autostart(True)

        storage = ClipboardStorage(data_dir=data_dir)
        watcher = ClipboardWatcher(storage=storage)

        window = GlassClipWindow(storage=storage, config=config, watcher=watcher)
        window.show()
        window.raise_()
        window.activateWindow()

        exit_code = app.exec()
        lock_file.unlock()
        return exit_code
    except Exception:
        _show_fatal_error(
            "GlassClip 启动失败",
            "程序启动时发生异常：\n\n" + traceback.format_exc(),
            log_path,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
