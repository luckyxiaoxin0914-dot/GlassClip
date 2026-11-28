"""苹果磨砂玻璃风格 2×2 实时系统监控仪表板组件（CPU / GPU / 内存 / 网络）"""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .sys_monitor import (
    SystemMonitorEngine,
    SystemSnapshot,
    format_speed,
    format_traffic,
)


def _bar_level(percent: float) -> str:
    if percent >= 85.0:
        return "high"
    if percent >= 65.0:
        return "mid"
    return "normal"


class SystemMonitorThread(QThread):
    """独立后台采集线程（前台 1.2s 采样，隐藏或折叠时自动降频至 5s 仅统计今日流量）。"""

    snapshot_ready = Signal(object)

    def __init__(self, data_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data_dir = data_dir
        self._running = True
        self._active = True
        self._wake_event = threading.Event()
        self._engine: SystemMonitorEngine | None = None

    def set_active(self, active: bool) -> None:
        was_active = self._active
        self._active = bool(active)
        if self._active and not was_active:
            self._wake_event.set()

    def request_immediate_sample(self) -> None:
        self._wake_event.set()

    def run(self) -> None:
        self._engine = SystemMonitorEngine(self._data_dir)
        while self._running:
            is_active = self._active
            try:
                if is_active:
                    snap = self._engine.sample()
                    self.snapshot_ready.emit(snap)
                else:
                    self._engine.sample_network_only()
            except Exception:
                pass

            wait_sec = 1.2 if self._active else 5.0
            self._wake_event.wait(timeout=wait_sec)
            self._wake_event.clear()

        if self._engine is not None:
            self._engine.close()

    def stop(self) -> None:
        self._running = False
        self._wake_event.set()
        self.wait(1500)


class _MetricCard(QFrame):
    """单张苹果风格半透明监控小卡片（固定纵向最小高度，缩放窗口绝不压扁文字）。"""

    def __init__(
        self, title: str, show_bar: bool = True, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("MonitorCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(58)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 6, 9, 6)
        layout.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(4)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("MetricTitle")
        self.title_lbl.setMinimumHeight(15)
        top.addWidget(self.title_lbl)
        top.addStretch(1)

        self.badge_lbl = QLabel("")
        self.badge_lbl.setObjectName("MetricTemp")
        self.badge_lbl.setMinimumHeight(15)
        top.addWidget(self.badge_lbl)
        layout.addLayout(top)

        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(4)

        self.value_lbl = QLabel("--")
        self.value_lbl.setObjectName("MetricValue")
        self.value_lbl.setMinimumHeight(20)
        mid.addWidget(self.value_lbl)

        self.sub_lbl = QLabel("")
        self.sub_lbl.setObjectName("MetricSub")
        self.sub_lbl.setMinimumHeight(15)
        self.sub_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        mid.addWidget(self.sub_lbl, 1)
        layout.addLayout(mid)

        self.bar: QProgressBar | None = None
        if show_bar:
            bar = QProgressBar()
            bar.setObjectName("MetricBar")
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(4)
            bar.setProperty("level", "normal")
            layout.addWidget(bar)
            self.bar = bar

    def set_progress(self, percent: float) -> None:
        if self.bar is None:
            return
        clamped = max(0, min(100, int(round(percent))))
        self.bar.setValue(clamped)
        lvl = _bar_level(percent)
        if self.bar.property("level") != lvl:
            self.bar.setProperty("level", lvl)
            self.bar.style().unpolish(self.bar)
            self.bar.style().polish(self.bar)


class SystemMonitorPanel(QWidget):
    """同屏顶部 2×2 磨砂玻璃系统状态面板（纵向固定，窗口缩小时不挤压文字）。"""

    def __init__(self, parent: QWidget | None = None, lang: str = "zh") -> None:
        super().__init__(parent)
        self._lang = lang
        self._last_snapshot: SystemSnapshot | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(6)

        # 1. CPU 卡片
        self.cpu_card = _MetricCard(tr("mon_cpu", self._lang), show_bar=True, parent=self)
        grid.addWidget(self.cpu_card, 0, 0)

        # 2. GPU 卡片
        self.gpu_card = _MetricCard(tr("mon_gpu", self._lang), show_bar=True, parent=self)
        self.gpu_card.badge_lbl.setText("--°C")
        grid.addWidget(self.gpu_card, 0, 1)

        # 3. 内存卡片
        self.ram_card = _MetricCard(tr("mon_ram", self._lang), show_bar=True, parent=self)
        grid.addWidget(self.ram_card, 1, 0)

        # 4. 网络卡片
        self.net_card = QFrame(self)
        self.net_card.setObjectName("MonitorCard")
        self.net_card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.net_card.setMinimumHeight(58)
        net_layout = QVBoxLayout(self.net_card)
        net_layout.setContentsMargins(9, 6, 9, 6)
        net_layout.setSpacing(2)

        net_top = QHBoxLayout()
        net_top.setContentsMargins(0, 0, 0, 0)
        self.net_title_lbl = QLabel(tr("mon_net", self._lang))
        self.net_title_lbl.setObjectName("MetricTitle")
        self.net_title_lbl.setMinimumHeight(15)
        net_top.addWidget(self.net_title_lbl)
        net_top.addStretch(1)
        self.net_today_lbl = QLabel(tr("mon_today", self._lang, traffic="0 KB"))
        self.net_today_lbl.setObjectName("MetricTemp")
        self.net_today_lbl.setMinimumHeight(15)
        net_top.addWidget(self.net_today_lbl)
        net_layout.addLayout(net_top)

        self.net_down_lbl = QLabel("↓ 0 B/s")
        self.net_down_lbl.setObjectName("NetSpeedDown")
        self.net_down_lbl.setMinimumHeight(15)
        net_layout.addWidget(self.net_down_lbl)

        self.net_up_lbl = QLabel("↑ 0 B/s")
        self.net_up_lbl.setObjectName("NetSpeedUp")
        self.net_up_lbl.setMinimumHeight(15)
        net_layout.addWidget(self.net_up_lbl)

        grid.addWidget(self.net_card, 1, 1)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._apply_language_texts()

    def _apply_language_texts(self) -> None:
        self.cpu_card.title_lbl.setText(tr("mon_cpu", self._lang))
        self.cpu_card.setToolTip(tr("mon_cpu_tip", self._lang))
        self.gpu_card.setToolTip(tr("mon_gpu_tip", self._lang))
        self.ram_card.title_lbl.setText(tr("mon_ram", self._lang))
        self.ram_card.setToolTip(tr("mon_ram_tip", self._lang))
        self.net_title_lbl.setText(tr("mon_net", self._lang))
        self.net_card.setToolTip(tr("mon_net_tip", self._lang))

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self._apply_language_texts()
        if self._last_snapshot is not None:
            self.update_snapshot(self._last_snapshot)
        else:
            self.net_today_lbl.setText(tr("mon_today", self._lang, traffic="0 KB"))

    def update_snapshot(self, snap: SystemSnapshot) -> None:
        self._last_snapshot = snap
        # CPU（无温度占位，直接显示实时占用率与频率）
        self.cpu_card.value_lbl.setText(f"{snap.cpu_percent:.0f}%")
        if snap.cpu_freq_ghz is not None:
            self.cpu_card.sub_lbl.setText(f"{snap.cpu_freq_ghz:.2f} GHz")
        else:
            self.cpu_card.sub_lbl.setText("")
        self.cpu_card.set_progress(snap.cpu_percent)

        # GPU
        if snap.gpu_available:
            short_name = (snap.gpu_name or "GPU").replace("RTX ", "")
            self.gpu_card.title_lbl.setText(
                f"GPU {short_name[:6]}" if short_name else "GPU"
            )
            self.gpu_card.value_lbl.setText(f"{snap.gpu_percent:.0f}%")
            self.gpu_card.badge_lbl.setText(
                f"{snap.gpu_temp_c:.0f}°C" if snap.gpu_temp_c is not None else ""
            )
            if snap.gpu_mem_total_gb > 0:
                self.gpu_card.sub_lbl.setText(
                    f"{snap.gpu_mem_used_gb:.1f}/{snap.gpu_mem_total_gb:.0f}G"
                )
            self.gpu_card.set_progress(snap.gpu_percent)
        else:
            self.gpu_card.title_lbl.setText(tr("mon_gpu", self._lang))
            self.gpu_card.value_lbl.setText("--%")
            self.gpu_card.badge_lbl.setText("")
            self.gpu_card.sub_lbl.setText(tr("mon_gpu_na", self._lang))
            self.gpu_card.set_progress(0)

        # RAM
        self.ram_card.value_lbl.setText(f"{snap.ram_percent:.0f}%")
        if snap.ram_total_gb > 0:
            self.ram_card.sub_lbl.setText(
                f"{snap.ram_used_gb:.1f}/{snap.ram_total_gb:.0f}G"
            )
        self.ram_card.set_progress(snap.ram_percent)

        # Network
        self.net_today_lbl.setText(
            tr("mon_today", self._lang, traffic=format_traffic(snap.net_today_bytes))
        )
        self.net_down_lbl.setText(f"↓ {format_speed(snap.net_down_bps)}")
        self.net_up_lbl.setText(f"↑ {format_speed(snap.net_up_bps)}")
