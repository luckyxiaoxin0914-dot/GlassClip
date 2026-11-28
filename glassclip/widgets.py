"""苹果风格磨砂卡片组件、图片预览弹窗与顶部提示气泡"""

from __future__ import annotations

import datetime
from collections import OrderedDict
from pathlib import Path
from typing import Callable, Optional, Tuple

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .icons import icon_close, icon_expand, icon_pin
from .storage import ClipItem
from .ui_theme import get_icon_colors


def format_relative_time(ts: float, lang: str = "zh") -> str:
    now = datetime.datetime.now()
    dt = datetime.datetime.fromtimestamp(ts)
    delta = (now - dt).total_seconds()

    if lang == "en":
        if delta < 60:
            return "Just now"
        if delta < 3600:
            return f"{int(delta // 60)}m ago"
        if dt.date() == now.date():
            return dt.strftime("Today %H:%M")
        if (now.date() - dt.date()).days == 1:
            return dt.strftime("Yesterday %H:%M")
        if dt.year == now.year:
            return dt.strftime("%b %d %H:%M")
        return dt.strftime("%Y-%m-%d")

    if delta < 60:
        return "刚刚"
    if delta < 3600:
        return f"{int(delta // 60)} 分钟前"
    if dt.date() == now.date():
        return dt.strftime("今天 %H:%M")
    if (now.date() - dt.date()).days == 1:
        return dt.strftime("昨天 %H:%M")
    if dt.year == now.year:
        return dt.strftime("%m-%d %H:%M")
    return dt.strftime("%Y-%m-%d")


def format_byte_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def make_rounded_pixmap(pixmap: QPixmap, max_w: int, max_h: int, radius: int = 8) -> QPixmap:
    scaled = pixmap.scaled(
        max_w,
        max_h,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    out = QPixmap(scaled.size())
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, scaled.width(), scaled.height(), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, scaled)
    painter.end()
    return out


_THUMB_CACHE: "OrderedDict[Tuple[str, int], QPixmap]" = OrderedDict()
_THUMB_CACHE_MAX = 120


def _get_cached_thumbnail(image_path: Path) -> Optional[QPixmap]:
    if not image_path.exists():
        return None
    try:
        mtime_ns = image_path.stat().st_mtime_ns
    except OSError:
        mtime_ns = 0
    cache_key = (str(image_path), mtime_ns)
    cached = _THUMB_CACHE.get(cache_key)
    if cached is not None:
        _THUMB_CACHE.move_to_end(cache_key)
        return cached

    pm = QPixmap(str(image_path))
    if pm.isNull():
        return None
    thumb = make_rounded_pixmap(pm, 215, 94, radius=8)
    _THUMB_CACHE[cache_key] = thumb
    while len(_THUMB_CACHE) > _THUMB_CACHE_MAX:
        _THUMB_CACHE.popitem(last=False)
    return thumb


def clear_thumb_cache() -> None:
    """清空内存中的图片缩略图缓存。"""
    _THUMB_CACHE.clear()


