import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import DEFAULT_SETTINGS, get_db_path


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS creators (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    name TEXT NOT NULL,
                    profile_url TEXT NOT NULL UNIQUE,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    initialized INTEGER NOT NULL DEFAULT 0,
                    last_checked_at TEXT DEFAULT '',
                    last_error TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS updates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    creator_id INTEGER NOT NULL,
                    post_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    post_url TEXT NOT NULL,
                    cover_url TEXT DEFAULT '',
                    published_hint TEXT DEFAULT '',
                    detected_at TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(creator_id, post_id),
                    FOREIGN KEY (creator_id) REFERENCES creators(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

    # ---- Settings ----
    def get_settings(self) -> Dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        result = dict(DEFAULT_SETTINGS)
        for row in rows:
            result[row["key"]] = row["value"]
        return result

    def save_settings(self, updates: Dict[str, str]) -> None:
        with self._connect() as conn:
            for key, value in updates.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, str(value)),
                )

    # ---- Creators ----
    def list_creators(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*,
                       (SELECT COUNT(*) FROM updates u WHERE u.creator_id = c.id AND u.is_read = 0) AS unread_count,
                       (SELECT COUNT(*) FROM updates u WHERE u.creator_id = c.id) AS total_posts
                FROM creators c
                ORDER BY c.id DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    def get_creator(self, creator_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM creators WHERE id = ?", (creator_id,)
            ).fetchone()
        return dict(row) if row else None

    def add_creator(self, platform: str, name: str, profile_url: str, enabled: bool = True) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO creators (platform, name, profile_url, enabled, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (platform, name.strip(), profile_url.strip(), 1 if enabled else 0, _now_str()),
            )
            return int(cur.lastrowid)

    def update_creator(
        self, creator_id: int, platform: str, name: str, profile_url: str, enabled: bool
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE creators
                SET platform = ?, name = ?, profile_url = ?, enabled = ?
                WHERE id = ?
                """,
                (platform, name.strip(), profile_url.strip(), 1 if enabled else 0, creator_id),
            )

    def delete_creator(self, creator_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM creators WHERE id = ?", (creator_id,))

    def mark_creator_checked(
        self, creator_id: int, error: str = "", mark_initialized: bool = False
    ) -> None:
        with self._connect() as conn:
            if mark_initialized:
                conn.execute(
                    """
                    UPDATE creators
                    SET last_checked_at = ?, last_error = ?, initialized = 1
                    WHERE id = ?
                    """,
                    (_now_str(), error, creator_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE creators
                    SET last_checked_at = ?, last_error = ?
                    WHERE id = ?
                    """,
                    (_now_str(), error, creator_id),
                )

    # ---- Updates ----
    def save_posts(
        self, creator_id: int, posts: List[Dict[str, str]], mark_as_read: bool = False
    ) -> List[Dict[str, Any]]:
        """Insert unseen posts and return the newly inserted ones."""
        inserted: List[Dict[str, Any]] = []
        now = _now_str()
        is_read_val = 1 if mark_as_read else 0

        with self._connect() as conn:
            for post in posts:
                post_id = post["post_id"].strip()
                if not post_id:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO updates
                    (creator_id, post_id, title, post_url, cover_url, published_hint, detected_at, is_read)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        post_id,
                        post.get("title", "（无标题）").strip() or "（无标题）",
                        post.get("post_url", "").strip(),
                        post.get("cover_url", "").strip(),
                        post.get("published_hint", "").strip(),
                        now,
                        is_read_val,
                    ),
                )
                if cur.rowcount > 0:
                    inserted.append(
                        {
                            "id": cur.lastrowid,
                            "creator_id": creator_id,
                            "post_id": post_id,
                            "title": post.get("title", "（无标题）").strip() or "（无标题）",
                            "post_url": post.get("post_url", "").strip(),
                            "detected_at": now,
                        }
                    )
        return inserted

    def list_updates(
        self, platform: str = "all", unread_only: bool = False, limit: int = 200
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if platform != "all":
            clauses.append("c.platform = ?")
            params.append(platform)
        if unread_only:
            clauses.append("u.is_read = 0")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT u.*, c.name AS creator_name, c.platform AS platform
                FROM updates u
                JOIN creators c ON c.id = u.creator_id
                {where_sql}
                ORDER BY u.id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_update_read(self, update_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE updates SET is_read = 1 WHERE id = ?", (update_id,))

    def mark_all_read(self) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE updates SET is_read = 1 WHERE is_read = 0")
