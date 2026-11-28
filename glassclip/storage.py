"""无限容量本地持久化存储模块（SQLite WAL + 本地图片文件仓库）"""

from __future__ import annotations

import hashlib
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from .config import get_app_data_dir
from .i18n import tr


@dataclass
class ClipItem:
    """单条剪贴板历史记录模型。"""

    id: int
    item_type: str  # "text" 或 "image"
    content_hash: str
    text_content: Optional[str]
    image_path: Optional[str]
    image_width: int
    image_height: int
    byte_size: int
    is_pinned: bool
    created_at: float
    updated_at: float


class ClipboardStorage:
    """
    基于 SQLite (WAL 模式) 的无限容量本地持久化存储。
    - 绝不设置历史记录条数上限
    - 绝不在启动、关闭或重启电脑时自动清空记录
    - 图片按 SHA-256 去重保存在本地 images/ 目录，保证海量记录下数据库依然轻量流畅
    """

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or get_app_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir = self.data_dir / "images"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "history.db"
        self._conn = self._connect()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        return conn

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS clips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_type TEXT NOT NULL CHECK(item_type IN ('text', 'image')),
                    content_hash TEXT NOT NULL UNIQUE,
                    text_content TEXT,
                    image_path TEXT,
                    image_width INTEGER DEFAULT 0,
                    image_height INTEGER DEFAULT 0,
                    byte_size INTEGER DEFAULT 0,
                    is_pinned INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_clips_order
                ON clips (is_pinned DESC, updated_at DESC);
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_clips_type_order
                ON clips (item_type, is_pinned DESC, updated_at DESC);
                """
            )
        try:
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        except Exception:
            pass

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> ClipItem:
        return ClipItem(
            id=int(row["id"]),
            item_type=str(row["item_type"]),
            content_hash=str(row["content_hash"]),
            text_content=row["text_content"],
            image_path=row["image_path"],
            image_width=int(row["image_width"] or 0),
            image_height=int(row["image_height"] or 0),
            byte_size=int(row["byte_size"] or 0),
            is_pinned=bool(row["is_pinned"]),
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
        )

    def add_text(self, text: str) -> Optional[ClipItem]:
        """新增或刷新一条文本记录（保留原有置顶状态，无条数上限）。"""
        if not text or not text.strip():
            return None

        raw_bytes = text.encode("utf-8")
        content_hash = hashlib.sha256(b"text:" + raw_bytes).hexdigest()
        now = time.time()

        with self._conn:
            existing = self._conn.execute(
                "SELECT id FROM clips WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
            if existing:
                self._conn.execute(
                    "UPDATE clips SET updated_at = ? WHERE id = ?",
                    (now, existing["id"]),
                )
                clip_id = int(existing["id"])
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO clips (
                        item_type, content_hash, text_content, image_path,
                        image_width, image_height, byte_size, is_pinned,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, NULL, 0, 0, ?, 0, ?, ?)
                    """,
                    ("text", content_hash, text, len(raw_bytes), now, now),
                )
                clip_id = int(cur.lastrowid)

        return self.get_by_id(clip_id)

    def add_image(
        self, png_bytes: bytes, width: int, height: int
    ) -> Optional[ClipItem]:
        """新增或刷新一条图片记录（以 PNG 文件本地持久化存储）。"""
        if not png_bytes:
            return None

        content_hash = hashlib.sha256(b"image:" + png_bytes).hexdigest()
        rel_name = f"{content_hash}.png"
        full_path = self.images_dir / rel_name
        if not full_path.exists():
            tmp_path = full_path.with_suffix(".tmp")
            tmp_path.write_bytes(png_bytes)
            tmp_path.replace(full_path)

        now = time.time()
        with self._conn:
            existing = self._conn.execute(
                "SELECT id FROM clips WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
            if existing:
                self._conn.execute(
                    """
                    UPDATE clips
                    SET updated_at = ?, image_path = ?, image_width = ?, image_height = ?, byte_size = ?
                    WHERE id = ?
                    """,
                    (now, rel_name, width, height, len(png_bytes), existing["id"]),
                )
                clip_id = int(existing["id"])
            else:
                cur = self._conn.execute(
                    """
                    INSERT INTO clips (
                        item_type, content_hash, text_content, image_path,
                        image_width, image_height, byte_size, is_pinned,
                        created_at, updated_at
                    ) VALUES (?, ?, NULL, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        "image",
                        content_hash,
                        rel_name,
                        width,
                        height,
                        len(png_bytes),
                        now,
                        now,
                    ),
                )
                clip_id = int(cur.lastrowid)

        return self.get_by_id(clip_id)

    def resolve_image_path(self, item: ClipItem) -> Optional[Path]:
        """解析图片绝对路径。"""
        if not item.image_path:
            return None
        path = Path(item.image_path)
        if not path.is_absolute():
            path = self.images_dir / path
        return path

    def get_by_id(self, clip_id: int) -> Optional[ClipItem]:
        row = self._conn.execute(
            "SELECT * FROM clips WHERE id = ?", (clip_id,)
        ).fetchone()
        return self._row_to_item(row) if row else None

    def query(
        self,
        search: str = "",
        filter_mode: str = "all",  # "all" | "pinned" | "text" | "image"
        limit: int = 60,
        offset: int = 0,
    ) -> Tuple[List[ClipItem], int]:
        """
        分页查询剪贴板记录，返回 (当前页记录列表, 匹配总条数)。
        支持在海量历史记录下依然快速响应。
        """
        clauses = []
        params: list = []

        if filter_mode == "pinned":
            clauses.append("is_pinned = 1")
        elif filter_mode == "text":
            clauses.append("item_type = 'text'")
        elif filter_mode == "image":
            clauses.append("item_type = 'image'")

        keyword = search.strip()
        if keyword:
            escaped_kw = (
                keyword.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            clauses.append(
                "(text_content LIKE ? ESCAPE '\\' OR (item_type = 'image' AND ('图片' LIKE ? ESCAPE '\\' OR 'image' LIKE ? ESCAPE '\\')))"
            )
            like_kw = f"%{escaped_kw}%"
            params.extend([like_kw, like_kw, like_kw])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        total = int(
            self._conn.execute(
                f"SELECT COUNT(*) FROM clips {where_sql}", params
            ).fetchone()[0]
        )

        rows = self._conn.execute(
            f"""
            SELECT * FROM clips
            {where_sql}
            ORDER BY is_pinned DESC, updated_at DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

        return [self._row_to_item(r) for r in rows], total

    def toggle_pin(self, clip_id: int) -> Optional[bool]:
        """切换置顶收藏状态，返回新的置顶状态。"""
        row = self._conn.execute(
            "SELECT is_pinned FROM clips WHERE id = ?", (clip_id,)
        ).fetchone()
        if not row:
            return None
        new_state = 0 if row["is_pinned"] else 1
        with self._conn:
            self._conn.execute(
                "UPDATE clips SET is_pinned = ? WHERE id = ?",
                (new_state, clip_id),
            )
        return bool(new_state)

    def delete_item(self, clip_id: int) -> bool:
        """手动删除单条记录（不会影响其他历史记录）。"""
        item = self.get_by_id(clip_id)
        if not item:
            return False
        with self._conn:
            self._conn.execute("DELETE FROM clips WHERE id = ?", (clip_id,))
        if item.item_type == "image" and item.image_path:
            img_path = self.resolve_image_path(item)
            if img_path and img_path.exists():
                try:
                    img_path.unlink()
                except OSError:
                    pass
        return True

    def count_all(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM clips").fetchone()
        return int(row[0]) if row else 0

    def count_unpinned(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM clips WHERE is_pinned = 0").fetchone()
        return int(row[0]) if row else 0

    def clear_unpinned(self) -> int:
        """清空所有未置顶记录（保留所有置顶收藏），并清理不再被引用的本地图片文件。"""
        img_rows = self._conn.execute(
            "SELECT DISTINCT image_path FROM clips WHERE is_pinned = 0 AND item_type = 'image' AND image_path IS NOT NULL"
        ).fetchall()
        candidate_paths = [str(r["image_path"]) for r in img_rows if r["image_path"]]

        with self._conn:
            cur = self._conn.execute("DELETE FROM clips WHERE is_pinned = 0")
            deleted = int(cur.rowcount or 0)

        for rel in candidate_paths:
            still_used = self._conn.execute(
                "SELECT 1 FROM clips WHERE image_path = ? LIMIT 1",
                (rel,),
            ).fetchone()
            if not still_used:
                full_path = self.images_dir / rel if not Path(rel).is_absolute() else Path(rel)
                if full_path.exists():
                    try:
                        full_path.unlink()
                    except OSError:
                        pass

        if deleted > 0:
            try:
                self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            except Exception:
                pass
        return deleted

    def update_text(
        self, clip_id: int, new_text: str, lang: str = "zh"
    ) -> Tuple[Optional[ClipItem], str]:
        """更新一条文本记录内容；返回 (更新后的记录, 状态/错误消息)。"""
        if not new_text or not new_text.strip():
            return None, tr("err_text_empty", lang)

        existing = self.get_by_id(clip_id)
        if not existing or existing.item_type != "text":
            return None, tr("err_item_not_found", lang)

        raw_bytes = new_text.encode("utf-8")
        new_hash = hashlib.sha256(b"text:" + raw_bytes).hexdigest()
        if new_hash == existing.content_hash:
            return existing, "unchanged"

        dup = self._conn.execute(
            "SELECT id FROM clips WHERE content_hash = ? AND id != ? LIMIT 1",
            (new_hash, clip_id),
        ).fetchone()
        if dup:
            return None, tr("err_text_duplicate", lang)

        now = time.time()
        with self._conn:
            self._conn.execute(
                """
                UPDATE clips
                SET text_content = ?, content_hash = ?, byte_size = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_text, new_hash, len(raw_bytes), now, clip_id),
            )
        return self.get_by_id(clip_id), "ok"

    def close(self) -> None:
        try:
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        except Exception:
            pass
        try:
            self._conn.close()
        except Exception:
            pass
