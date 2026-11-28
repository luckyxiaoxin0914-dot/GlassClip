"""剪贴板实时监听模块（支持文本与图片自动捕获 + 防自身回写重复触发）"""

from __future__ import annotations

import hashlib
import time
from typing import Optional

from PySide6.QtCore import QBuffer, QIODevice, QObject, QTimer, Signal
from PySide6.QtGui import QClipboard, QGuiApplication, QImage

from .storage import ClipItem, ClipboardStorage


class ClipboardWatcher(QObject):
    """监听系统剪贴板变化并自动持久化到 ClipboardStorage。"""

    clip_added = Signal(object)  # ClipItem

    def __init__(self, storage: ClipboardStorage, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.storage = storage
        self._clipboard: QClipboard = QGuiApplication.clipboard()
        self._ignore_until: float = 0.0
        self._last_hash: Optional[str] = None

        # 防抖定时器：部分 Windows 应用（如截图工具、Office）在一次复制时会连续触发多次 dataChanged
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(120)
        self._debounce_timer.timeout.connect(self._process_clipboard)

        self._clipboard.dataChanged.connect(self._on_data_changed)

    def copy_item_to_clipboard(self, item: ClipItem) -> bool:
        """将历史记录回写到系统剪贴板，并暂时屏蔽自身触发的重复记录。"""
        self._ignore_until = time.monotonic() + 0.9
        self._last_hash = item.content_hash

        if item.item_type == "text" and item.text_content is not None:
            self._clipboard.setText(item.text_content, QClipboard.Mode.Clipboard)
            return True

        if item.item_type == "image":
            img_path = self.storage.resolve_image_path(item)
            if img_path and img_path.exists():
                image = QImage(str(img_path))
                if not image.isNull():
                    self._clipboard.setImage(image, QClipboard.Mode.Clipboard)
                    return True
        return False

    def copy_text_to_clipboard(self, text: str) -> bool:
        """将指定文本写入系统剪贴板，并暂时屏蔽自身触发的重复记录。"""
        if not text:
            return False
        self._ignore_until = time.monotonic() + 0.9
        self._last_hash = hashlib.sha256(b"text:" + text.encode("utf-8")).hexdigest()
        self._clipboard.setText(text, QClipboard.Mode.Clipboard)
        return True

    def _on_data_changed(self) -> None:
        if time.monotonic() < self._ignore_until:
            return
        self._debounce_timer.start()

    def _process_clipboard(self) -> None:
        if time.monotonic() < self._ignore_until:
            return

        mime = self._clipboard.mimeData(QClipboard.Mode.Clipboard)
        if mime is None:
            return

        # 若同时包含非空纯文本（如从 Excel/Word/网页复制带格式文本），优先按文本保存，除非文本仅是本地图片路径
        text_candidate = self._clipboard.text(QClipboard.Mode.Clipboard) if mime.hasText() else ""
        has_meaningful_text = bool(text_candidate and text_candidate.strip())
        if has_meaningful_text:
            stripped = text_candidate.strip().lower()
            if stripped.startswith(("file://", "http://", "https://")) and stripped.endswith(
                (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
            ):
                has_meaningful_text = False

        # 检测图片（如微信截图、QQ截图、Win+Shift+S 等）
        if mime.hasImage() and not has_meaningful_text:
            image = self._clipboard.image(QClipboard.Mode.Clipboard)
            if not image.isNull() and image.width() > 0 and image.height() > 0:
                png_bytes = self._image_to_png_bytes(image)
                if png_bytes:
                    digest = hashlib.sha256(b"image:" + png_bytes).hexdigest()
                    if digest == self._last_hash:
                        return
                    self._last_hash = digest
                    item = self.storage.add_image(
                        png_bytes, image.width(), image.height()
                    )
                    if item:
                        self.clip_added.emit(item)
                    return

        # 检测纯文本
        if mime.hasText():
            text = text_candidate
            if text and text.strip():
                digest = hashlib.sha256(
                    b"text:" + text.encode("utf-8")
                ).hexdigest()
                if digest == self._last_hash:
                    return
                self._last_hash = digest
                item = self.storage.add_text(text)
                if item:
                    self.clip_added.emit(item)

    @staticmethod
    def _image_to_png_bytes(image: QImage) -> bytes:
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        ok = image.save(buf, "PNG", 90)
        buf.close()
        return bytes(buf.data()) if ok else b""
