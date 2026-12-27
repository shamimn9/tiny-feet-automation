"""YouTube Data API v3 OAuth uploader with DST-safe Europe/Berlin scheduling and verification."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .base import Result
from ..state_store import StateStore, sha256_file, sha256_text

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


@dataclass
class PublishOutcome:
    success: bool
    message: str
    video_id: str | None = None
    youtube_url: str | None = None
    privacy_status: str | None = None
    scheduled_publish_at: str | None = None
    verified_status: str | None = None
    dry_run: bool = False
    channel_title: str | None = None
    channel_handle: str | None = None

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "message": self.message,
            "video_id": self.video_id,
            "youtube_url": self.youtube_url,
            "privacy_status": self.privacy_status,
            "scheduled_publish_at": self.scheduled_publish_at,
            "verified_status": self.verified_status,
            "dry_run": self.dry_run,
            "channel_title": self.channel_title,
            "channel_handle": self.channel_handle,
        }


def next_publish_time_berlin(
    hour: int = 18,
    minute: int = 0,
    tz_name: str = "Europe/Berlin",
    min_lead_minutes: int = 10,
    now: datetime | None = None,
) -> str:
    """Return next scheduled publish time as ISO 8601 with exact DST-aware offset.

    Examples:
      - Winter (CET): '2026-12-27T18:00:00+01:00'
      - Summer (CEST): '2027-07-15T18:00:00+02:00'
    """
    tz = ZoneInfo(tz_name)
    current = now.astimezone(tz) if now is not None else datetime.now(tz)
    candidate = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= current + timedelta(minutes=min_lead_minutes):
        next_day = current.date() + timedelta(days=1)
        # Construct naive then attach ZoneInfo so DST transitions recalculate offset properly
        candidate = datetime(next_day.year, next_day.month, next_day.day, hour, minute, 0, tzinfo=tz)
    return candidate.isoformat(timespec="seconds")


def format_credits_block(credits: list[dict] | None) -> str:
    if not credits:
        return ""
    seen: set[str] = set()
    lines: list[str] = []
    for item in credits:
        provider = str(item.get("provider") or "Stock").strip()
        creator = str(item.get("user") or "").strip()
        page = str(item.get("source_page") or "").strip()
        key = f"{provider}:{creator}:{page}"
        if key in seen or not (creator or page):
            continue
        seen.add(key)
        parts = [p for p in [f"{provider}", f"by {creator}" if creator else "", page] if p]
        lines.append(" - " + " ".join(parts))
    if not lines:
        return ""
    return "Footage credits:\n" + "\n".join(lines[:10])


def build_video_body(
    script: dict,
    publish_at_iso: str,
    category_id: str = "28",
    credits: list[dict] | None = None,
) -> dict:
    title = str(script.get("title") or "Tiny Feet$ Daily Update").strip()[:100]
    base_desc = str(script.get("description") or "").strip()
    hashtags = [str(h).strip() for h in (script.get("hashtags") or []) if str(h).strip()]
    tags = [str(t).strip() for t in (script.get("tags") or []) if str(t).strip()][:15]

    desc_parts = [base_desc]
    credits_block = format_credits_block(credits)
    if credits_block and "Footage credits:" not in base_desc:
        desc_parts.append(credits_block)
    if hashtags and not any(h in base_desc for h in hashtags):
        desc_parts.append(" ".join(hashtags))
    description = "\n\n".join(p for p in desc_parts if p)[:4900]

    return {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": str(category_id),
            "defaultLanguage": str(script.get("language") or "en"),
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_iso,
            "selfDeclaredMadeForKids": False,
        },
    }


def _load_youtube_service(client_secrets: Path, token_file: Path, interactive: bool = False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if token_file.is_file():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_file.write_text(creds.to_json(), encoding="utf-8")
    if not creds or not creds.valid:
        if not interactive:
            raise RuntimeError(
                "YouTube OAuth token is missing or invalid. Run "
                "'python -m viralurdu.tinyfeets_pipeline auth' to authorize your Tiny Feet$ channel."
            )
        if not client_secrets.is_file():
            raise FileNotFoundError(
                f"YouTube OAuth client secrets not found at {client_secrets}. "
                "Download Desktop App OAuth credentials from Google Cloud Console."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
        creds = flow.run_local_server(port=0)
        token_file.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def verify_channel_auth(
    client_secrets: Path,
    token_file: Path,
    expected_handle: str = "@tinyfeets786",
    interactive: bool = True,
) -> dict:
    """Authenticate and verify connected YouTube channel identity (never logs tokens)."""
    yt = _load_youtube_service(Path(client_secrets), Path(token_file), interactive=interactive)
    resp = yt.channels().list(part="snippet,statistics", mine=True).execute()
    items = resp.get("items") or []
    if not items:
        raise RuntimeError("No YouTube channel found on the authenticated Google account.")
    ch = items[0]
    snippet = ch.get("snippet") or {}
    handle = str(snippet.get("customUrl") or "")
    title = str(snippet.get("title") or "")
    matches = (not expected_handle) or (handle.lower() == expected_handle.lower())
    return {
        "channel_id": ch.get("id"),
        "title": title,
        "handle": handle,
        "expected_handle": expected_handle,
        "handle_matches": matches,
    }


def _upload_with_retries(yt, body: dict, video_path: Path, max_retries: int = 3) -> dict:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            req = yt.videos().insert(
                part="snippet,status",
                body=body,
                media_body=MediaFileUpload(
                    str(video_path),
                    mimetype="video/mp4",
                    chunksize=4 * 1024 * 1024,
                    resumable=True,
                ),
            )
            response = None
            while response is None:
                _, response = req.next_chunk()
            return response
        except HttpError as exc:
            last_err = exc
            status_code = getattr(exc.resp, "status", None)
            if status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                wait = min(30.0, 2.5 ** (attempt + 1))
                logger.warning("YouTube upload HTTP %s; retrying in %.1fs.", status_code, wait)
                time.sleep(wait)
                continue
            raise
        except OSError as exc:
            last_err = exc
            if attempt < max_retries:
                wait = min(30.0, 2.5 ** (attempt + 1))
                logger.warning("YouTube upload network error; retrying in %.1fs: %s", wait, exc)
                time.sleep(wait)
                continue
            raise
    raise RuntimeError(f"YouTube upload failed after retries: {last_err}")


def publish_scheduled(
    *,
    video_path: Path,
    script: dict,
    job_id: str,
    client_secrets: Path,
    token_file: Path,
    tz_name: str = "Europe/Berlin",
    publish_hour: int = 18,
    publish_minute: int = 0,
    min_lead_minutes: int = 10,
    category_id: str = "28",
    expected_handle: str = "@tinyfeets786",
    credits: list[dict] | None = None,
    state_store: StateStore | None = None,
    dry_run: bool = True,
    max_retries: int = 2,
) -> PublishOutcome:
    video_path = Path(video_path)
    if not video_path.is_file():
        return PublishOutcome(False, f"Video file not found: {video_path}", dry_run=dry_run)

    video_hash = sha256_file(video_path)
    source_url = str(script.get("source_url") or "")
    topic_hash = sha256_text(source_url) if source_url else ""

    # Strict duplicate upload prevention
    if state_store is not None:
        dup_vid = state_store.find_upload_by_video_hash(video_hash)
        if dup_vid:
            return PublishOutcome(
                False,
                f"Duplicate blocked: video hash already uploaded ({dup_vid.get('youtube_video_id')}).",
                video_id=dup_vid.get("youtube_video_id"),
                youtube_url=dup_vid.get("youtube_url"),
                dry_run=dry_run,
            )
        if topic_hash:
            dup_topic = state_store.find_upload_by_topic_hash(topic_hash)
            if dup_topic:
                return PublishOutcome(
                    False,
                    f"Duplicate blocked: topic already uploaded ({dup_topic.get('youtube_video_id')}).",
                    video_id=dup_topic.get("youtube_video_id"),
                    youtube_url=dup_topic.get("youtube_url"),
                    dry_run=dry_run,
                )

    publish_at_iso = next_publish_time_berlin(
        hour=publish_hour,
        minute=publish_minute,
        tz_name=tz_name,
        min_lead_minutes=min_lead_minutes,
    )
    body = build_video_body(script, publish_at_iso, category_id=category_id, credits=credits)

    if dry_run:
        return PublishOutcome(
            True,
            "DRY RUN: Upload payload and DST-safe schedule validated; nothing uploaded.",
            privacy_status="private",
            scheduled_publish_at=publish_at_iso,
            verified_status="dry_run_validated",
            dry_run=True,
        )

    try:
        yt = _load_youtube_service(Path(client_secrets), Path(token_file), interactive=False)
        ch_resp = yt.channels().list(part="snippet", mine=True).execute()
        ch_items = ch_resp.get("items") or []
        ch_title = ch_items[0]["snippet"].get("title", "") if ch_items else ""
        ch_handle = ch_items[0]["snippet"].get("customUrl", "") if ch_items else ""
        if expected_handle and ch_handle and ch_handle.lower() != expected_handle.lower():
            return PublishOutcome(
                False,
                f"Authenticated channel mismatch: got {ch_handle} ({ch_title}), expected {expected_handle}.",
                channel_title=ch_title,
                channel_handle=ch_handle,
            )

        response = _upload_with_retries(yt, body, video_path, max_retries=max_retries)
        video_id = response.get("id")
        if not video_id:
            return PublishOutcome(False, "YouTube API did not return a video ID.")
        youtube_url = f"https://youtube.com/shorts/{video_id}"

        # Verify uploaded status and scheduled publishAt
        verify_resp = yt.videos().list(part="status,snippet", id=video_id).execute()
        v_items = verify_resp.get("items") or []
        v_status = v_items[0].get("status", {}) if v_items else {}
        actual_privacy = v_status.get("privacyStatus", "")
        actual_publish_at = v_status.get("publishAt", publish_at_iso)
        upload_state = v_status.get("uploadStatus", "unknown")
        verified = f"uploadStatus={upload_state};privacy={actual_privacy};publishAt={actual_publish_at}"

        if state_store is not None:
            state_store.record_upload(
                job_id=job_id,
                video_sha256=video_hash,
                topic_url_hash=topic_hash,
                youtube_video_id=video_id,
                youtube_url=youtube_url,
                privacy_status=actual_privacy or "private",
                scheduled_publish_at=actual_publish_at,
                verified_status=verified,
            )

        return PublishOutcome(
            True,
            "Uploaded as private and scheduled for public release.",
            video_id=video_id,
            youtube_url=youtube_url,
            privacy_status=actual_privacy or "private",
            scheduled_publish_at=actual_publish_at,
            verified_status=verified,
            dry_run=False,
            channel_title=ch_title,
            channel_handle=ch_handle,
        )
    except Exception as exc:
        logger.exception("YouTube publish failed")
        return PublishOutcome(False, f"YouTube publish error: {exc}", dry_run=False)


def publish(video, script, c):
    """Backward-compatible wrapper for the legacy pipeline."""
    outcome = publish_scheduled(
        video_path=Path(video),
        script=script,
        job_id=f"legacy_{script.get('id', 'unknown')}",
        client_secrets=Path(c.get("yt_secrets", "client_secret.json")),
        token_file=Path(c.get("yt_token", "token.json")),
        tz_name=c.get("timezone", "Europe/Berlin"),
        dry_run=False,
    )
    return Result(outcome.success, outcome.message, outcome.video_id)
