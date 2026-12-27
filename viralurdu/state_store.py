"""SQLite state store for persistent job IDs, topic dedup, uploads, footage cache, and safety flags."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class StateStore:
    def __init__(self, db_path: Path, legacy_history_path: Path | None = None):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        if legacy_history_path and legacy_history_path.is_file():
            self.import_legacy_history(legacy_history_path)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS topics (
                    url_hash TEXT PRIMARY KEY,
                    canonical_url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    norm_title TEXT NOT NULL,
                    category TEXT,
                    source_name TEXT,
                    published_at TEXT,
                    corroborating_json TEXT,
                    first_seen_at TEXT NOT NULL,
                    used_at TEXT,
                    used_job_id TEXT,
                    origin TEXT DEFAULT 'discovery'
                );

                CREATE INDEX IF NOT EXISTS idx_topics_norm_title ON topics(norm_title);

                CREATE TABLE IF NOT EXISTS jobs (
                    job_id TEXT PRIMARY KEY,
                    run_date TEXT NOT NULL,
                    status TEXT NOT NULL,
                    dry_run INTEGER NOT NULL DEFAULT 1,
                    category TEXT,
                    topic_title TEXT,
                    topic_url_hash TEXT,
                    source_urls_json TEXT,
                    script_path TEXT,
                    video_path TEXT,
                    srt_path TEXT,
                    video_sha256 TEXT,
                    duration_seconds REAL,
                    qa_passed INTEGER,
                    qa_report_json TEXT,
                    upload_status TEXT,
                    scheduled_publish_at TEXT,
                    youtube_video_id TEXT,
                    youtube_url TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS uploads (
                    upload_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    video_sha256 TEXT NOT NULL UNIQUE,
                    topic_url_hash TEXT,
                    youtube_video_id TEXT UNIQUE,
                    youtube_url TEXT,
                    privacy_status TEXT,
                    scheduled_publish_at TEXT,
                    verified_status TEXT,
                    verified_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (job_id) REFERENCES jobs(job_id)
                );

                CREATE TABLE IF NOT EXISTS footage_cache (
                    provider TEXT NOT NULL,
                    remote_id TEXT NOT NULL,
                    local_path TEXT NOT NULL,
                    source_page TEXT,
                    creator TEXT,
                    tags TEXT,
                    search_query TEXT,
                    width INTEGER,
                    height INTEGER,
                    duration_seconds REAL,
                    downloaded_at TEXT NOT NULL,
                    PRIMARY KEY (provider, remote_id)
                );
                """
            )

    def import_legacy_history(self, legacy_path: Path) -> int:
        try:
            items = json.loads(legacy_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0
        if not isinstance(items, list):
            return 0
        now = utc_now_iso()
        added = 0
        with self._connect() as conn:
            for item in items:
                h = str(item).strip()
                if not h:
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO topics
                    (url_hash, canonical_url, title, norm_title, first_seen_at, used_at, origin)
                    VALUES (?, ?, ?, ?, ?, ?, 'legacy_phase7')
                    """,
                    (h, "", f"legacy:{h[:10]}", "", now, now),
                )
                added += cur.rowcount
        return added

    # ---------- Settings / Safety Switch ----------

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (key, value, utc_now_iso()),
            )

    def is_auto_publish_enabled(self) -> bool:
        return self.get_setting("auto_publish_enabled", "false").lower() == "true"

    def set_auto_publish_enabled(self, enabled: bool, reason: str = "") -> None:
        self.set_setting("auto_publish_enabled", "true" if enabled else "false")
        self.set_setting("auto_publish_reason", reason)
        self.set_setting("auto_publish_changed_at", utc_now_iso())

    # ---------- Topic Deduplication ----------

    def is_topic_used(self, url_hash: str, norm_title: str = "") -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM topics WHERE url_hash = ? AND used_at IS NOT NULL",
                (url_hash,),
            ).fetchone()
            if row:
                return True
            if norm_title:
                row2 = conn.execute(
                    "SELECT 1 FROM topics WHERE norm_title = ? AND used_at IS NOT NULL",
                    (norm_title,),
                ).fetchone()
                if row2:
                    return True
        return False

    def get_used_normalized_titles(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT norm_title FROM topics WHERE used_at IS NOT NULL AND norm_title != ''"
            ).fetchall()
            return [r["norm_title"] for r in rows]

    def get_used_url_hashes(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT url_hash FROM topics WHERE used_at IS NOT NULL"
            ).fetchall()
            return {r["url_hash"] for r in rows}

    def record_topic(
        self,
        *,
        url_hash: str,
        canonical_url: str,
        title: str,
        norm_title: str,
        category: str,
        source_name: str,
        published_at: str,
        corroborating_sources: list[dict] | None = None,
        used_job_id: str | None = None,
        mark_used: bool = False,
    ) -> None:
        now = utc_now_iso()
        used_at = now if mark_used else None
        corr_json = json.dumps(corroborating_sources or [], ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO topics
                (url_hash, canonical_url, title, norm_title, category, source_name,
                 published_at, corroborating_json, first_seen_at, used_at, used_job_id, origin)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'discovery')
                ON CONFLICT(url_hash) DO UPDATE SET
                    used_at = COALESCE(topics.used_at, excluded.used_at),
                    used_job_id = COALESCE(topics.used_job_id, excluded.used_job_id),
                    corroborating_json = excluded.corroborating_json
                """,
                (
                    url_hash,
                    canonical_url,
                    title,
                    norm_title,
                    category,
                    source_name,
                    published_at,
                    corr_json,
                    now,
                    used_at,
                    used_job_id,
                ),
            )

    def mark_topic_used(self, url_hash: str, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE topics SET used_at = ?, used_job_id = ? WHERE url_hash = ?",
                (utc_now_iso(), job_id, url_hash),
            )

    # ---------- Jobs ----------

    def create_job(self, run_date: str, dry_run: bool, category: str | None = None) -> str:
        job_id = f"tf_{run_date.replace('-', '')}_{uuid.uuid4().hex[:8]}"
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (job_id, run_date, status, dry_run, category, created_at, updated_at)
                VALUES (?, ?, 'started', ?, ?, ?, ?)
                """,
                (job_id, run_date, 1 if dry_run else 0, category, now, now),
            )
        return job_id

    def update_job(self, job_id: str, **fields: Any) -> None:
        allowed = {
            "status", "category", "topic_title", "topic_url_hash", "source_urls_json",
            "script_path", "video_path", "srt_path", "video_sha256", "duration_seconds",
            "qa_passed", "qa_report_json", "upload_status", "scheduled_publish_at",
            "youtube_video_id", "youtube_url", "error_message",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        updates["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [job_id]
        with self._connect() as conn:
            conn.execute(f"UPDATE jobs SET {set_clause} WHERE job_id = ?", values)

    def get_job(self, job_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def list_jobs(self, limit: int = 20) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def count_successful_e2e_runs(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM jobs
                WHERE qa_passed = 1 AND status IN ('dry_run_complete', 'published_scheduled')
                """
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def has_published_for_date(self, run_date: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM jobs
                WHERE run_date = ? AND status = 'published_scheduled' AND youtube_video_id IS NOT NULL
                """,
                (run_date,),
            ).fetchone()
            return row is not None

    # ---------- Uploads (Duplicate Prevention) ----------

    def find_upload_by_video_hash(self, video_sha256: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM uploads WHERE video_sha256 = ?", (video_sha256,)
            ).fetchone()
            return dict(row) if row else None

    def find_upload_by_topic_hash(self, topic_url_hash: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM uploads WHERE topic_url_hash = ?", (topic_url_hash,)
            ).fetchone()
            return dict(row) if row else None

    def record_upload(
        self,
        *,
        job_id: str,
        video_sha256: str,
        topic_url_hash: str,
        youtube_video_id: str,
        youtube_url: str,
        privacy_status: str,
        scheduled_publish_at: str,
        verified_status: str,
    ) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO uploads
                (job_id, video_sha256, topic_url_hash, youtube_video_id, youtube_url,
                 privacy_status, scheduled_publish_at, verified_status, verified_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    video_sha256,
                    topic_url_hash,
                    youtube_video_id,
                    youtube_url,
                    privacy_status,
                    scheduled_publish_at,
                    verified_status,
                    now,
                    now,
                ),
            )

    def count_uploads(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM uploads").fetchone()
            return int(row["cnt"]) if row else 0

    # ---------- Footage Cache ----------

    def get_cached_footage(self, provider: str, remote_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM footage_cache WHERE provider = ? AND remote_id = ?",
                (provider, str(remote_id)),
            ).fetchone()
            return dict(row) if row else None

    def cache_footage(
        self,
        *,
        provider: str,
        remote_id: str,
        local_path: str,
        source_page: str = "",
        creator: str = "",
        tags: str = "",
        search_query: str = "",
        width: int | None = None,
        height: int | None = None,
        duration_seconds: float | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO footage_cache
                (provider, remote_id, local_path, source_page, creator, tags, search_query,
                 width, height, duration_seconds, downloaded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    provider,
                    str(remote_id),
                    local_path,
                    source_page,
                    creator,
                    tags,
                    search_query,
                    width,
                    height,
                    duration_seconds,
                    utc_now_iso(),
                ),
            )
