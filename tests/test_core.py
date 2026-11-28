"""GlassClip 核心存储、配置与每日网络流量持久化单元测试"""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from glassclip.config import ConfigManager
from glassclip.i18n import TRANSLATIONS, normalize_language, tr
from glassclip.storage import ClipboardStorage
from glassclip.sys_monitor import NetTrafficTracker, SystemMonitorEngine, format_speed, format_traffic
from glassclip.ui_theme import build_stylesheet, get_icon_colors
from glassclip.widgets import format_relative_time


class TestClipboardStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.storage = ClipboardStorage(data_dir=self.data_dir)

    def tearDown(self) -> None:
        self.storage.close()
        self._tmp.cleanup()

    def test_unlimited_persistence_across_reopen(self) -> None:
        for i in range(150):
            self.storage.add_text(f"测试剪贴板内容 #{i}")
        self.assertEqual(self.storage.count_all(), 150)

        self.storage.close()
        reopened = ClipboardStorage(data_dir=self.data_dir)
        try:
            self.assertEqual(reopened.count_all(), 150)
            page1, total = reopened.query(limit=50, offset=0)
            page2, _ = reopened.query(limit=50, offset=50)
            page3, _ = reopened.query(limit=50, offset=100)
            self.assertEqual(total, 150)
            self.assertEqual(len(page1) + len(page2) + len(page3), 150)
        finally:
            reopened.close()

    def test_pin_and_deduplication_preserves_pin(self) -> None:
        a = self.storage.add_text("常用邮箱: demo@example.com")
        time.sleep(0.01)
        b = self.storage.add_text("普通临时文本")
        assert a and b

        self.assertTrue(self.storage.toggle_pin(a.id))
        a_again = self.storage.add_text("常用邮箱: demo@example.com")
        assert a_again
        self.assertEqual(a_again.id, a.id)
        self.assertTrue(a_again.is_pinned)

        items, total = self.storage.query(filter_mode="all")
        self.assertEqual(total, 2)
        self.assertEqual(items[0].id, a.id)

    def test_image_storage_and_delete(self) -> None:
        fake_png = b"\x89PNG\r\n\x1a\n" + b"0123456789abcdef" * 10
        img_item = self.storage.add_image(fake_png, 1920, 1080)
        assert img_item is not None
        self.assertEqual(img_item.image_width, 1920)

        resolved = self.storage.resolve_image_path(img_item)
        assert resolved is not None and resolved.exists()
        self.assertTrue(self.storage.delete_item(img_item.id))
        self.assertFalse(resolved.exists())

    def test_search_filter(self) -> None:
        self.storage.add_text("Python 剪贴板工具")
        self.storage.add_text("Hello World")
        self.storage.add_text("100% 完成_test")
        items, total = self.storage.query(search="剪贴板")
        self.assertEqual(total, 1)
        pct_items, pct_total = self.storage.query(search="%")
        self.assertEqual(pct_total, 1)
        self.assertEqual(pct_items[0].text_content, "100% 完成_test")
        under_items, under_total = self.storage.query(search="_")
        self.assertEqual(under_total, 1)
        self.assertEqual(under_items[0].text_content, "100% 完成_test")

    def test_clear_unpinned_preserves_pinned_and_deletes_unpinned_images(self) -> None:
        pinned_txt = self.storage.add_text("置顶文本")
        unpinned_txt = self.storage.add_text("普通文本")
        pinned_img = self.storage.add_image(b"\x89PNG\r\n\x1a\npinned", 100, 100)
        unpinned_img = self.storage.add_image(b"\x89PNG\r\n\x1a\nunpinned", 200, 200)
        assert pinned_txt and unpinned_txt and pinned_img and unpinned_img

        self.storage.toggle_pin(pinned_txt.id)
        self.storage.toggle_pin(pinned_img.id)

        pinned_img_path = self.storage.resolve_image_path(pinned_img)
        unpinned_img_path = self.storage.resolve_image_path(unpinned_img)
        assert pinned_img_path and pinned_img_path.exists()
        assert unpinned_img_path and unpinned_img_path.exists()

        self.assertEqual(self.storage.count_unpinned(), 2)
        deleted = self.storage.clear_unpinned()
        self.assertEqual(deleted, 2)
        self.assertEqual(self.storage.count_unpinned(), 0)
        self.assertEqual(self.storage.count_all(), 2)
        self.assertTrue(pinned_img_path.exists())
        self.assertFalse(unpinned_img_path.exists())

    def test_update_text_success_empty_and_duplicate(self) -> None:
        t1 = self.storage.add_text("第一条文本")
        t2 = self.storage.add_text("第二条文本")
        assert t1 and t2

        # 空文本被拒绝
        res_empty, msg_empty = self.storage.update_text(t1.id, "   \n")
        self.assertIsNone(res_empty)
        self.assertIn("不能为空", msg_empty)

        # 未修改直接返回 unchanged
        res_same, status_same = self.storage.update_text(t1.id, "第一条文本")
        self.assertIsNotNone(res_same)
        self.assertEqual(status_same, "unchanged")

        # 与已有记录重复时友好报错
        res_dup, msg_dup = self.storage.update_text(t1.id, "第二条文本")
        self.assertIsNone(res_dup)
        self.assertIn("相同", msg_dup)

        # 英文模式下返回英文提示
        res_dup_en, msg_dup_en = self.storage.update_text(t1.id, "第二条文本", lang="en")
        self.assertIsNone(res_dup_en)
        self.assertIn("identical", msg_dup_en.lower())

        # 正常修改成功
        res_ok, status_ok = self.storage.update_text(t1.id, "修改后的第一条文本")
        self.assertEqual(status_ok, "ok")
        assert res_ok is not None
        self.assertEqual(res_ok.text_content, "修改后的第一条文本")
        reloaded = self.storage.get_by_id(t1.id)
        assert reloaded is not None
        self.assertEqual(reloaded.text_content, "修改后的第一条文本")


