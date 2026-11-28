"""本地配置持久化管理（窗口尺寸、位置、磨砂通透度、监控面板、开机自启与置顶状态）"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict


def get_app_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if base:
            data_dir = Path(base) / "GlassClip"
        else:
            data_dir = Path.home() / "AppData" / "Local" / "GlassClip"
    else:
        data_dir = Path.home() / ".glassclip"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


DEFAULT_CONFIG: Dict[str, Any] = {
    "window_x": None,
    "window_y": None,
    "window_width": 318,
    "window_height": 540,
    "always_on_top": True,
    "glass_level": "apple",
    "show_monitor": True,
    "autostart_enabled": True,  # 默认开启 Windows 开机自启
    "hide_after_copy": False,
    "language": "auto",  # "auto" | "zh" | "en"
}


class ConfigManager:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or get_app_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.data_dir / "config.json"
        self._data: Dict[str, Any] = dict(DEFAULT_CONFIG)
        self.load()

    def load(self) -> None:
        if not self.config_path.exists():
            return
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._data.update(raw)
        except Exception:
            pass

    def save(self) -> None:
        try:
            tmp_path = self.config_path.with_suffix(".tmp")
            tmp_path.write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            tmp_path.replace(self.config_path)
        except Exception:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, DEFAULT_CONFIG.get(key, default))

    def set(self, key: str, value: Any, auto_save: bool = True) -> None:
        self._data[key] = value
        if auto_save:
            self.save()
