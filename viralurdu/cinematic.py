"""Phase 6 / Tiny Feet$: cinematic English 9:16 Shorts using stock footage and Edge TTS."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import edge_tts
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
W, H = 1080, 1920


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def duration(path: Path) -> float:
    r = run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ])
    return float(r.stdout.strip())


def font(size: int, bold: bool = True):
    candidates = (["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/seguisb.ttf"] if bold else []) + [
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def overlay_png(
    scene: dict,
    out: Path,
    index: int,
    total: int,
    subtitle: str | None = None,
    brand_label: str | None = None,
) -> None:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # Discreet top-left brand pill
    if brand_label:
        bf = font(30, bold=True)
        bbox = d.textbbox((0, 0), brand_label, font=bf)
        tw = bbox[2] - bbox[0]
        d.rounded_rectangle((48, 52, 48 + tw + 44, 108), radius=28, fill=(5, 12, 24, 165), outline=(110, 205, 220, 140), width=2)
        d.text((70, 63), brand_label, font=bf, fill=(245, 250, 255, 245))

    # Compact translucent lower-third title
    title = str(scene.get("title", "")).strip()
    if title:
        d.rounded_rectangle(
            (54, 1340, 1026, 1500),
            radius=24,
            fill=(3, 10, 22, 175),
            outline=(110, 205, 220, 160),
            width=2,
        )
        words, lines, line = title.split(), [], ""
        tf = font(50)
        for word in words:
            test = (line + " " + word).strip()
            if d.textbbox((0, 0), test, font=tf)[2] > 875 and line:
                lines.append(line)
                line = word
            else:
                line = test
        if line:
            lines.append(line)
        y = 1385 if len(lines) < 2 else 1358
        for ln in lines[:2]:
            d.text((92, y), ln, font=tf, fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 180))
            y += 60

    # Synchronized bottom caption box (up to 3 crisp wrapped lines)
    caption = str(subtitle if subtitle is not None else scene.get("caption", "")).strip()
    if caption:
        cf = font(42)
        words, lines, line = caption.split(), [], ""
        for word in words:
            test = (line + " " + word).strip()
            if d.textbbox((0, 0), test, font=cf)[2] > 855 and line:
                lines.append(line)
                line = word
            else:
                line = test
        if line:
            lines.append(line)
        display_lines = lines[:3]
        line_h = 54
        box_h = max(120, len(display_lines) * line_h + 52)
        box_bottom = 1790
        box_top = box_bottom - box_h
        d.rounded_rectangle((56, box_top, 1024, box_bottom), radius=24, fill=(0, 0, 0, 198))
        y = box_top + 26
        for ln in display_lines:
            d.text((W // 2, y), ln, font=cf, fill="white", anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0, 220))
            y += line_h

    im.save(out)


async def make_voice(text: str, target: Path, voice: str, rate: str) -> None:
    await edge_tts.Communicate(text=text, voice=voice, rate=rate).save(str(target))


def _make_voice_with_retry(text: str, target: Path, voice: str, rate: str, retries: int = 2) -> None:
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            asyncio.run(make_voice(text, target, voice, rate))
            if target.is_file() and target.stat().st_size > 200:
                return
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
    raise RuntimeError(f"Edge TTS failed for sentence '{text[:40]}...': {last_err}")


def split_sentences(text: str) -> list[str]:
    """Split narration into sentence-sized subtitle/audio units without orphaned fragments."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    raw_parts = re.split(r"(?<=[.!?])\s+", cleaned)
    merged: list[str] = []
    for part in raw_parts:
        p = part.strip()
        if not p:
            continue
        # Merge orphaned publisher suffixes or tiny fragments (<= 2 words starting with dash or <= 10 chars)
        if merged and (p.startswith(("-", "–", "—")) or len(p) <= 10):
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged


