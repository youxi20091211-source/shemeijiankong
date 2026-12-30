from datetime import datetime
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import DEFAULT_SETTINGS, PLATFORMS, get_db_path


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_prefix() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _parse_time(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


class Database:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._migrate_schema()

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
                    group_name TEXT NOT NULL DEFAULT '默认分组',
                    check_interval_min INTEGER NOT NULL DEFAULT 0,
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
                    media_type TEXT DEFAULT 'unknown',
                    video_url TEXT DEFAULT '',
                    image_urls TEXT DEFAULT '[]',
                    local_media_path TEXT DEFAULT '',
                    detected_at TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(creator_id, post_id),
                    FOREIGN KEY (creator_id) REFERENCES creators(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS platform_status (
                    platform TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'unknown',
                    note TEXT DEFAULT '',
                    updated_at TEXT DEFAULT ''
                );
                """
            )
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )
            for platform in PLATFORMS:
                conn.execute(
                    "INSERT OR IGNORE INTO platform_status (platform, status, note, updated_at) "
                    "VALUES (?, 'unknown', '', '')",
                    (platform,),
                )

    def _migrate_schema(self) -> None:
        """Upgrade v1.x / v2.x databases seamlessly without losing existing data."""
        with self._connect() as conn:
            creator_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(creators)").fetchall()
            }
            if "group_name" not in creator_cols:
                conn.execute(
                    "ALTER TABLE creators ADD COLUMN group_name TEXT NOT NULL DEFAULT '默认分组'"
                )
            if "check_interval_min" not in creator_cols:
                conn.execute(
                    "ALTER TABLE creators ADD COLUMN check_interval_min INTEGER NOT NULL DEFAULT 0"
                )

            update_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(updates)").fetchall()
            }
            if "media_type" not in update_cols:
                conn.execute(
                    "ALTER TABLE updates ADD COLUMN media_type TEXT DEFAULT 'unknown'"
                )
            if "video_url" not in update_cols:
                conn.execute(
                    "ALTER TABLE updates ADD COLUMN video_url TEXT DEFAULT ''"
                )
            if "image_urls" not in update_cols:
                conn.execute(
                    "ALTER TABLE updates ADD COLUMN image_urls TEXT DEFAULT '[]'"
                )
            if "local_media_path" not in update_cols:
                conn.execute(
                    "ALTER TABLE updates ADD COLUMN local_media_path TEXT DEFAULT ''"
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

    # ---- Dashboard Stats ----
    def get_dashboard_stats(self) -> Dict[str, int]:
        today_like = f"{_today_prefix()}%"
        with self._connect() as conn:
            creators_total = conn.execute("SELECT COUNT(*) FROM creators").fetchone()[0]
            unread_total = conn.execute("SELECT COUNT(*) FROM updates WHERE is_read = 0").fetchone()[0]
            today_total = conn.execute(
                "SELECT COUNT(*) FROM updates WHERE detected_at LIKE ?", (today_like,)
            ).fetchone()[0]
            downloaded_total = conn.execute(
                "SELECT COUNT(*) FROM updates WHERE local_media_path != ''"
            ).fetchone()[0]
        return {
            "creators": int(creators_total),
            "unread": int(unread_total),
            "today": int(today_total),
            "downloaded": int(downloaded_total),
        }

    # ---- Platform Login Status ----
    def set_platform_status(self, platform: str, status: str, note: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO platform_status (platform, status, note, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(platform) DO UPDATE SET
                    status = excluded.status,
                    note = excluded.note,
                    updated_at = excluded.updated_at
                """,
                (platform, status, note, _now_str()),
            )

    def get_platform_statuses(self) -> Dict[str, Dict[str, str]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM platform_status").fetchall()
        result: Dict[str, Dict[str, str]] = {}
        for p in PLATFORMS:
            result[p] = {"platform": p, "status": "unknown", "note": "", "updated_at": ""}
        for r in rows:
            result[r["platform"]] = dict(r)
        return result

    # ---- Groups ----
    def list_groups(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT group_name FROM creators WHERE group_name != '' ORDER BY group_name"
            ).fetchall()
        return [r["group_name"] for r in rows]

    # ---- Creators ----
    def list_creators(
        self, platform: str = "all", group_name: str = "all"
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if platform != "all":
            clauses.append("c.platform = ?")
            params.append(platform)
        if group_name != "all":
            clauses.append("c.group_name = ?")
            params.append(group_name)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT c.*,
                       (SELECT COUNT(*) FROM updates u WHERE u.creator_id = c.id AND u.is_read = 0) AS unread_count,
                       (SELECT COUNT(*) FROM updates u WHERE u.creator_id = c.id) AS total_posts
                FROM creators c
                {where_sql}
                ORDER BY c.group_name ASC, c.id DESC
                """,
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def get_due_creators(self, global_interval_min: int) -> List[Dict[str, Any]]:
        now = datetime.now()
        due: List[Dict[str, Any]] = []
        for creator in self.list_creators():
            if not creator["enabled"]:
                continue
            interval = int(creator.get("check_interval_min") or 0)
            if interval <= 0:
                interval = max(3, int(global_interval_min))
            last_dt = _parse_time(creator.get("last_checked_at", ""))
            if last_dt is None or (now - last_dt).total_seconds() >= interval * 60:
                due.append(creator)
        return due

    def get_creator(self, creator_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM creators WHERE id = ?", (creator_id,)
            ).fetchone()
        return dict(row) if row else None

    def add_creator(
        self,
        platform: str,
        name: str,
        profile_url: str,
        enabled: bool = True,
        group_name: str = "默认分组",
        check_interval_min: int = 0,
    ) -> int:
        grp = group_name.strip() or "默认分组"
        interval = max(0, int(check_interval_min))
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO creators (platform, name, profile_url, group_name, check_interval_min, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (platform, name.strip(), profile_url.strip(), grp, interval, 1 if enabled else 0, _now_str()),
            )
            return int(cur.lastrowid)

    def update_creator(
        self,
        creator_id: int,
        platform: str,
        name: str,
        profile_url: str,
        enabled: bool,
        group_name: str = "默认分组",
        check_interval_min: int = 0,
    ) -> None:
        grp = group_name.strip() or "默认分组"
        interval = max(0, int(check_interval_min))
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE creators
                SET platform = ?, name = ?, profile_url = ?, group_name = ?,
                    check_interval_min = ?, enabled = ?
                WHERE id = ?
                """,
                (platform, name.strip(), profile_url.strip(), grp, interval, 1 if enabled else 0, creator_id),
            )

    def delete_creator(self, creator_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM creators WHERE id = ?", (creator_id,))

    def export_creators(self) -> List[Dict[str, Any]]:
        rows = self.list_creators()
        return [
            {
                "platform": r["platform"],
                "name": r["name"],
                "profile_url": r["profile_url"],
                "group_name": r.get("group_name", "默认分组"),
                "check_interval_min": int(r.get("check_interval_min") or 0),
                "enabled": bool(r.get("enabled", 1)),
            }
            for r in rows
        ]

    def import_creators(self, items: List[Dict[str, Any]]) -> Dict[str, int]:
        added = 0
        skipped = 0
        for item in items:
            if not isinstance(item, dict):
                skipped += 1
                continue
            platform = str(item.get("platform", "")).strip()
            name = str(item.get("name", "")).strip()
            url = str(item.get("profile_url", "")).strip()
            if platform not in PLATFORMS or not name or not url.startswith(("http://", "https://")):
                skipped += 1
                continue
            try:
                self.add_creator(
                    platform=platform,
                    name=name,
                    profile_url=url,
                    enabled=bool(item.get("enabled", True)),
                    group_name=str(item.get("group_name", "默认分组") or "默认分组"),
                    check_interval_min=int(item.get("check_interval_min") or 0),
                )
                added += 1
            except sqlite3.IntegrityError:
                skipped += 1
        return {"added": added, "skipped": skipped}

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
        self, creator_id: int, posts: List[Dict[str, Any]], mark_as_read: bool = False
    ) -> List[Dict[str, Any]]:
        inserted: List[Dict[str, Any]] = []
        now = _now_str()
        is_read_val = 1 if mark_as_read else 0

        with self._connect() as conn:
            for post in posts:
                post_id = str(post["post_id"]).strip()
                if not post_id:
                    continue
                img_urls = post.get("image_urls") or []
                img_json = json.dumps(img_urls, ensure_ascii=False) if isinstance(img_urls, list) else str(img_urls)
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO updates
                    (creator_id, post_id, title, post_url, cover_url, published_hint,
                     media_type, video_url, image_urls, detected_at, is_read)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        creator_id,
                        post_id,
                        str(post.get("title", "（无标题）")).strip() or "（无标题）",
                        str(post.get("post_url", "")).strip(),
                        str(post.get("cover_url", "")).strip(),
                        str(post.get("published_hint", "")).strip(),
                        str(post.get("media_type", "unknown")).strip() or "unknown",
                        str(post.get("video_url", "")).strip(),
                        img_json,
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
                            "title": str(post.get("title", "（无标题）")).strip() or "（无标题）",
                            "post_url": str(post.get("post_url", "")).strip(),
                            "cover_url": str(post.get("cover_url", "")).strip(),
                            "detected_at": now,
                        }
                    )
        return inserted

    def get_update(self, update_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.*, c.name AS creator_name, c.platform AS platform, c.group_name AS group_name
                FROM updates u
                JOIN creators c ON c.id = u.creator_id
                WHERE u.id = ?
                """,
                (update_id,),
            ).fetchone()
        return dict(row) if row else None

    def update_post_media(
        self,
        update_id: int,
        media_type: str = "",
        video_url: str = "",
        image_urls: Optional[List[str]] = None,
        local_media_path: Optional[str] = None,
    ) -> None:
        fields = []
        params: List[Any] = []
        if media_type:
            fields.append("media_type = ?")
            params.append(media_type)
        if video_url:
            fields.append("video_url = ?")
            params.append(video_url)
        if image_urls is not None:
            fields.append("image_urls = ?")
            params.append(json.dumps(image_urls, ensure_ascii=False))
        if local_media_path is not None:
            fields.append("local_media_path = ?")
            params.append(local_media_path)
        if not fields:
            return
        params.append(update_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE updates SET {', '.join(fields)} WHERE id = ?", params)

    def list_updates(
        self,
        platform: str = "all",
        group_name: str = "all",
        unread_only: bool = False,
        downloaded_only: bool = False,
        limit: int = 120,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if platform != "all":
            clauses.append("c.platform = ?")
            params.append(platform)
        if group_name != "all":
            clauses.append("c.group_name = ?")
            params.append(group_name)
        if unread_only:
            clauses.append("u.is_read = 0")
        if downloaded_only:
            clauses.append("u.local_media_path != ''")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT u.*, c.name AS creator_name, c.platform AS platform, c.group_name AS group_name
                FROM updates u
                JOIN creators c ON c.id = u.creator_id
                {where_sql}
                ORDER BY u.id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        return [dict(r) for r in rows]

    def get_unread_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM updates WHERE is_read = 0"
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def mark_update_read(self, update_id: int) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE updates SET is_read = 1 WHERE id = ?", (update_id,))

    def mark_all_read(self) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE updates SET is_read = 1 WHERE is_read = 0")
