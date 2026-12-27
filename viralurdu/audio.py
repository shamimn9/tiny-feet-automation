"""Segmented Piper TTS helpers for Pakistani Roman Urdu narration.

Piper is an offline engine. The selected ONNX voice determines gender, accent,
pronunciation and language coverage; this module cannot turn an English voice
into a native Urdu voice. Always audition the generated sample first.
"""
import logging
import shutil
import subprocess
from pathlib import Path
from .config import C

log = logging.getLogger(__name__)


def _duration(path):
    if not shutil.which("ffprobe"):
        return 0.0
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, check=True,
        )
        return max(0.0, float(result.stdout.strip()))
    except (subprocess.CalledProcessError, ValueError):
        return 0.0


def voice_status():
    """Return actionable local Piper configuration diagnostics."""
    binary = C.get("piper", "piper")
    model = C.get("piper_model", "")
    executable = shutil.which(binary) if binary else None
    model_path = Path(model).expanduser() if model else None
    config = C.get("piper_config", "")
    config_ok = not config or Path(config).expanduser().is_file()
    return {
        "engine": "Piper (offline)",
        "voice_style_requested": C.get("voice_style", "male-mixed"),
        "piper_executable": executable or "NOT FOUND",
        "model": str(model_path) if model_path else "NOT CONFIGURED",
        "model_exists": bool(model_path and model_path.is_file()),
        "config_exists": config_ok,
        "ready": bool(executable and model_path and model_path.is_file() and config_ok),
        "note": "The ONNX model itself must be a male voice with suitable Urdu/Roman Urdu pronunciation. Verify by listening to voice-test.wav.",
    }


def _command(out):
    status = voice_status()
    if not status["ready"]:
        raise RuntimeError("Piper voice is not ready. Check PIPER_BIN, PIPER_MODEL and PIPER_CONFIG in .env; then run: python -m viralurdu.cli voice-check")
    cmd = [C["piper"], "--model", str(Path(C["piper_model"]).expanduser()),
           "--output_file", str(out),
           "--length_scale", str(C.get("piper_length_scale", 1.0)),
           "--noise_scale", str(C.get("piper_noise_scale", 0.667)),
           "--noise_w", str(C.get("piper_noise_w", 0.8))]
    if C.get("piper_config"):
        cmd += ["--config", str(Path(C["piper_config"]).expanduser())]
    if str(C.get("piper_speaker", "")).strip():
        cmd += ["--speaker", str(C["piper_speaker"]).strip()]
    return cmd


def speak_segment(text, out):
    """Generate one WAV segment. Returns duration, or 0 if voice is optional/unavailable."""
    status = voice_status()
    if not status["ready"]:
        if C.get("voice_required"):
            raise RuntimeError("VOICE_REQUIRED=true but Piper is not configured. Run python -m viralurdu.cli voice-check.")
        log.warning("Piper male voice not configured; rendering a silent preview. Set PIPER_MODEL to a compatible male voice ONNX file.")
        return 0.0
    try:
        subprocess.run(_command(out), input=text, text=True, check=True, capture_output=True)
        duration = _duration(out) if out.exists() else 0.0
        if duration <= 0.15:
            raise RuntimeError("Piper produced an empty or very short WAV file.")
        return duration
    except (subprocess.CalledProcessError, OSError) as exc:
        detail = getattr(exc, "stderr", b"")
        if isinstance(detail, bytes):
            detail = detail.decode("utf-8", errors="replace")
        log.error("Piper segment failed: %s %s", exc, detail)
        if C.get("voice_required"):
            raise RuntimeError(f"Piper narration failed: {detail or exc}") from exc
        return 0.0


def create_voice_test(out):
    """Create a short audible sample for checking voice/accent before full renders."""
    text = C.get("voice_test_text") or "Assalam o alaikum! Aaj hum Artificial Intelligence ko samjhein ge."
    duration = speak_segment(text, Path(out))
    if duration <= 0:
        raise RuntimeError("No voice sample was created. Configure a compatible Piper model first.")
    return {"file": str(out), "duration_seconds": round(duration, 2), "text": text}


def speak(text, out):
    """Backward-compatible single-file Piper helper."""
    return speak_segment(text, out) > 0