def verify_licensed_music(music: Path | None) -> Path | None:
    """Return music path only if it exists AND is registered with a license in assets/music/licenses.json."""
    if not music:
        return None
    if not music.is_file():
        logger.warning("Configured music file not found: %s (skipping music).", music)
        return None
    licenses_file = ROOT / "assets" / "music" / "licenses.json"
    if not licenses_file.is_file():
        logger.warning("Music license registry missing (%s); refusing to mix unlicensed audio.", licenses_file)
        return None
    try:
        registry = json.loads(licenses_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.warning("Invalid music license registry (%s); skipping music.", licenses_file)
        return None
    entry = registry.get(music.name) if isinstance(registry, dict) else None
    if not entry or not entry.get("license"):
        logger.warning("No license entry for '%s' in licenses.json; skipping music.", music.name)
        return None
    return music


def render(
    script_path: Path,
    output: Path,
    voice: str,
    rate: str,
    music: Path | None = None,
    auto_footage: bool = False,
    brand_label: str | None = None,
    state_store: Any | None = None,
    footage_providers: list[str] | None = None,
) -> dict:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and ffprobe must be installed and available on PATH.")

    script_path = Path(script_path).resolve()
    output = Path(output).resolve()
    data = json.loads(script_path.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])
    if not scenes:
        raise ValueError("Script must contain a non-empty scenes array.")

    footage_dir = ROOT / "assets" / "footage"
    credits: list[dict] = []
    if auto_footage:
        from viralurdu.stock_footage import fetch_for_script, get_credits_for_script

        fetch_for_script(
            script_path,
            footage_dir=footage_dir,
            providers=footage_providers,
            state_store=state_store,
        )
        credits = get_credits_for_script(script_path, footage_dir=footage_dir)

    verified_music = verify_licensed_music(music)
    output.parent.mkdir(parents=True, exist_ok=True)
    work = output.parent / (output.stem + "_cinematic_assets")
    work.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    audios: list[Path] = []
    srt: list[str] = []
    cursor = 0.0

    def ts(t: float) -> str:
        ms = int(round(t * 1000))
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        sec, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"

    subtitle_index = 0
    for scene_index, scene in enumerate(scenes, 1):
        spoken = str(scene.get("spoken", "")).strip()
        asset = Path(scene.get("asset", ""))
        if not asset.is_absolute():
            asset = (script_path.parent / asset).resolve()
        if not spoken:
            raise ValueError(f"Scene {scene_index} has no spoken narration.")
        if not asset.is_file():
            raise FileNotFoundError(f"Scene {scene_index} visual asset not found: {asset}")
        sentences = split_sentences(spoken)
        if not sentences:
            raise ValueError(f"Scene {scene_index} has no usable sentences.")
        is_video = asset.suffix.lower() in {".mp4", ".mov", ".mkv", ".webm"}
        for sentence_index, sentence in enumerate(sentences, 1):
            subtitle_index += 1
            audio = work / f"voice_{scene_index:02d}_{sentence_index:02d}.mp3"
            _make_voice_with_retry(sentence, audio, voice, rate)
            speech_len = duration(audio)
            if speech_len <= 0:
                raise RuntimeError(f"TTS returned empty audio for: {sentence}")
            png = work / f"overlay_{scene_index:02d}_{sentence_index:02d}.png"
            overlay_png(scene, png, scene_index, len(scenes), subtitle=sentence, brand_label=brand_label)
            clip = work / f"scene_{scene_index:02d}_{sentence_index:02d}.mp4"
            if is_video:
                vf = (
                    f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                    f"zoompan=z='min(zoom+0.00035,1.035)':d=1:s={W}x{H}:fps=30,"
                    f"eq=contrast=1.06:saturation=1.08:brightness=-0.015,format=yuv420p"
                )
                cmd = [
                    "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(asset), "-i", str(png),
                    "-t", f"{speech_len:.3f}",
                    "-filter_complex", f"[0:v]{vf}[bg];[bg][1:v]overlay=0:0:format=auto[v]",
                    "-map", "[v]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                    "-pix_fmt", "yuv420p", str(clip),
                ]
            else:
                vf = (
                    f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                    f"zoompan=z='min(zoom+0.00045,1.06)':d=1:s={W}x{H}:fps=30,format=yuv420p"
                )
                cmd = [
                    "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-t", f"{speech_len:.3f}",
                    "-i", str(asset), "-i", str(png),
                    "-filter_complex", f"[0:v]{vf}[bg];[bg][1:v]overlay=0:0:format=auto[v]",
                    "-map", "[v]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                    "-pix_fmt", "yuv420p", str(clip),
                ]
            run(cmd)
            clips.append(clip)
            audios.append(audio)
            srt += [str(subtitle_index), f"{ts(cursor)} --> {ts(cursor + speech_len)}", sentence, ""]
            cursor += speech_len

    concat_v = work / "videos.txt"
    concat_a = work / "audios.txt"
    concat_v.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clips), encoding="utf-8")
    concat_a.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in audios), encoding="utf-8")
    joined_v, joined_a = work / "joined.mp4", work / "voice.mp3"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_v), "-c", "copy", str(joined_v)])
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_a), "-c:a", "libmp3lame", "-q:a", "2", str(joined_a)])

    cmd = ["ffmpeg", "-y", "-i", str(joined_v), "-i", str(joined_a)]
    if verified_music:
        cmd += [
            "-stream_loop", "-1", "-i", str(verified_music),
            "-filter_complex", "[2:a]volume=0.09[m];[1:a][m]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map", "0:v:0", "-map", "[a]",
        ]
    else:
        cmd += ["-map", "0:v:0", "-map", "1:a:0"]
    cmd += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-c:a", "aac", "-b:a", "160k", "-r", "30", "-movflags", "+faststart", str(output),
    ]
    run(cmd)
    srt_path = output.with_suffix(".srt")
    srt_path.write_text("\n".join(srt), encoding="utf-8")
    final_duration = duration(output)
    print(f"VIDEO READY: {output}")
    print(f"SUBTITLES: {srt_path}")
    print(f"DURATION: {final_duration:.2f}s")
    return {
        "video": str(output),
        "srt": str(srt_path),
        "duration_seconds": round(final_duration, 3),
        "scenes": len(scenes),
        "subtitle_cues": subtitle_index,
        "credits": credits,
        "music_used": str(verified_music) if verified_music else None,
    }


def main():
    p = argparse.ArgumentParser(description="Render cinematic English vertical videos from local footage and narration.")
    p.add_argument("--script", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--voice", default="en-US-GuyNeural", help="Edge TTS voice, e.g. en-US-GuyNeural")
    p.add_argument("--rate", default="+0%", help="Speech rate, e.g. -5% or +3%")
    p.add_argument("--music", default="", help="Optional local royalty-cleared music file")
    p.add_argument("--auto-footage", action="store_true", help="Automatically find/download missing scene clips")
    p.add_argument("--brand", default="", help="Optional discreet top-left brand badge")
    a = p.parse_args()
    render(
        Path(a.script),
        Path(a.out),
        a.voice,
        a.rate,
        Path(a.music) if a.music else None,
        a.auto_footage,
        brand_label=a.brand or None,
    )


if __name__ == "__main__":
    main()
