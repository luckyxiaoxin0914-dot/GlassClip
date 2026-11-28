"""基于 QPainter 绘制的极简矢量图标（类 Apple SF Symbols 风格，彻底替代生硬 Emoji）"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _canvas(size: int = 32) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pm, p


def _pen(color: str, width: float = 2.1) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def icon_pin(color: str, filled: bool = False) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.0))
    if filled:
        p.setBrush(QColor(color))
    p.translate(16, 16)
    p.rotate(42)
    head = QPainterPath()
    head.addRoundedRect(QRectF(-5.5, -10.5, 11.0, 4.0), 1.8, 1.8)
    body = QPainterPath()
    body.moveTo(-3.6, -6.5)
    body.lineTo(3.6, -6.5)
    body.lineTo(5.2, 1.8)
    body.lineTo(-5.2, 1.8)
    body.closeSubpath()
    p.drawPath(head)
    p.drawPath(body)
    p.drawLine(QPointF(0, 1.8), QPointF(0, 10.2))
    p.end()
    return QIcon(pm)


def icon_activity(color: str) -> QIcon:
    """极简心电脉冲图标（用于一键展开/收起顶部系统状态监控）。"""
    pm, p = _canvas()
    p.setPen(_pen(color, 2.1))
    path = QPainterPath()
    path.moveTo(4.5, 16.5)
    path.lineTo(9.8, 16.5)
    path.lineTo(13.0, 8.2)
    path.lineTo(18.5, 24.0)
    path.lineTo(22.0, 16.5)
    path.lineTo(27.5, 16.5)
    p.drawPath(path)
    p.end()
    return QIcon(pm)


def icon_sun(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.0))
    p.drawEllipse(QPointF(16, 16), 4.6, 4.6)
    for angle in range(0, 360, 45):
        p.save()
        p.translate(16, 16)
        p.rotate(angle)
        p.drawLine(QPointF(0, -8.2), QPointF(0, -11.0))
        p.restore()
    p.end()
    return QIcon(pm)


def icon_moon(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.0))
    outer = QPainterPath()
    outer.addEllipse(QPointF(16, 16), 9.0, 9.0)
    cut = QPainterPath()
    cut.addEllipse(QPointF(20.5, 12.2), 7.4, 7.4)
    p.drawPath(outer.subtracted(cut))
    p.end()
    return QIcon(pm)


def icon_sliders(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.0))
    for y, cx in ((10.0, 12.0), (16.0, 21.0), (22.0, 14.0)):
        p.drawLine(QPointF(6.5, y), QPointF(cx - 2.6, y))
        p.drawLine(QPointF(cx + 2.6, y), QPointF(25.5, y))
        p.drawEllipse(QPointF(cx, y), 2.5, 2.5)
    p.end()
    return QIcon(pm)


def icon_minus(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.2))
    p.drawLine(QPointF(8.5, 16.0), QPointF(23.5, 16.0))
    p.end()
    return QIcon(pm)


def icon_close(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.1))
    p.drawLine(QPointF(10.0, 10.0), QPointF(22.0, 22.0))
    p.drawLine(QPointF(22.0, 10.0), QPointF(10.0, 22.0))
    p.end()
    return QIcon(pm)


def icon_expand(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.0))
    p.drawLine(QPointF(19.0, 8.5), QPointF(23.5, 8.5))
    p.drawLine(QPointF(23.5, 8.5), QPointF(23.5, 13.0))
    p.drawLine(QPointF(23.5, 8.5), QPointF(17.5, 14.5))
    p.drawLine(QPointF(13.0, 23.5), QPointF(8.5, 23.5))
    p.drawLine(QPointF(8.5, 23.5), QPointF(8.5, 19.0))
    p.drawLine(QPointF(8.5, 23.5), QPointF(14.5, 17.5))
    p.end()
    return QIcon(pm)


def icon_search(color: str) -> QIcon:
    pm, p = _canvas()
    p.setPen(_pen(color, 2.1))
    p.drawEllipse(QPointF(14.0, 14.0), 6.5, 6.5)
    p.drawLine(QPointF(19.0, 19.0), QPointF(24.5, 24.5))
    p.end()
    return QIcon(pm)
