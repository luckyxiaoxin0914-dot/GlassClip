"""主悬浮窗口：同屏实时系统监控 + 苹果风真磨砂玻璃剪贴板历史 + 无极缩放 + Alt+Z"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from typing import List, Optional

if sys.platform == "win32":
    import ctypes.wintypes

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QIcon,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .clipboard_watcher import ClipboardWatcher
from .config import ConfigManager
from .i18n import normalize_language, tr
from .icons import (
    icon_activity,
    icon_minus,
    icon_pin,
    icon_search,
    icon_sliders,
)
from .monitor_widget import SystemMonitorPanel, SystemMonitorThread
from .storage import ClipItem, ClipboardStorage
from .ui_theme import build_stylesheet, get_icon_colors
from .widgets import (
    ClipCard,
    ImagePreviewDialog,
    ResizeGripIndicator,
    TextDetailDialog,
    ToastOverlay,
    clear_thumb_cache,
)
from .win_native import (
    HOTKEY_TOGGLE_ID,
    IS_WINDOWS,
    WM_HOTKEY,
    WM_NCHITTEST,
    apply_frosted_glass,
    hit_test_resize_edges,
    is_autostart_enabled,
    register_alt_z_hotkey,
    set_autostart,
    unregister_alt_z_hotkey,
)


def create_app_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    bg_path = QPainterPath()
    bg_path.addRoundedRect(4, 4, 56, 56, 15, 15)
    p.fillPath(bg_path, QColor(0, 122, 255, 240))

    board_path = QPainterPath()
    board_path.addRoundedRect(17, 16, 30, 36, 6, 6)
    p.fillPath(board_path, QColor(255, 255, 255, 238))

    clip_path = QPainterPath()
    clip_path.addRoundedRect(24, 11, 16, 8, 3, 3)
    p.fillPath(clip_path, QColor(210, 232, 255, 255))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 122, 255, 195))
    p.drawRoundedRect(23, 27, 18, 3, 1.5, 1.5)
    p.drawRoundedRect(23, 34, 14, 3, 1.5, 1.5)
    p.drawRoundedRect(23, 41, 16, 3, 1.5, 1.5)
    p.end()
    return QIcon(pm)


class HeaderBar(QWidget):
    def __init__(self, parent_window: "GlassClipWindow") -> None:
        super().__init__(parent_window)
        self._win = parent_window
        self._drag_offset: Optional[QPoint] = None
        self.setFixedHeight(34)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
            )
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self._win.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self._win.save_window_geometry()
        super().mouseReleaseEvent(event)


class GlassClipWindow(QWidget):
    """GlassClip 一体化悬浮窗（顶部实时系统状态 + 下方无限剪贴板历史）。"""

    PAGE_SIZE = 50
    RESIZE_BORDER_PX = 7

    def __init__(
        self,
        storage: ClipboardStorage,
        config: ConfigManager,
        watcher: ClipboardWatcher,
    ) -> None:
        super().__init__()
        self.setObjectName("RootWindow")
        self.storage = storage
        self.config = config
        self.watcher = watcher

        self._glass_level: str = str(self.config.get("glass_level", "apple"))
        self._always_on_top: bool = bool(self.config.get("always_on_top", True))
        self._show_monitor: bool = bool(self.config.get("show_monitor", True))
        self._hide_after_copy: bool = bool(self.config.get("hide_after_copy", False))
        self._lang: str = normalize_language(self.config.get("language", "auto"))
        self._filter_mode: str = "all"
        self._loaded_items: List[ClipItem] = []
        self._total_matched: int = 0
        self._list_dirty: bool = False
        self._hotkey_hwnd: Optional[int] = None
        self._hotkey_ok: bool = True
        self._is_quitting: bool = False

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(150)
        self._search_timer.timeout.connect(self.reload_list)

        self._geom_save_timer = QTimer(self)
        self._geom_save_timer.setSingleShot(True)
        self._geom_save_timer.setInterval(300)
        self._geom_save_timer.timeout.connect(self.save_window_geometry)

        self._init_window_flags()
        self._build_ui()
        self._update_min_size()
        self._init_tray()
        self._apply_appearance()
        self._restore_geometry()

        self.monitor_thread = SystemMonitorThread(self.storage.data_dir, self)
        self.monitor_thread.snapshot_ready.connect(self.monitor_panel.update_snapshot)
        self.monitor_thread.set_active(self._show_monitor)
        self.monitor_thread.start()

        self.watcher.clip_added.connect(self._on_clip_added)
        self.reload_list()

    def _init_window_flags(self) -> None:
        self.setWindowTitle("GlassClip")
        self.setWindowIcon(create_app_icon())
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        if self._always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def _update_min_size(self) -> None:
        """根据顶部监控面板是否展开，动态设置合理最小尺寸，保证小窗下文字永不被压扁。"""
        if self._show_monitor:
            self.setMinimumSize(264, 340)
        else:
            self.setMinimumSize(248, 230)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.shell = QFrame(self)
        self.shell.setObjectName("GlassShell")
        outer.addWidget(self.shell)

        main_layout = QVBoxLayout(self.shell)
        main_layout.setContentsMargins(10, 6, 10, 7)
        main_layout.setSpacing(7)

        # 1. 顶部拖拽标题栏（紧凑排版，小窗下标题和徽章绝不截断/变形）
        header = HeaderBar(self)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(2, 0, 0, 0)
        h_layout.setSpacing(3)

        title = QLabel("GlassClip")
        title.setObjectName("AppTitle")
        title.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        h_layout.addWidget(title)

        self.count_badge = QLabel("0")
        self.count_badge.setObjectName("CountBadge")
        self.count_badge.setFixedHeight(18)
        self.count_badge.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.count_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count_badge.setToolTip(tr("count_badge_tip", self._lang))
        h_layout.addWidget(self.count_badge)
        h_layout.addStretch(1)

        # 系统监控面板折叠/展开开关
        self.monitor_btn = QToolButton()
        self.monitor_btn.setObjectName("IconBtn")
        self.monitor_btn.setFixedSize(24, 24)
        self.monitor_btn.setIconSize(QSize(13, 13))
        self.monitor_btn.clicked.connect(self.toggle_monitor_panel)
        h_layout.addWidget(self.monitor_btn)

        # 置顶悬浮开关
        self.top_btn = QToolButton()
        self.top_btn.setObjectName("IconBtn")
        self.top_btn.setFixedSize(24, 24)
        self.top_btn.setIconSize(QSize(13, 13))
        self.top_btn.clicked.connect(self.toggle_always_on_top)
        h_layout.addWidget(self.top_btn)

        # 控制中心菜单
        self.menu_btn = QToolButton()
        self.menu_btn.setObjectName("IconBtn")
        self.menu_btn.setFixedSize(24, 24)
        self.menu_btn.setIconSize(QSize(13, 13))
        self.menu_btn.setToolTip(tr("menu_btn_tip", self._lang))
        self.menu_btn.clicked.connect(self._open_settings_menu)
        h_layout.addWidget(self.menu_btn)

        # 隐藏到系统托盘
        self.hide_btn = QToolButton()
        self.hide_btn.setObjectName("IconBtn")
        self.hide_btn.setFixedSize(24, 24)
        self.hide_btn.setIconSize(QSize(13, 13))
        self.hide_btn.setToolTip(tr("hide_btn_tip", self._lang))
        self.hide_btn.clicked.connect(self.hide)
        h_layout.addWidget(self.hide_btn)

        main_layout.addWidget(header)

        # 2. 同屏实时系统运行状态 2x2 磨砂仪表板
        self.monitor_panel = SystemMonitorPanel(self, lang=self._lang)
        self.monitor_panel.setVisible(self._show_monitor)
        main_layout.addWidget(self.monitor_panel)

        # 3. Apple 风格半透明胶囊搜索框
        self.search_box = QFrame()
        self.search_box.setObjectName("SearchBox")
        self.search_box.setFixedHeight(30)
        sb_layout = QHBoxLayout(self.search_box)
        sb_layout.setContentsMargins(9, 1, 6, 1)
        sb_layout.setSpacing(5)

        self.search_icon_lbl = QLabel()
        self.search_icon_lbl.setFixedSize(14, 14)
        self.search_icon_lbl.setStyleSheet("background: transparent;")
        sb_layout.addWidget(self.search_icon_lbl)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText(tr("search_placeholder", self._lang))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(lambda: self._search_timer.start())
        self.search_input.installEventFilter(self)
        sb_layout.addWidget(self.search_input, 1)

        main_layout.addWidget(self.search_box)

        # 4. macOS 分段筛选栏
        seg_bar = QFrame()
        seg_bar.setObjectName("SegmentedBar")
        seg_bar.setFixedHeight(28)
        seg_layout = QHBoxLayout(seg_bar)
        seg_layout.setContentsMargins(2, 2, 2, 2)
        seg_layout.setSpacing(2)

        self._seg_buttons: dict[str, QPushButton] = {}
        for mode, key in (
            ("all", "seg_all"),
            ("pinned", "seg_pinned"),
            ("text", "seg_text"),
            ("image", "seg_image"),
        ):
            btn = QPushButton(tr(key, self._lang))
            btn.setObjectName("SegBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, m=mode: self._set_filter(m))
            seg_layout.addWidget(btn, 1)
            self._seg_buttons[mode] = btn

        main_layout.addWidget(seg_bar)
        self._refresh_seg_styles()

        # 5. 历史记录滚动列表（缩放时由列表区域伸缩，绝不压扁上方监控卡片）
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("ClipScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setMinimumHeight(68)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.verticalScrollBar().valueChanged.connect(
            self._on_scroll_changed
        )

        self.list_container = QWidget()
        self.list_container.setObjectName("ClipListContainer")
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 2, 2, 4)
        self.list_layout.setSpacing(7)
        self.list_layout.addStretch(1)

        self.scroll_area.setWidget(self.list_container)
        main_layout.addWidget(self.scroll_area, 1)

        # 6. 极简底栏 + 右下角无极缩放指示
        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 0, 0)
        footer.setSpacing(4)

        self.footer_hint = QLabel(tr("footer_hotkey_ok", self._lang))
        self.footer_hint.setObjectName("FooterHint")
        footer.addWidget(self.footer_hint, 1)

        self.resize_grip = ResizeGripIndicator(self)
        footer.addWidget(self.resize_grip, 0, Qt.AlignmentFlag.AlignRight)
        main_layout.addLayout(footer)

        self.toast = ToastOverlay(self)

    def eventFilter(self, obj, event) -> bool:
        if obj is self.search_input:
            if event.type() == QEvent.Type.FocusIn:
                self.search_box.setProperty("focused", "true")
                self.search_box.style().unpolish(self.search_box)
                self.search_box.style().polish(self.search_box)
            elif event.type() == QEvent.Type.FocusOut:
                self.search_box.setProperty("focused", "false")
                self.search_box.style().unpolish(self.search_box)
                self.search_box.style().polish(self.search_box)
        return super().eventFilter(obj, event)

    def _init_tray(self) -> None:
        self.tray = QSystemTrayIcon(create_app_icon(), self)
        self.tray.setToolTip(tr("tray_tooltip", self._lang))

        menu = QMenu()
        self.tray_toggle_action = QAction(tr("tray_toggle", self._lang), self)
        self.tray_toggle_action.triggered.connect(self.toggle_visibility)
        menu.addAction(self.tray_toggle_action)

        self.tray_monitor_action = QAction(tr("tray_monitor", self._lang), self)
        self.tray_monitor_action.setCheckable(True)
        self.tray_monitor_action.setChecked(self._show_monitor)
        self.tray_monitor_action.triggered.connect(self.toggle_monitor_panel)
        menu.addAction(self.tray_monitor_action)

        self.tray_top_action = QAction(tr("tray_top", self._lang), self)
        self.tray_top_action.setCheckable(True)
        self.tray_top_action.setChecked(self._always_on_top)
        self.tray_top_action.triggered.connect(self.toggle_always_on_top)
        menu.addAction(self.tray_top_action)

        self.tray_autostart_action = QAction(tr("tray_autostart", self._lang), self)
        self.tray_autostart_action.setCheckable(True)
        self.tray_autostart_action.setChecked(is_autostart_enabled())
        self.tray_autostart_action.triggered.connect(self._toggle_autostart)
        menu.addAction(self.tray_autostart_action)

        self.tray_hide_after_copy_action = QAction(tr("tray_hide_after_copy", self._lang), self)
        self.tray_hide_after_copy_action.setCheckable(True)
        self.tray_hide_after_copy_action.setChecked(self._hide_after_copy)
        self.tray_hide_after_copy_action.triggered.connect(self.toggle_hide_after_copy)
        menu.addAction(self.tray_hide_after_copy_action)

        self.tray_lang_menu = menu.addMenu(tr("menu_language", self._lang))
        tray_lang_grp = QActionGroup(self.tray_lang_menu)
        tray_lang_grp.setExclusive(True)
        self.tray_lang_zh_action = QAction(tr("lang_zh", self._lang), self.tray_lang_menu)
        self.tray_lang_zh_action.setCheckable(True)
        self.tray_lang_zh_action.setChecked(self._lang == "zh")
        self.tray_lang_zh_action.triggered.connect(lambda: self.set_language("zh"))
        tray_lang_grp.addAction(self.tray_lang_zh_action)
        self.tray_lang_menu.addAction(self.tray_lang_zh_action)

        self.tray_lang_en_action = QAction(tr("lang_en", self._lang), self.tray_lang_menu)
        self.tray_lang_en_action.setCheckable(True)
        self.tray_lang_en_action.setChecked(self._lang == "en")
        self.tray_lang_en_action.triggered.connect(lambda: self.set_language("en"))
        tray_lang_grp.addAction(self.tray_lang_en_action)
        self.tray_lang_menu.addAction(self.tray_lang_en_action)

        self.tray_clear_action = QAction(tr("tray_clear_unpinned", self._lang), self)
        self.tray_clear_action.triggered.connect(self.clear_unpinned_history)
        menu.addAction(self.tray_clear_action)

        self.tray_dir_action = QAction(tr("tray_open_dir", self._lang), self)
        self.tray_dir_action.triggered.connect(self._open_data_dir)
        menu.addAction(self.tray_dir_action)

        menu.addSeparator()
        self.tray_quit_action = QAction(tr("tray_quit", self._lang), self)
        self.tray_quit_action.triggered.connect(self.quit_app)
        menu.addAction(self.tray_quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._apply_native_effects()
        self._ensure_hotkey_registered()
        if hasattr(self, "monitor_thread"):
            self.monitor_thread.set_active(self._show_monitor)
        self._sync_list_on_show()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        if hasattr(self, "monitor_thread"):
            self.monitor_thread.set_active(False)

    def _apply_native_effects(self) -> None:
        if not IS_WINDOWS:
            return
        hwnd = int(self.winId())
        apply_frosted_glass(
            hwnd,
            glass_level=self._glass_level,
        )

    def _ensure_hotkey_registered(self) -> None:
        if not IS_WINDOWS:
            return
        hwnd = int(self.winId())
        if self._hotkey_hwnd == hwnd:
            return
        if self._hotkey_hwnd is not None:
            unregister_alt_z_hotkey(self._hotkey_hwnd)
            self._hotkey_hwnd = None

        if register_alt_z_hotkey(hwnd):
            self._hotkey_hwnd = hwnd
            self._hotkey_ok = True
            self.footer_hint.setText(tr("footer_hotkey_ok", self._lang))
        else:
            self._hotkey_ok = False
            self.footer_hint.setText(tr("footer_hotkey_conflict", self._lang))

    def nativeEvent(self, eventType, message):
        if IS_WINDOWS and eventType == b"windows_generic_MSG":
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_TOGGLE_ID:
                    self.toggle_visibility()
                    return True, 0
                if msg.message == WM_NCHITTEST:
                    hit = hit_test_resize_edges(
                        int(self.winId()),
                        int(msg.lParam),
                        border_px=self.RESIZE_BORDER_PX,
                    )
                    if hit is not None:
                        return True, hit
            except Exception:
                pass
        return super().nativeEvent(eventType, message)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._geom_save_timer.start()

    def _restore_geometry(self) -> None:
        w = max(self.minimumWidth(), int(self.config.get("window_width", 318)))
        h = max(self.minimumHeight(), int(self.config.get("window_height", 540)))
        x = self.config.get("window_x")
        y = self.config.get("window_y")

        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        if x is None or y is None:
            x = avail.right() - w - 24
            y = avail.top() + max(36, (avail.height() - h) // 4)
        else:
            x = int(x)
            y = int(y)
            matched_screen = None
            target_rect = QRect(x, y, w, h)
            for s in QApplication.screens():
                if s.availableGeometry().intersects(target_rect):
                    matched_screen = s
                    break
            if matched_screen is None:
                x = avail.right() - w - 24
                y = avail.top() + 48
            else:
                scr_avail = matched_screen.availableGeometry()
                max_x = max(scr_avail.left(), scr_avail.right() - min(w, scr_avail.width()) + 1)
                max_y = max(scr_avail.top(), scr_avail.bottom() - 40)
                x = max(scr_avail.left(), min(x, max_x))
                y = max(scr_avail.top(), min(y, max_y))

        self.setGeometry(x, y, w, h)

    def save_window_geometry(self) -> None:
        g = self.geometry()
        self.config.set("window_x", g.x(), auto_save=False)
        self.config.set("window_y", g.y(), auto_save=False)
        self.config.set("window_width", g.width(), auto_save=False)
        self.config.set("window_height", g.height(), auto_save=True)

    def _apply_appearance(self) -> None:
        self.setStyleSheet(build_stylesheet(self._glass_level))
        colors = get_icon_colors()

        self.menu_btn.setIcon(icon_sliders(colors["normal"]))
        self.hide_btn.setIcon(icon_minus(colors["normal"]))
        self.search_icon_lbl.setPixmap(icon_search(colors["muted"]).pixmap(14, 14))

        self._update_top_button_ui()
        self._update_monitor_button_ui()
        self._apply_native_effects()

    def toggle_monitor_panel(self) -> None:
        self._show_monitor = not self._show_monitor
        self.config.set("show_monitor", self._show_monitor)
        self.monitor_panel.setVisible(self._show_monitor)
        self._update_min_size()
        if self._show_monitor and self.height() < self.minimumHeight():
            self.resize(max(self.width(), self.minimumWidth()), self.minimumHeight())
        self._update_monitor_button_ui()
        self.tray_monitor_action.setChecked(self._show_monitor)
        if hasattr(self, "monitor_thread"):
            self.monitor_thread.set_active(self.isVisible() and self._show_monitor)

    def _update_monitor_button_ui(self) -> None:
        colors = get_icon_colors()
        self.monitor_btn.setIcon(
            icon_activity(colors["active"] if self._show_monitor else colors["normal"])
        )
        self.monitor_btn.setProperty("active", "true" if self._show_monitor else "false")
        self.monitor_btn.style().unpolish(self.monitor_btn)
        self.monitor_btn.style().polish(self.monitor_btn)
        self.monitor_btn.setToolTip(
            tr("tip_monitor_hide", self._lang)
            if self._show_monitor
            else tr("tip_monitor_show", self._lang)
        )

    def set_glass_level(self, level: str) -> None:
        if level == self._glass_level:
            return
        self._glass_level = level
        self.config.set("glass_level", level)
        self._apply_appearance()
        label_keys = {
            "clear": "glass_clear_short",
            "apple": "glass_apple_short",
            "frosted": "glass_frosted_short",
        }
        label = tr(label_keys[level], self._lang) if level in label_keys else level
        self.toast.show_message(tr("toast_glass_switched", self._lang, label=label))

    def set_language(self, lang: str) -> None:
        normalized = normalize_language(lang)
        if normalized == self._lang:
            return
        self._lang = normalized
        self.config.set("language", self._lang)
        self._apply_language()
        self.toast.show_message(tr("toast_lang_switched", self._lang))

    def _apply_language(self) -> None:
        self.count_badge.setToolTip(tr("count_badge_tip", self._lang))
        self.menu_btn.setToolTip(tr("menu_btn_tip", self._lang))
        self.hide_btn.setToolTip(tr("hide_btn_tip", self._lang))
        self.search_input.setPlaceholderText(tr("search_placeholder", self._lang))

        seg_keys = {
            "all": "seg_all",
            "pinned": "seg_pinned",
            "text": "seg_text",
            "image": "seg_image",
        }
        for mode, btn in self._seg_buttons.items():
            btn.setText(tr(seg_keys[mode], self._lang))

        self.footer_hint.setText(
            tr("footer_hotkey_ok" if self._hotkey_ok else "footer_hotkey_conflict", self._lang)
        )

        self._update_monitor_button_ui()
        self._update_top_button_ui()
        self.monitor_panel.set_language(self._lang)

        self.tray.setToolTip(tr("tray_tooltip", self._lang))
        self.tray_toggle_action.setText(tr("tray_toggle", self._lang))
        self.tray_monitor_action.setText(tr("tray_monitor", self._lang))
        self.tray_top_action.setText(tr("tray_top", self._lang))
        self.tray_autostart_action.setText(tr("tray_autostart", self._lang))
        self.tray_hide_after_copy_action.setText(tr("tray_hide_after_copy", self._lang))
        self.tray_lang_menu.setTitle(tr("menu_language", self._lang))
        self.tray_lang_zh_action.setChecked(self._lang == "zh")
        self.tray_lang_en_action.setChecked(self._lang == "en")
        self.tray_clear_action.setText(tr("tray_clear_unpinned", self._lang))
        self.tray_dir_action.setText(tr("tray_open_dir", self._lang))
        self.tray_quit_action.setText(tr("tray_quit", self._lang))

        self.reload_list()

    def toggle_always_on_top(self) -> None:
        self._always_on_top = not self._always_on_top
        self.config.set("always_on_top", self._always_on_top)
        was_visible = self.isVisible()
        if self._hotkey_hwnd is not None:
            unregister_alt_z_hotkey(self._hotkey_hwnd)
            self._hotkey_hwnd = None
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._always_on_top)
        if was_visible:
            self.show()
            self._apply_native_effects()
        else:
            self.winId()
        self._ensure_hotkey_registered()
        self._update_top_button_ui()
        self.tray_top_action.setChecked(self._always_on_top)
        self.toast.show_message(
            tr("toast_top_on" if self._always_on_top else "toast_top_off", self._lang)
        )

    def _update_top_button_ui(self) -> None:
        colors = get_icon_colors()
        self.top_btn.setIcon(
            icon_pin(
                colors["active"] if self._always_on_top else colors["normal"],
                filled=self._always_on_top,
            )
        )
        self.top_btn.setProperty("active", "true" if self._always_on_top else "false")
        self.top_btn.style().unpolish(self.top_btn)
        self.top_btn.style().polish(self.top_btn)
        self.top_btn.setToolTip(
            tr("tip_top_on" if self._always_on_top else "tip_top_off", self._lang)
        )

    def _open_settings_menu(self) -> None:
        menu = QMenu(self)

        glass_menu = menu.addMenu(tr("menu_glass_level", self._lang))
        grp = QActionGroup(glass_menu)
        grp.setExclusive(True)
        for level, key in (
            ("clear", "glass_clear"),
            ("apple", "glass_apple"),
            ("frosted", "glass_frosted"),
        ):
            act = QAction(tr(key, self._lang), glass_menu)
            act.setCheckable(True)
            act.setChecked(self._glass_level == level)
            act.triggered.connect(lambda checked=False, lv=level: self.set_glass_level(lv))
            grp.addAction(act)
            glass_menu.addAction(act)

        lang_menu = menu.addMenu(tr("menu_language", self._lang))
        lang_grp = QActionGroup(lang_menu)
        lang_grp.setExclusive(True)
        for code, key in (("zh", "lang_zh"), ("en", "lang_en")):
            act = QAction(tr(key, self._lang), lang_menu)
            act.setCheckable(True)
            act.setChecked(self._lang == code)
            act.triggered.connect(lambda checked=False, c=code: self.set_language(c))
            lang_grp.addAction(act)
            lang_menu.addAction(act)

        menu.addSeparator()

        mon_act = QAction(tr("menu_show_monitor", self._lang), self)
        mon_act.setCheckable(True)
        mon_act.setChecked(self._show_monitor)
        mon_act.triggered.connect(self.toggle_monitor_panel)
        menu.addAction(mon_act)

        autostart_act = QAction(tr("menu_autostart", self._lang), self)
        autostart_act.setCheckable(True)
        autostart_act.setChecked(is_autostart_enabled())
        autostart_act.triggered.connect(self._toggle_autostart)
        menu.addAction(autostart_act)

        top_act = QAction(tr("menu_always_on_top", self._lang), self)
        top_act.setCheckable(True)
        top_act.setChecked(self._always_on_top)
        top_act.triggered.connect(self.toggle_always_on_top)
        menu.addAction(top_act)

        hide_copy_act = QAction(tr("menu_hide_after_copy", self._lang), self)
        hide_copy_act.setCheckable(True)
        hide_copy_act.setChecked(self._hide_after_copy)
        hide_copy_act.triggered.connect(self.toggle_hide_after_copy)
        menu.addAction(hide_copy_act)

        menu.addSeparator()
        clear_act = QAction(tr("menu_clear_unpinned", self._lang), self)
        clear_act.triggered.connect(self.clear_unpinned_history)
        menu.addAction(clear_act)

        dir_act = QAction(tr("menu_open_data_dir", self._lang), self)
        dir_act.triggered.connect(self._open_data_dir)
        menu.addAction(dir_act)

        menu.addSeparator()
        quit_act = QAction(tr("menu_quit", self._lang), self)
        quit_act.triggered.connect(self.quit_app)
        menu.addAction(quit_act)

        pos = self.menu_btn.mapToGlobal(QPoint(0, self.menu_btn.height() + 4))
        menu.exec(pos)

    def _toggle_autostart(self, checked: bool) -> None:
        ok, msg = set_autostart(checked, lang=self._lang)
        actual = is_autostart_enabled()
        self.config.set("autostart_enabled", actual)
        self.tray_autostart_action.setChecked(actual)
        self.toast.show_message(msg if ok else f"⚠ {msg}")

    def _open_data_dir(self) -> None:
        data_dir = str(self.storage.data_dir)
        if IS_WINDOWS:
            os.startfile(data_dir)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", data_dir])
        else:
            subprocess.Popen(["xdg-open", data_dir])

    def _set_filter(self, mode: str) -> None:
        if mode == self._filter_mode:
            return
        self._filter_mode = mode
        self._refresh_seg_styles()
        self.reload_list()

    def _refresh_seg_styles(self) -> None:
        for mode, btn in self._seg_buttons.items():
            btn.setProperty("active", "true" if mode == self._filter_mode else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _clear_list_widgets(self) -> None:
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def reload_list(self) -> None:
        self._list_dirty = False
        self.list_container.setUpdatesEnabled(False)
        try:
            self._clear_list_widgets()
            self._loaded_items = []
            self._load_next_page()
            self._update_total_badge()
        finally:
            self.list_container.setUpdatesEnabled(True)

    def _sync_list_on_show(self) -> None:
        if self._list_dirty:
            self.reload_list()
            return
        for i in range(self.list_layout.count() - 1):
            w = self.list_layout.itemAt(i).widget()
            if isinstance(w, ClipCard):
                w.refresh_time_label()

    def _load_next_page(self) -> None:
        offset = len(self._loaded_items)
        items, total = self.storage.query(
            search=self.search_input.text(),
            filter_mode=self._filter_mode,
            limit=self.PAGE_SIZE,
            offset=offset,
        )
        self._total_matched = total

        self.list_container.setUpdatesEnabled(False)
        try:
            if offset == 0 and not items:
                empty = QLabel(
                    tr("empty_no_items", self._lang)
                    if not self.search_input.text().strip()
                    else tr("empty_no_search", self._lang)
                )
                empty.setObjectName("EmptyLabel")
                empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
                empty.setContentsMargins(12, 24, 12, 24)
                self.list_layout.insertWidget(0, empty)
                return

            for clip in items:
                self._loaded_items.append(clip)
                img_path = self.storage.resolve_image_path(clip)
                card = ClipCard(
                    clip,
                    image_path=img_path,
                    lang=self._lang,
                    parent=self.list_container,
                )
                card.clicked_copy.connect(self._on_card_copy)
                card.clicked_pin.connect(self._on_card_pin)
                card.clicked_delete.connect(self._on_card_delete)
                card.clicked_preview.connect(self._on_card_preview)
                card.clicked_edit_text.connect(self._on_card_edit_text)
                self.list_layout.insertWidget(self.list_layout.count() - 1, card)
        finally:
            self.list_container.setUpdatesEnabled(True)

    def _on_scroll_changed(self, value: int) -> None:
        sb = self.scroll_area.verticalScrollBar()
        if (
            sb.maximum() > 0
            and value >= sb.maximum() - 120
            and len(self._loaded_items) < self._total_matched
        ):
            self._load_next_page()

    def _update_total_badge(self) -> None:
        total_all = self.storage.count_all()
        self.count_badge.setText(str(total_all))

    def _on_clip_added(self, _item: ClipItem) -> None:
        if self.isVisible() and not self.isMinimized():
            self.reload_list()
        else:
            self._list_dirty = True
            self._update_total_badge()

    def toggle_hide_after_copy(self) -> None:
        self._hide_after_copy = not self._hide_after_copy
        self.config.set("hide_after_copy", self._hide_after_copy)
        self.tray_hide_after_copy_action.setChecked(self._hide_after_copy)
        self.toast.show_message(
            tr("toast_hide_copy_on" if self._hide_after_copy else "toast_hide_copy_off", self._lang)
        )

    def clear_unpinned_history(self) -> None:
        unpinned_count = self.storage.count_unpinned()
        if unpinned_count == 0:
            self.toast.show_message(tr("toast_no_unpinned", self._lang))
            return

        reply = QMessageBox.question(
            self,
            tr("confirm_clear_title", self._lang),
            tr("confirm_clear_body", self._lang, count=unpinned_count),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        deleted = self.storage.clear_unpinned()
        clear_thumb_cache()
        self.reload_list()
        self.toast.show_message(tr("toast_cleared_count", self._lang, count=deleted))

    def _on_card_copy(self, item: ClipItem) -> None:
        ok = self.watcher.copy_item_to_clipboard(item)
        if ok:
            if self._hide_after_copy:
                self.hide()
            else:
                self.toast.show_message(tr("toast_copied", self._lang))
        else:
            self.toast.show_message(tr("toast_copy_failed", self._lang))

    def _on_card_pin(self, clip_id: int) -> None:
        new_state = self.storage.toggle_pin(clip_id)
        if new_state is not None:
            self.reload_list()
            self.toast.show_message(
                tr("toast_pinned" if new_state else "toast_unpinned", self._lang)
            )

    def _on_card_delete(self, clip_id: int) -> None:
        if self.storage.delete_item(clip_id):
            self.reload_list()
            self.toast.show_message(tr("toast_deleted", self._lang))

    def _on_card_preview(self, item: ClipItem) -> None:
        img_path = self.storage.resolve_image_path(item)
        if img_path and img_path.exists():
            dlg = ImagePreviewDialog(img_path, self, lang=self._lang)
            dlg.exec()

    def _on_card_edit_text(self, item: ClipItem) -> None:
        latest = self.storage.get_by_id(item.id) or item

        def _save_text(clip_id: int, new_text: str) -> tuple[bool, str]:
            updated, status = self.storage.update_text(clip_id, new_text, lang=self._lang)
            if status == "unchanged":
                return True, ""
            if updated is not None:
                self.reload_list()
                self.toast.show_message(tr("toast_saved", self._lang))
                return True, ""
            return False, status

        def _copy_text(text: str) -> None:
            self.watcher.copy_text_to_clipboard(text)

        dlg = TextDetailDialog(
            latest,
            on_save=_save_text,
            on_copy=_copy_text,
            lang=self._lang,
            parent=self,
        )
        dlg.exec()

    def toggle_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()
            self._apply_native_effects()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_visibility()

    def closeEvent(self, event) -> None:
        if not self._is_quitting:
            event.ignore()
            self.hide()
            return
        self.save_window_geometry()
        if hasattr(self, "monitor_thread") and self.monitor_thread.isRunning():
            self.monitor_thread.stop()
        if self._hotkey_hwnd is not None:
            unregister_alt_z_hotkey(self._hotkey_hwnd)
            self._hotkey_hwnd = None
        self.tray.hide()
        self.storage.close()
        super().closeEvent(event)

    def quit_app(self) -> None:
        self._is_quitting = True
        self.close()
        QApplication.quit()