class ClipCard(QFrame):
    """半透明磨砂剪贴板卡片（矢量操作图标 + 单击复制 + 右键菜单）。"""

    clicked_copy = Signal(object)
    clicked_pin = Signal(int)
    clicked_delete = Signal(int)
    clicked_preview = Signal(object)
    clicked_edit_text = Signal(object)

    def __init__(
        self,
        item: ClipItem,
        image_path: Optional[Path] = None,
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.item = item
        self.image_path = image_path
        self.lang = lang
        self._is_long_text = False
        self.setObjectName("ClipCard")
        self.setProperty("pinned", "true" if item.is_pinned else "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self._build_ui()

    def _build_ui(self) -> None:
        colors = get_icon_colors()

        root = QVBoxLayout(self)
        root.setContentsMargins(11, 9, 8, 8)
        root.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(7)

        if self.item.item_type == "image":
            content_widget = self._build_image_preview()
        else:
            content_widget = self._build_text_preview()

        top_row.addWidget(content_widget, 1)

        actions_col = QVBoxLayout()
        actions_col.setContentsMargins(0, 0, 0, 0)
        actions_col.setSpacing(2)

        self.pin_btn = QToolButton()
        self.pin_btn.setObjectName("CardPinBtn")
        self.pin_btn.setIcon(
            icon_pin(
                colors["pin_active"] if self.item.is_pinned else colors["muted"],
                filled=self.item.is_pinned,
            )
        )
        self.pin_btn.setIconSize(QSize(13, 13))
        self.pin_btn.setToolTip(
            tr("card_unpin", self.lang) if self.item.is_pinned else tr("card_pin", self.lang)
        )
        self.pin_btn.setFixedSize(22, 22)
        self.pin_btn.clicked.connect(lambda: self.clicked_pin.emit(self.item.id))
        actions_col.addWidget(self.pin_btn)

        if self.item.item_type == "image":
            zoom_btn = QToolButton()
            zoom_btn.setObjectName("CardActionBtn")
            zoom_btn.setIcon(icon_expand(colors["muted"]))
            zoom_btn.setIconSize(QSize(13, 13))
            zoom_btn.setToolTip(tr("card_view_image", self.lang))
            zoom_btn.setFixedSize(22, 22)
            zoom_btn.clicked.connect(lambda: self.clicked_preview.emit(self.item))
            actions_col.addWidget(zoom_btn)
        elif self._is_long_text:
            expand_btn = QToolButton()
            expand_btn.setObjectName("CardActionBtn")
            expand_btn.setIcon(icon_expand(colors["muted"]))
            expand_btn.setIconSize(QSize(13, 13))
            expand_btn.setToolTip(tr("card_edit_text", self.lang))
            expand_btn.setFixedSize(22, 22)
            expand_btn.clicked.connect(lambda: self.clicked_edit_text.emit(self.item))
            actions_col.addWidget(expand_btn)

        del_btn = QToolButton()
        del_btn.setObjectName("CardActionBtn")
        del_btn.setIcon(icon_close(colors["muted"]))
        del_btn.setIconSize(QSize(12, 12))
        del_btn.setToolTip(tr("card_delete", self.lang))
        del_btn.setFixedSize(22, 22)
        del_btn.clicked.connect(lambda: self.clicked_delete.emit(self.item.id))
        actions_col.addWidget(del_btn)
        actions_col.addStretch(1)

        top_row.addLayout(actions_col)
        root.addLayout(top_row)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(6)

        if self.item.is_pinned:
            pin_tag = QLabel(tr("card_pinned_tag", self.lang))
            pin_tag.setObjectName("PinTag")
            meta_row.addWidget(pin_tag)

        if self.item.item_type == "image":
            detail = tr(
                "card_image_meta",
                self.lang,
                w=self.item.image_width,
                h=self.item.image_height,
                size=format_byte_size(self.item.byte_size),
            )
        else:
            char_len = len(self.item.text_content or "")
            detail = tr("card_text_meta", self.lang, chars=char_len)

        self._meta_detail = detail
        self._meta_label = QLabel(
            f"{detail} · {format_relative_time(self.item.updated_at, self.lang)}"
        )
        self._meta_label.setObjectName("CardMeta")
        meta_row.addWidget(self._meta_label, 1)
        root.addLayout(meta_row)

    def refresh_time_label(self) -> None:
        self._meta_label.setText(
            f"{self._meta_detail} · {format_relative_time(self.item.updated_at, self.lang)}"
        )

    def _build_text_preview(self) -> QLabel:
        raw = self.item.text_content or ""
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        preview = "\n".join(lines[:3])
        self._is_long_text = len(lines) > 3 or len(preview) > 145
        if len(preview) > 145:
            preview = preview[:143] + "…"
        elif len(lines) > 3:
            preview += " …"

        label = QLabel(preview)
        label.setObjectName("CardText")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        label.setToolTip(raw[:600] + ("…" if len(raw) > 600 else ""))
        return label

    def _build_image_preview(self) -> QLabel:
        label = QLabel()
        label.setObjectName("ImageThumb")
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if self.image_path:
            thumb = _get_cached_thumbnail(self.image_path)
            if thumb is not None:
                label.setPixmap(thumb)
                return label
        label.setText(tr("card_image_missing", self.lang))
        label.setObjectName("CardMeta")
        return label

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked_copy.emit(self.item)
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
        super().mouseReleaseEvent(event)

    def _show_context_menu(self, global_pos) -> None:
        menu = QMenu(self)
        act_copy = menu.addAction(tr("ctx_copy", self.lang))
        act_pin = menu.addAction(
            tr("card_unpin", self.lang) if self.item.is_pinned else tr("card_pin", self.lang)
        )
        act_preview = None
        act_edit_text = None
        if self.item.item_type == "image":
            act_preview = menu.addAction(tr("card_view_image", self.lang))
        else:
            act_edit_text = menu.addAction(tr("card_edit_text", self.lang))
        menu.addSeparator()
        act_del = menu.addAction(tr("card_delete", self.lang))

        chosen = menu.exec(global_pos)
        if chosen == act_copy:
            self.clicked_copy.emit(self.item)
        elif chosen == act_pin:
            self.clicked_pin.emit(self.item.id)
        elif act_preview and chosen == act_preview:
            self.clicked_preview.emit(self.item)
        elif act_edit_text and chosen == act_edit_text:
            self.clicked_edit_text.emit(self.item)
        elif chosen == act_del:
            self.clicked_delete.emit(self.item.id)


class ImagePreviewDialog(QDialog):
    """简洁大图预览窗口。"""

    def __init__(
        self, image_path: Path, parent: QWidget | None = None, lang: str = "zh"
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("dlg_img_title", lang))
        self.resize(680, 500)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)

        img_label = QLabel()
        img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pm = QPixmap(str(image_path))
        if not pm.isNull():
            if pm.width() > 1200 or pm.height() > 900:
                pm = pm.scaled(
                    1200,
                    900,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            img_label.setPixmap(pm)
        else:
            img_label.setText(tr("dlg_img_failed", lang))

        scroll.setWidget(img_label)
        layout.addWidget(scroll, 1)

        close_btn = QPushButton(tr("dlg_close", lang))
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)


class TextDetailDialog(QDialog):
    """长文本查看、实时统计、复制与快捷编辑弹窗。"""

    def __init__(
        self,
        item: ClipItem,
        on_save: Callable[[int, str], Tuple[bool, str]],
        on_copy: Callable[[str], None],
        lang: str = "zh",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._item = item
        self._on_save = on_save
        self._on_copy = on_copy
        self._lang = lang

        self.setWindowTitle(tr("dlg_text_title", self._lang))
        self.resize(560, 420)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(10)

        self.editor = QPlainTextEdit(self)
        self.editor.setPlainText(item.text_content or "")
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.editor.setStyleSheet(
            "QPlainTextEdit {"
            "  background-color: #FFFFFF;"
            "  color: #14161D;"
            "  border: 1px solid #D0D7E2;"
            "  border-radius: 8px;"
            "  padding: 8px;"
            "  font-family: 'Segoe UI Variable Text', 'Microsoft YaHei UI', Consolas, sans-serif;"
            "  font-size: 13px;"
            "}"
        )
        layout.addWidget(self.editor, 1)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(8)

        self._stats_lbl = QLabel(self)
        self._stats_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        bottom.addWidget(self._stats_lbl)
        bottom.addStretch(1)

        self._copy_btn = QPushButton(tr("dlg_copy_all", self._lang), self)
        self._copy_btn.clicked.connect(self._handle_copy)
        bottom.addWidget(self._copy_btn)

        save_btn = QPushButton(tr("dlg_save", self._lang), self)
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._handle_save)
        bottom.addWidget(save_btn)

        close_btn = QPushButton(tr("dlg_close", self._lang), self)
        close_btn.clicked.connect(self.reject)
        bottom.addWidget(close_btn)

        layout.addLayout(bottom)

        self.editor.textChanged.connect(self._update_stats)
        self._update_stats()

    def _update_stats(self) -> None:
        txt = self.editor.toPlainText()
        lines = txt.count("\n") + 1 if txt else 0
        self._stats_lbl.setText(tr("dlg_text_stats", self._lang, chars=len(txt), lines=lines))

    def _handle_copy(self) -> None:
        txt = self.editor.toPlainText()
        if not txt:
            return
        self._on_copy(txt)
        self._copy_btn.setText(tr("dlg_copied_btn", self._lang))
        QTimer.singleShot(1200, lambda: self._copy_btn.setText(tr("dlg_copy_all", self._lang)))

    def _handle_save(self) -> None:
        ok, msg = self._on_save(self._item.id, self.editor.toPlainText())
        if ok:
            self.accept()
        else:
            QMessageBox.warning(self, tr("dlg_save_warn_title", self._lang), msg)


class ToastOverlay(QLabel):
    """底部磨砂胶囊轻提示。"""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("ToastLabel")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(1300)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str) -> None:
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        if p:
            x = max(12, (p.width() - self.width()) // 2)
            y = max(12, p.height() - self.height() - 32)
            self.move(x, y)
        self.raise_()
        self.show()
        self._timer.start()


class ResizeGripIndicator(QWidget):
    """右下角极简缩放纹理指示。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(14, 14)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(20, 24, 34, 78))
        painter.drawLine(5, 12, 12, 5)
        painter.drawLine(9, 12, 12, 9)
        painter.end()
