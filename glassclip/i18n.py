"""中英双语本地化支持（自动检测系统语言 + 应用内无重启即时切换）"""

from __future__ import annotations

import ctypes
import locale
import sys
from typing import Optional


def detect_system_language() -> str:
    """检测操作系统显示语言，中文返回 'zh'，其余返回 'en'。"""
    if sys.platform == "win32":
        try:
            lang_id = int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
            if (lang_id & 0x3FF) == 0x04:  # LANG_CHINESE
                return "zh"
            return "en"
        except Exception:
            pass

    try:
        loc, _ = locale.getlocale()
        if loc:
            low = loc.lower()
            if low.startswith("zh") or "chinese" in low:
                return "zh"
    except Exception:
        pass
    return "en"


def normalize_language(value: Optional[str]) -> str:
    """将配置值标准化为 'zh' 或 'en'。"""
    if value == "zh":
        return "zh"
    if value == "en":
        return "en"
    return detect_system_language()


TRANSLATIONS: dict[str, dict[str, str]] = {
    "zh": {
        "app_name": "GlassClip",
        "count_badge_tip": "当前本地永久保存的总记录数（无上限）",
        "menu_btn_tip": "磨砂通透度与设置",
        "hide_btn_tip": "隐藏到托盘（按 Alt+Z 随时呼出）",
        "search_placeholder": "搜索剪贴板历史…",
        "seg_all": "全部",
        "seg_pinned": "置顶",
        "seg_text": "文本",
        "seg_image": "图片",
        "footer_hotkey_ok": "Alt+Z 呼出/隐藏 · 边缘可无极缩放",
        "footer_hotkey_conflict": "Alt+Z 已被其他软件占用 · 可点击托盘呼出",
        "tray_tooltip": "GlassClip 系统监控 & 剪贴板（Alt+Z 呼出/隐藏）",
        "tray_toggle": "显示 / 隐藏窗口 (Alt+Z)",
        "tray_monitor": "显示顶部系统状态监控",
        "tray_top": "窗口置顶悬浮",
        "tray_autostart": "开机自启",
        "tray_hide_after_copy": "复制后自动隐藏窗口",
        "tray_clear_unpinned": "清空非置顶记录…",
        "tray_open_dir": "打开本地数据目录",
        "tray_quit": "退出 GlassClip",
        "menu_glass_level": "磨砂通透度",
        "glass_clear": "高透冰晶（最通透）",
        "glass_apple": "标准苹果磨砂（推荐）",
        "glass_frosted": "柔和雾面（文字更醒目）",
        "glass_clear_short": "高透冰晶玻璃",
        "glass_apple_short": "标准苹果磨砂",
        "glass_frosted_short": "柔和雾面磨砂",
        "toast_glass_switched": "已切换：{label}",
        "menu_show_monitor": "显示顶部系统状态监控",
        "menu_autostart": "开机自启（Windows 登录自动运行）",
        "menu_always_on_top": "窗口始终置顶悬浮",
        "menu_hide_after_copy": "复制后自动隐藏窗口",
        "menu_language": "语言 / Language",
        "lang_zh": "简体中文",
        "lang_en": "English",
        "toast_lang_switched": "已切换为简体中文",
        "menu_clear_unpinned": "清空非置顶记录…",
        "menu_open_data_dir": "打开本地历史数据目录",
        "menu_quit": "退出 GlassClip",
        "tip_monitor_hide": "隐藏顶部系统状态监控",
        "tip_monitor_show": "显示顶部系统状态监控",
        "tip_top_on": "已置顶挂在桌面（点击取消）",
        "tip_top_off": "点击置顶挂在桌面",
        "toast_top_on": "已开启桌面置顶悬浮",
        "toast_top_off": "已取消置顶悬浮",
        "toast_hide_copy_on": "已开启：复制后自动隐藏窗口",
        "toast_hide_copy_off": "已关闭：复制后保持窗口显示",
        "empty_no_items": "暂无匹配记录\n复制任意文本或图片即可自动永久保存",
        "empty_no_search": "未找到匹配的剪贴板记录",
        "toast_copied": "已复制到剪贴板",
        "toast_copy_failed": "复制失败（文件可能已移动）",
        "toast_pinned": "已置顶收藏",
        "toast_unpinned": "已取消置顶",
        "toast_deleted": "已删除该条记录",
        "toast_no_unpinned": "当前没有可清空的非置顶记录",
        "confirm_clear_title": "清空非置顶记录",
        "confirm_clear_body": "确定要清空全部 {count} 条未置顶的历史记录吗？\n\n所有「已置顶收藏」的记录会完整保留，未置顶记录删除后无法恢复。",
        "toast_cleared_count": "已清空 {count} 条非置顶记录",
        "toast_saved": "已保存修改",
        "mon_cpu": "CPU",
        "mon_cpu_tip": "CPU 实时占用率与运行频率",
        "mon_gpu": "GPU",
        "mon_gpu_tip": "NVIDIA GPU 实时占用率、核心温度与显存占用",
        "mon_gpu_na": "未检测到",
        "mon_ram": "内存",
        "mon_ram_tip": "物理内存实时占用率与已用/总容量",
        "mon_net": "网络",
        "mon_net_tip": "实时上行/下行网速与今日总流量（每天 00:00 自动归零，重启电脑继续累计）",
        "mon_today": "今日 {traffic}",
        "card_pin": "置顶收藏",
        "card_unpin": "取消置顶",
        "card_view_image": "查看大图",
        "card_edit_text": "查看 / 编辑全文",
        "card_delete": "删除此条记录",
        "card_pinned_tag": "置顶",
        "card_image_meta": "图片 · {w}×{h} · {size}",
        "card_text_meta": "{chars} 字",
        "card_image_missing": "[图片文件缺失]",
        "ctx_copy": "复制到剪贴板",
        "dlg_img_title": "图片预览 - GlassClip",
        "dlg_img_failed": "无法加载图片",
        "dlg_close": "关闭",
        "dlg_text_title": "查看 / 编辑文本 - GlassClip",
        "dlg_text_stats": "{chars} 字 · {lines} 行",
        "dlg_copy_all": "复制全文",
        "dlg_copied_btn": "已复制 ✓",
        "dlg_save": "保存修改",
        "dlg_save_warn_title": "无法保存",
        "err_text_empty": "文本内容不能为空",
        "err_item_not_found": "记录不存在",
        "err_text_duplicate": "历史记录中已存在完全相同的文本",
        "autostart_windows_only": "仅在 Windows 系统上支持开机自启",
        "autostart_enabled": "已开启开机自启",
        "autostart_enable_failed": "设置开机自启失败: {err}",
        "autostart_disabled": "已关闭开机自启",
        "autostart_disable_failed": "关闭开机自启失败: {err}",
        "autostart_perm_denied": "权限不足",
        "main_missing_deps_title": "GlassClip 缺少运行依赖",
        "main_missing_deps_body": "未检测到 PySide6，请先运行 install_and_run.bat 或手动执行:\npython -m pip install PySide6 psutil\n\n{trace}",
        "main_already_running_title": "GlassClip 已在运行",
        "main_already_running_body": "GlassClip 已在后台运行！\n请按 Alt+Z 呼出窗口，或在右下角系统托盘点击图标。",
        "main_launch_failed_title": "GlassClip 启动失败",
        "main_launch_failed_body": "程序启动时发生异常：\n\n{trace}",
    },
    "en": {
        "app_name": "GlassClip",
        "count_badge_tip": "Total permanently stored items (unlimited)",
        "menu_btn_tip": "Translucency & Settings",
        "hide_btn_tip": "Hide to tray (Press Alt+Z anytime)",
        "search_placeholder": "Search clipboard history…",
        "seg_all": "All",
        "seg_pinned": "Pinned",
        "seg_text": "Text",
        "seg_image": "Images",
        "footer_hotkey_ok": "Alt+Z to toggle · Drag edges to resize",
        "footer_hotkey_conflict": "Alt+Z is in use · Click tray icon to toggle",
        "tray_tooltip": "GlassClip System Monitor & Clipboard (Alt+Z)",
        "tray_toggle": "Show / Hide Window (Alt+Z)",
        "tray_monitor": "Show System Monitor",
        "tray_top": "Always on Top",
        "tray_autostart": "Launch at Startup",
        "tray_hide_after_copy": "Hide Window After Copying",
        "tray_clear_unpinned": "Clear Unpinned Items…",
        "tray_open_dir": "Open Data Folder",
        "tray_quit": "Quit GlassClip",
        "menu_glass_level": "Glass Translucency",
        "glass_clear": "Clear Ice (Most Transparent)",
        "glass_apple": "Apple Frosted (Recommended)",
        "glass_frosted": "Soft Matte (Higher Contrast)",
        "glass_clear_short": "Clear Ice",
        "glass_apple_short": "Apple Frosted",
        "glass_frosted_short": "Soft Matte",
        "toast_glass_switched": "Switched: {label}",
        "menu_show_monitor": "Show System Monitor",
        "menu_autostart": "Launch at Startup (Windows Login)",
        "menu_always_on_top": "Always on Top",
        "menu_hide_after_copy": "Hide Window After Copying",
        "menu_language": "Language / 语言",
        "lang_zh": "简体中文",
        "lang_en": "English",
        "toast_lang_switched": "Switched to English",
        "menu_clear_unpinned": "Clear Unpinned Items…",
        "menu_open_data_dir": "Open Data Folder",
        "menu_quit": "Quit GlassClip",
        "tip_monitor_hide": "Hide System Monitor",
        "tip_monitor_show": "Show System Monitor",
        "tip_top_on": "Pinned on Top (Click to unpin)",
        "tip_top_off": "Click to Keep Always on Top",
        "toast_top_on": "Always on Top enabled",
        "toast_top_off": "Always on Top disabled",
        "toast_hide_copy_on": "Enabled: Hide window after copying",
        "toast_hide_copy_off": "Disabled: Keep window visible after copying",
        "empty_no_items": "No items yet\nCopy any text or image to save it permanently",
        "empty_no_search": "No matching clipboard items found",
        "toast_copied": "Copied to clipboard",
        "toast_copy_failed": "Copy failed (file may have moved)",
        "toast_pinned": "Pinned to top",
        "toast_unpinned": "Unpinned",
        "toast_deleted": "Item deleted",
        "toast_no_unpinned": "No unpinned items to clear",
        "confirm_clear_title": "Clear Unpinned Items",
        "confirm_clear_body": "Clear all {count} unpinned items?\n\nPinned favorites will be preserved. Deleted unpinned items cannot be recovered.",
        "toast_cleared_count": "Cleared {count} unpinned item(s)",
        "toast_saved": "Changes saved",
        "mon_cpu": "CPU",
        "mon_cpu_tip": "Real-time CPU usage and clock speed",
        "mon_gpu": "GPU",
        "mon_gpu_tip": "Real-time NVIDIA GPU usage, temperature, and VRAM",
        "mon_gpu_na": "Not detected",
        "mon_ram": "RAM",
        "mon_ram_tip": "Real-time physical memory usage",
        "mon_net": "Network",
        "mon_net_tip": "Live upload/download speed & today's traffic (resets at 00:00, persisted across reboots)",
        "mon_today": "Today {traffic}",
        "card_pin": "Pin item",
        "card_unpin": "Unpin item",
        "card_view_image": "View full image",
        "card_edit_text": "View / Edit Full Text",
        "card_delete": "Delete item",
        "card_pinned_tag": "Pinned",
        "card_image_meta": "Image · {w}×{h} · {size}",
        "card_text_meta": "{chars} chars",
        "card_image_missing": "[Image file missing]",
        "ctx_copy": "Copy to Clipboard",
        "dlg_img_title": "Image Preview - GlassClip",
        "dlg_img_failed": "Unable to load image",
        "dlg_close": "Close",
        "dlg_text_title": "View / Edit Text - GlassClip",
        "dlg_text_stats": "{chars} chars · {lines} lines",
        "dlg_copy_all": "Copy All",
        "dlg_copied_btn": "Copied ✓",
        "dlg_save": "Save Changes",
        "dlg_save_warn_title": "Unable to Save",
        "err_text_empty": "Text content cannot be empty",
        "err_item_not_found": "Item does not exist",
        "err_text_duplicate": "An identical text item already exists in history",
        "autostart_windows_only": "Autostart is only supported on Windows",
        "autostart_enabled": "Startup launch enabled",
        "autostart_enable_failed": "Failed to enable startup launch: {err}",
        "autostart_disabled": "Startup launch disabled",
        "autostart_disable_failed": "Failed to disable startup launch: {err}",
        "autostart_perm_denied": "Insufficient permissions",
        "main_missing_deps_title": "GlassClip Missing Dependencies",
        "main_missing_deps_body": "PySide6 was not found. Please run install_and_run.bat or execute:\npython -m pip install PySide6 psutil\n\n{trace}",
        "main_already_running_title": "GlassClip Already Running",
        "main_already_running_body": "GlassClip is already running in the background!\nPress Alt+Z to toggle, or click the tray icon.",
        "main_launch_failed_title": "GlassClip Failed to Start",
        "main_launch_failed_body": "An error occurred during startup:\n\n{trace}",
    },
}


def tr(key: str, lang: str = "zh", **kwargs: object) -> str:
    """按语言代码查询译文并格式化参数，缺省回退中文。"""
    bucket = TRANSLATIONS.get(lang) or TRANSLATIONS["zh"]
    template = bucket.get(key)
    if template is None:
        template = TRANSLATIONS["zh"].get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template
    return template
