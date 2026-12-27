"""Central configuration for the Tiny Feet$ automated YouTube Shorts pipeline."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)


def _flag(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    try:
        return int(raw.strip()) if raw else default
    except (ValueError, AttributeError):
        return default


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    try:
        return float(raw.strip()) if raw else default
    except (ValueError, AttributeError):
        return default


def _list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class TinyFeetsConfig:
    root: Path = ROOT
    channel_name: str = field(default_factory=lambda: os.getenv("TINYFEETS_CHANNEL_NAME", "Tiny Feet$").strip())
    channel_handle: str = field(default_factory=lambda: os.getenv("TINYFEETS_CHANNEL_HANDLE", "@tinyfeets786").strip())
    language: str = field(default_factory=lambda: os.getenv("TINYFEETS_LANGUAGE", "en").strip())
    timezone: str = field(default_factory=lambda: os.getenv("TIMEZONE", "Europe/Berlin").strip())
    publish_hour: int = field(default_factory=lambda: _int("TINYFEETS_PUBLISH_HOUR", 18))
    publish_minute: int = field(default_factory=lambda: _int("TINYFEETS_PUBLISH_MINUTE", 0))
    publish_min_lead_minutes: int = field(default_factory=lambda: _int("TINYFEETS_MIN_LEAD_MINUTES", 10))
    scheduler_run_hour: int = field(default_factory=lambda: _int("TINYFEETS_RUN_HOUR", 17))
    scheduler_run_minute: int = field(default_factory=lambda: _int("TINYFEETS_RUN_MINUTE", 0))

    # Safety switches — unattended public publishing stays OFF until explicitly enabled
    dry_run_default: bool = field(default_factory=lambda: _flag("TINYFEETS_DRY_RUN", True))
    auto_publish_env: bool = field(default_factory=lambda: _flag("TINYFEETS_AUTO_PUBLISH", False))
    min_e2e_tests_to_enable: int = field(default_factory=lambda: _int("TINYFEETS_MIN_E2E_TESTS", 3))

    # Voice & video format
    voice: str = field(default_factory=lambda: os.getenv("TINYFEETS_VOICE", "en-US-GuyNeural").strip())
    speech_rate: str = field(default_factory=lambda: os.getenv("TINYFEETS_SPEECH_RATE", "+0%").strip())
    video_width: int = 1080
    video_height: int = 1920
    video_fps: int = 30
    min_duration_seconds: float = field(default_factory=lambda: _float("TINYFEETS_MIN_DURATION", 45.0))
    max_duration_seconds: float = field(default_factory=lambda: _float("TINYFEETS_MAX_DURATION", 60.0))

    # Discovery
    max_topic_age_days: int = field(default_factory=lambda: _int("TINYFEETS_MAX_TOPIC_AGE_DAYS", 7))
    categories: list[str] = field(
        default_factory=lambda: _list(
            "TINYFEETS_CATEGORIES",
            ["AI", "Science", "Technology", "Business", "Innovation"],
        )
    )

    # Stock footage
    footage_providers: list[str] = field(
        default_factory=lambda: _list("TINYFEETS_FOOTAGE_PROVIDERS", ["pexels", "pixabay"])
    )

    # Paths
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", str(ROOT / "data"))))
    output_dir: Path = field(default_factory=lambda: Path(os.getenv("OUTPUT_DIR", str(ROOT / "output"))))
    logs_dir: Path = field(default_factory=lambda: Path(os.getenv("LOGS_DIR", str(ROOT / "logs"))))
    scripts_dir: Path = field(default_factory=lambda: ROOT / "content" / "generated")
    footage_dir: Path = field(default_factory=lambda: ROOT / "assets" / "footage")
    music_dir: Path = field(default_factory=lambda: ROOT / "assets" / "music")

    # YouTube OAuth paths (never log file contents!)
    yt_client_secrets: Path = field(
        default_factory=lambda: Path(os.getenv("YOUTUBE_CLIENT_SECRETS", str(ROOT / "client_secret.json")))
    )
    yt_token_file: Path = field(
        default_factory=lambda: Path(os.getenv("YOUTUBE_TOKEN_FILE", str(ROOT / "token.json")))
    )
    yt_category_id: str = field(default_factory=lambda: os.getenv("YOUTUBE_CATEGORY_ID", "28").strip())

    # Optional music (only used when licensed in assets/music/licenses.json)
    music_file: str = field(default_factory=lambda: os.getenv("TINYFEETS_MUSIC_FILE", "").strip())

    # Optional retries
    max_retries: int = field(default_factory=lambda: _int("TINYFEETS_MAX_RETRIES", 2))
    stale_run_max_age_hours: int = field(default_factory=lambda: _int("TINYFEETS_STALE_MAX_AGE_HOURS", 6))

    @property
    def state_db_path(self) -> Path:
        return self.data_dir / "tinyfeets_state.db"

    @property
    def lock_file_path(self) -> Path:
        return self.data_dir / "pipeline.lock"

    @property
    def legacy_history_path(self) -> Path:
        return self.data_dir / "phase7_history.json"

    @property
    def music_licenses_path(self) -> Path:
        return self.music_dir / "licenses.json"

    def ensure_dirs(self) -> None:
        for d in (
            self.data_dir,
            self.output_dir,
            self.logs_dir,
            self.logs_dir / "reports",
            self.scripts_dir,
            self.footage_dir,
            self.music_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def has_pixabay_key(self) -> bool:
        return bool(os.getenv("PIXABAY_API_KEY", "").strip())

    def has_pexels_key(self) -> bool:
        return bool(os.getenv("PEXELS_API_KEY", "").strip())

    def safe_summary(self) -> dict:
        """Return config metadata safe to print or save (never includes secrets)."""
        return {
            "channel_name": self.channel_name,
            "channel_handle": self.channel_handle,
            "language": self.language,
            "timezone": self.timezone,
            "publish_time": f"{self.publish_hour:02d}:{self.publish_minute:02d}",
            "scheduler_run_time": f"{self.scheduler_run_hour:02d}:{self.scheduler_run_minute:02d}",
            "dry_run_default": self.dry_run_default,
            "auto_publish_env": self.auto_publish_env,
            "voice": self.voice,
            "speech_rate": self.speech_rate,
            "resolution": f"{self.video_width}x{self.video_height}",
            "duration_bounds_seconds": [self.min_duration_seconds, self.max_duration_seconds],
            "footage_providers": self.footage_providers,
            "pixabay_key_configured": self.has_pixabay_key(),
            "pexels_key_configured": self.has_pexels_key(),
            "youtube_client_secret_exists": self.yt_client_secrets.is_file(),
            "youtube_token_exists": self.yt_token_file.is_file(),
            "youtube_category_id": self.yt_category_id,
            "categories": self.categories,
        }


def get_config() -> TinyFeetsConfig:
    """Load fresh config from the environment and .env."""
    load_dotenv(ROOT / ".env", override=False)
    return TinyFeetsConfig()
