"""Automated Quality Assurance gate for Tiny Feet$ YouTube Shorts."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .state_store import StateStore, sha256_file

SRT_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})$")


@dataclass
class QAResult:
    passed: bool
    checks: dict[str, dict[str, Any]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    video_sha256: str = ""
    duration_seconds: float = 0.0
    width: int = 0
    height: int = 0
    mean_volume_db: float | None = None
    max_volume_db: float | None = None
    subtitle_cues: int = 0

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "errors": self.errors,
            "warnings": self.warnings,
            "video_sha256": self.video_sha256,
            "duration_seconds": round(self.duration_seconds, 3),
            "resolution": f"{self.width}x{self.height}",
            "mean_volume_db": self.mean_volume_db,
            "max_volume_db": self.max_volume_db,
            "subtitle_cues": self.subtitle_cues,
            "checks": self.checks,
        }


def _srt_ts_to_seconds(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_and_validate_srt(srt_path: Path, video_duration: float) -> tuple[bool, int, str]:
    if not srt_path.is_file():
        return False, 0, "SRT file is missing."
    content = srt_path.read_text(encoding="utf-8").strip()
    if not content:
        return False, 0, "SRT file is empty."
    blocks = re.split(r"\r?\n\r?\n+", content)
    prev_end = -0.01
    cues = 0
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 3:
            continue
        m = SRT_TIME_RE.match(lines[1])
        if not m:
            return False, cues, f"Invalid SRT timestamp line: {lines[1]}"
        start = _srt_ts_to_seconds(*m.groups()[:4])
        end = _srt_ts_to_seconds(*m.groups()[4:])
        if end <= start:
            return False, cues, f"SRT cue ends before it starts: {lines[1]}"
        if start < prev_end - 0.15:
            return False, cues, f"SRT cue overlaps out of order at {start:.2f}s (prev end {prev_end:.2f}s)."
        text = " ".join(lines[2:]).strip()
        if not text:
            return False, cues, f"SRT cue has empty text at {lines[1]}"
        prev_end = end
        cues += 1
    if cues == 0:
        return False, 0, "SRT contains zero valid subtitle cues."
    if video_duration > 0 and abs(prev_end - video_duration) > 2.5:
        return (
            False,
            cues,
            f"SRT end time ({prev_end:.2f}s) drifts from video duration ({video_duration:.2f}s) by >2.5s.",
        )
    return True, cues, f"{cues} synchronized cues (ends at {prev_end:.2f}s)."


def probe_media(video_path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-print_format", "json",
        "-show_format", "-show_streams",
        str(video_path),
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return json.loads(res.stdout)


def detect_volume(video_path: Path) -> tuple[float | None, float | None]:
    cmd = [
        "ffmpeg", "-v", "info",
        "-i", str(video_path),
        "-af", "volumedetect",
        "-vn", "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    output = (res.stderr or "") + "\n" + (res.stdout or "")
    mean_m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", output)
    max_m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", output)
    mean_db = float(mean_m.group(1)) if mean_m else None
    max_db = float(max_m.group(1)) if max_m else None
    return mean_db, max_db


def verify_decodable(video_path: Path) -> tuple[bool, str]:
    cmd = [
        "ffmpeg", "-v", "error",
        "-i", str(video_path),
        "-map", "0:v:0", "-map", "0:a:0",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return False, (res.stderr or "FFmpeg decode failed").strip()[:300]
    err_text = (res.stderr or "").strip()
    if err_text:
        return False, f"Decode warnings/errors detected: {err_text[:300]}"
    return True, "Video and audio decoded cleanly with zero errors."


def run_qa(
    *,
    video_path: Path,
    srt_path: Path,
    script: dict,
    credits: list[dict] | None = None,
    min_duration: float = 45.0,
    max_duration: float = 60.0,
    expected_width: int = 1080,
    expected_height: int = 1920,
    state_store: StateStore | None = None,
) -> QAResult:
    """Run all pre-upload QA checks and return structured pass/fail result."""
    checks: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    warnings: list[str] = []

    def record(name: str, ok: bool, detail: str, warn_only: bool = False) -> None:
        checks[name] = {"ok": ok, "detail": detail}
        if not ok:
            if warn_only:
                warnings.append(f"{name}: {detail}")
            else:
                errors.append(f"{name}: {detail}")

    video_path = Path(video_path)
    srt_path = Path(srt_path)

    if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
        record("tools", False, "ffmpeg and ffprobe must be on PATH.")
        return QAResult(passed=False, checks=checks, errors=errors, warnings=warnings)

    # 1. File existence & minimum size
    if not video_path.is_file() or video_path.stat().st_size < 100_000:
        record("file_exists", False, f"Video missing or too small: {video_path}")
        return QAResult(passed=False, checks=checks, errors=errors, warnings=warnings)
    size_mb = video_path.stat().st_size / (1024 * 1024)
    record("file_exists", True, f"{video_path.name} ({size_mb:.2f} MB)")

    video_hash = sha256_file(video_path)

    # 2. Probe media streams & format
    duration_s = 0.0
    width = 0
    height = 0
    mean_db: float | None = None
    max_db: float | None = None
    cues = 0

    try:
        info = probe_media(video_path)
        streams = info.get("streams", [])
        fmt = info.get("format", {})
        duration_s = float(fmt.get("duration") or 0.0)
        vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
        astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    except Exception as exc:
        record("probe", False, f"ffprobe failed: {exc}")
        return QAResult(passed=False, checks=checks, errors=errors, video_sha256=video_hash)

    # 3. Duration check (45-60s)
    dur_ok = min_duration <= duration_s <= max_duration
    record(
        "duration",
        dur_ok,
        f"{duration_s:.2f}s (required {min_duration:.1f}-{max_duration:.1f}s)",
    )

    # 4. Resolution & vertical 9:16 aspect ratio
    if not vstream:
        record("video_stream", False, "No video stream found.")
    else:
        width = int(vstream.get("width") or 0)
        height = int(vstream.get("height") or 0)
        codec = str(vstream.get("codec_name") or "")
        aspect = (width / height) if height else 0.0
        target_aspect = expected_width / expected_height
        res_ok = (width == expected_width and height == expected_height and abs(aspect - target_aspect) < 0.01)
        record(
            "resolution_aspect",
            res_ok,
            f"{width}x{height} ({codec}, aspect {aspect:.4f}; expected {expected_width}x{expected_height})",
        )

    # 5. Audio stream presence & volume levels
    if not astream:
        record("audio", False, "No audio stream found.")
    else:
        mean_db, max_db = detect_volume(video_path)
        if mean_db is None or max_db is None:
            record("audio_levels", False, "Could not measure audio volume levels.")
        else:
            audio_ok = mean_db > -45.0 and max_db > -20.0
            record(
                "audio_levels",
                audio_ok,
                f"mean={mean_db:.1f} dB, max={max_db:.1f} dB",
            )

    # 6. Full decode integrity check
    dec_ok, dec_detail = verify_decodable(video_path)
    record("integrity", dec_ok, dec_detail)

    # 7. Subtitles check & sync
    srt_ok, cues, srt_detail = parse_and_validate_srt(srt_path, duration_s)
    record("subtitles", srt_ok, srt_detail)

    # 8. Duplicate video check
    if state_store is not None:
        existing = state_store.find_upload_by_video_hash(video_hash)
        dup_ok = existing is None
        record(
            "no_duplicate_video",
            dup_ok,
            "Unique video hash" if dup_ok else f"Already uploaded as {existing.get('youtube_video_id')}",
        )
    else:
        record("no_duplicate_video", True, "State store not supplied (hash computed)")

    # 9. Title & description validation
    title = str(script.get("title") or "").strip()
    description = str(script.get("description") or "").strip()
    meta_ok = (1 <= len(title) <= 100) and len(description) >= 20
    record(
        "metadata",
        meta_ok,
        f"title={len(title)} chars, description={len(description)} chars",
    )

    # 10. Source records & footage attribution
    source_urls = script.get("source_urls") or ([script.get("source_url")] if script.get("source_url") else [])
    source_urls = [u for u in source_urls if str(u).strip()]
    record(
        "sources",
        len(source_urls) > 0,
        f"{len(source_urls)} source URL(s) recorded" if source_urls else "Missing research source URL(s)",
    )
    if credits is not None:
        record(
            "footage_credits",
            len(credits) > 0,
            f"{len(credits)} clip attribution record(s) saved" if credits else "No stock footage attribution records found",
            warn_only=True,
        )

    return QAResult(
        passed=len(errors) == 0,
        checks=checks,
        errors=errors,
        warnings=warnings,
        video_sha256=video_hash,
        duration_seconds=duration_s,
        width=width,
        height=height,
        mean_volume_db=mean_db,
        max_volume_db=max_db,
        subtitle_cues=cues,
    )