class TestNetTrafficTracker(unittest.TestCase):
    def test_daily_persistence_and_midnight_reset(self) -> None:
        """验证实时网速计算、当天持久化累计以及跨 0 点自动归零。"""
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            tracker = NetTrafficTracker(data_dir)
            tracker._last_sent = 1000
            tracker._last_recv = 2000
            tracker._last_ts = 100.0
            tracker._today_bytes = 0
            tracker._today_str = "2026-11-22"

            # 经过 2 秒：上传 +2048 B，下载 +4096 B
            up, down, total = tracker.update(
                sent_override=3048,
                recv_override=6096,
                now_monotonic=102.0,
                today_override="2026-11-22",
            )
            self.assertAlmostEqual(up, 1024.0, places=1)
            self.assertAlmostEqual(down, 2048.0, places=1)
            self.assertEqual(total, 6144)
            tracker.save(102.0)

            # 跨过午夜 00:00 进入第二天：今日总流量自动归零，并只记录新一天增量
            up2, down2, total2 = tracker.update(
                sent_override=4048,
                recv_override=7096,
                now_monotonic=103.0,
                today_override="2026-11-23",
            )
            self.assertEqual(total2, 2000)
            self.assertAlmostEqual(up2, 1000.0, places=1)
            self.assertAlmostEqual(down2, 1000.0, places=1)

    def test_formatters(self) -> None:
        self.assertEqual(format_speed(500), "500 B/s")
        self.assertEqual(format_speed(2048), "2.0 K/s")
        self.assertEqual(format_speed(5 * 1024 * 1024), "5.0 M/s")
        self.assertEqual(format_traffic(512 * 1024), "512 KB")
        self.assertEqual(format_traffic(2 * 1024 * 1024 * 1024), "2.00 GB")


class TestConfigManager(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(data_dir=Path(tmp))
            cfg.set("window_width", 360)
            cfg.set("show_monitor", False)
            cfg.set("hide_after_copy", True)
            cfg.set("language", "en")
            cfg2 = ConfigManager(data_dir=Path(tmp))
            self.assertEqual(cfg2.get("window_width"), 360)
            self.assertFalse(cfg2.get("show_monitor"))
            self.assertTrue(cfg2.get("hide_after_copy"))
            self.assertEqual(cfg2.get("language"), "en")


class TestThemeAndLightMonitor(unittest.TestCase):
    def test_light_stylesheet_levels(self) -> None:
        colors = get_icon_colors()
        self.assertIn("normal", colors)
        for level in ("clear", "apple", "frosted"):
            css = build_stylesheet(glass_level=level)
            self.assertIn("GlassShell", css)

    def test_sample_network_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            engine = SystemMonitorEngine(Path(tmp))
            try:
                engine.sample_network_only()
                self.assertTrue((Path(tmp) / "net_stats.json").exists())
            finally:
                engine.close()


class TestI18nSupport(unittest.TestCase):
    def test_translation_keys_match_exactly(self) -> None:
        zh_keys = set(TRANSLATIONS["zh"].keys())
        en_keys = set(TRANSLATIONS["en"].keys())
        self.assertEqual(zh_keys, en_keys)
        self.assertEqual(normalize_language("zh"), "zh")
        self.assertEqual(normalize_language("en"), "en")
        self.assertIn(normalize_language("auto"), ("zh", "en"))

    def test_tr_and_relative_time_bilingual(self) -> None:
        self.assertEqual(tr("seg_all", "zh"), "全部")
        self.assertEqual(tr("seg_all", "en"), "All")
        now = time.time()
        self.assertEqual(format_relative_time(now - 5, "zh"), "刚刚")
        self.assertEqual(format_relative_time(now - 5, "en"), "Just now")
        self.assertIn("m ago", format_relative_time(now - 180, "en"))


if __name__ == "__main__":
    unittest.main()
