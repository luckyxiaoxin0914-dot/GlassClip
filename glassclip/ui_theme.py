"""苹果 macOS / iOS 风格浅色磨砂玻璃（Vibrancy & Glassmorphism）样式表"""

from __future__ import annotations


def get_icon_colors() -> dict[str, str]:
    return {
        "normal": "#3A3F4B",
        "muted": "#7A8294",
        "active": "#007AFF",
        "pin_active": "#F59E0B",
        "danger": "#FF3B30",
    }


def build_stylesheet(glass_level: str = "apple") -> str:
    shell_top_a = {"clear": 42, "apple": 76, "frosted": 120}.get(glass_level, 76)
    shell_bot_a = {"clear": 28, "apple": 56, "frosted": 98}.get(glass_level, 56)
    shell_bg = (
        f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
        f"stop:0 rgba(255, 255, 255, {shell_top_a}), "
        f"stop:1 rgba(242, 246, 255, {shell_bot_a}))"
    )
    shell_border = "rgba(255, 255, 255, 175)"
    text_primary = "#14161D"
    text_secondary = "rgba(28, 32, 42, 185)"
    text_muted = "rgba(48, 54, 68, 145)"
    input_bg = "rgba(255, 255, 255, 108)"
    input_border = "rgba(255, 255, 255, 145)"
    input_focus_border = "rgba(0, 122, 255, 190)"
    seg_bg = "rgba(15, 23, 42, 20)"
    seg_active_bg = "rgba(255, 255, 255, 195)"
    card_bg = "rgba(255, 255, 255, 92)"
    card_hover_bg = "rgba(255, 255, 255, 152)"
    card_border = "rgba(255, 255, 255, 138)"
    card_pinned_bg = "rgba(255, 247, 224, 135)"
    card_pinned_border = "rgba(245, 158, 11, 120)"
    mon_bg = "rgba(255, 255, 255, 105)"
    mon_border = "rgba(255, 255, 255, 158)"
    bar_track = "rgba(15, 23, 42, 22)"
    bar_normal = "#007AFF"
    bar_mid = "#F59E0B"
    bar_high = "#FF3B30"
    net_down = "#16A34A"
    net_up = "#007AFF"
    btn_hover = "rgba(255, 255, 255, 115)"
    btn_active_bg = "rgba(0, 122, 255, 34)"
    scroll_handle = "rgba(20, 24, 34, 52)"
    scroll_hover = "rgba(20, 24, 34, 98)"
    badge_bg = "rgba(255, 255, 255, 115)"
    toast_bg = "rgba(24, 26, 34, 215)"
    toast_text = "#FFFFFF"
    menu_bg = "rgba(248, 250, 255, 242)"
    menu_border = "rgba(15, 23, 42, 28)"
    menu_hover = "rgba(0, 122, 255, 36)"
    pin_tag_color = "#D97706"

    return f"""
    * {{
        font-family: "Segoe UI Variable Text", "Microsoft YaHei UI", "PingFang SC", "Segoe UI", sans-serif;
    }}

    QWidget#RootWindow {{
        background: transparent;
    }}

    QFrame#GlassShell {{
        background: {shell_bg};
        border: 1px solid {shell_border};
        border-radius: 16px;
    }}

    QLabel#AppTitle {{
        color: {text_primary};
        font-size: 13px;
        font-weight: 600;
        letter-spacing: 0.2px;
        background: transparent;
    }}

    QLabel#CountBadge {{
        color: {text_secondary};
        background-color: {badge_bg};
        border: 1px solid {card_border};
        border-radius: 9px;
        padding: 1px 7px;
        font-size: 10.5px;
        font-weight: 600;
    }}

    QToolButton#IconBtn {{
        background: transparent;
        border: none;
        border-radius: 8px;
        padding: 4px;
    }}
    QToolButton#IconBtn:hover {{
        background-color: {btn_hover};
    }}
    QToolButton#IconBtn[active="true"] {{
        background-color: {btn_active_bg};
    }}

    /* 系统监控 2x2 磨砂仪表卡片 */
    QFrame#MonitorCard {{
        background-color: {mon_bg};
        border: 1px solid {mon_border};
        border-radius: 11px;
    }}
    QLabel#MetricTitle {{
        color: {text_secondary};
        font-size: 10.5px;
        font-weight: 600;
        background: transparent;
    }}
    QLabel#MetricTemp {{
        color: {text_muted};
        font-size: 10px;
        font-weight: 600;
        background: transparent;
    }}
    QLabel#MetricValue {{
        color: {text_primary};
        font-size: 15px;
        font-weight: 700;
        background: transparent;
    }}
    QLabel#MetricSub {{
        color: {text_muted};
        font-size: 10px;
        font-weight: 500;
        background: transparent;
    }}
    QLabel#NetSpeedDown {{
        color: {net_down};
        font-size: 11px;
        font-weight: 600;
        background: transparent;
    }}
    QLabel#NetSpeedUp {{
        color: {net_up};
        font-size: 11px;
        font-weight: 600;
        background: transparent;
    }}
    QProgressBar#MetricBar {{
        background-color: {bar_track};
        border: none;
        border-radius: 2px;
    }}
    QProgressBar#MetricBar::chunk {{
        background-color: {bar_normal};
        border-radius: 2px;
    }}
    QProgressBar#MetricBar[level="mid"]::chunk {{
        background-color: {bar_mid};
    }}
    QProgressBar#MetricBar[level="high"]::chunk {{
        background-color: {bar_high};
    }}

    QFrame#SearchBox {{
        background-color: {input_bg};
        border: 1px solid {input_border};
        border-radius: 10px;
    }}
    QFrame#SearchBox[focused="true"] {{
        border: 1px solid {input_focus_border};
    }}

    QLineEdit#SearchInput {{
        background: transparent;
        color: {text_primary};
        border: none;
        padding: 4px 4px;
        font-size: 12px;
        selection-background-color: #007AFF;
        selection-color: #FFFFFF;
    }}

    QFrame#SegmentedBar {{
        background-color: {seg_bg};
        border-radius: 9px;
        padding: 2px;
    }}
    QPushButton#SegBtn {{
        background: transparent;
        color: {text_secondary};
        border: none;
        border-radius: 7px;
        padding: 4px 6px;
        font-size: 11.5px;
        font-weight: 500;
    }}
    QPushButton#SegBtn:hover {{
        color: {text_primary};
    }}
    QPushButton#SegBtn[active="true"] {{
        background-color: {seg_active_bg};
        color: {text_primary};
        font-weight: 600;
    }}

    QScrollArea#ClipScrollArea {{
        background: transparent;
        border: none;
    }}
    QWidget#ClipListContainer {{
        background: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 5px;
        margin: 2px 1px 2px 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {scroll_handle};
        border-radius: 2.5px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {scroll_hover};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}

    QFrame#ClipCard {{
        background-color: {card_bg};
        border: 1px solid {card_border};
        border-radius: 12px;
    }}
    QFrame#ClipCard:hover {{
        background-color: {card_hover_bg};
    }}
    QFrame#ClipCard[pinned="true"] {{
        background-color: {card_pinned_bg};
        border: 1px solid {card_pinned_border};
    }}

    QLabel#CardText {{
        color: {text_primary};
        font-size: 12.2px;
        background: transparent;
    }}
    QLabel#CardMeta {{
        color: {text_muted};
        font-size: 10.5px;
        background: transparent;
    }}
    QLabel#PinTag {{
        color: {pin_tag_color};
        font-size: 10.5px;
        font-weight: 600;
        background: transparent;
    }}
    QLabel#ImageThumb {{
        background: transparent;
        border-radius: 8px;
    }}

    QToolButton#CardActionBtn, QToolButton#CardPinBtn {{
        background: transparent;
        border: none;
        border-radius: 6px;
        padding: 3px;
    }}
    QToolButton#CardActionBtn:hover, QToolButton#CardPinBtn:hover {{
        background-color: {btn_hover};
    }}

    QLabel#EmptyLabel {{
        color: {text_muted};
        font-size: 12px;
        background: transparent;
    }}

    QLabel#FooterHint {{
        color: {text_muted};
        font-size: 10.5px;
        background: transparent;
    }}

    QLabel#ToastLabel {{
        background-color: {toast_bg};
        color: {toast_text};
        border: 1px solid rgba(255, 255, 255, 36);
        border-radius: 14px;
        padding: 6px 14px;
        font-size: 11.5px;
        font-weight: 500;
    }}

    QMenu {{
        background-color: {menu_bg};
        color: {text_primary};
        border: 1px solid {menu_border};
        border-radius: 11px;
        padding: 5px;
        font-size: 12px;
    }}
    QMenu::item {{
        padding: 6px 18px 6px 12px;
        border-radius: 7px;
    }}
    QMenu::item:selected {{
        background-color: {menu_hover};
    }}
    QMenu::separator {{
        height: 1px;
        background: {card_border};
        margin: 4px 8px;
    }}
    """
