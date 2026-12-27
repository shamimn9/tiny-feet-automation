import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.getenv("OUTPUT_DIR", ROOT / "output"))
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
OUT.mkdir(parents=True, exist_ok=True); DATA.mkdir(parents=True, exist_ok=True)
def flag(k): return os.getenv(k, "false").lower() in ("1","true","yes","on")
C = {
 "timezone": os.getenv("TIMEZONE","Europe/Berlin"), "geo": os.getenv("TREND_GEO","PK"),
 "feeds": [x.strip() for x in os.getenv("RSS_FEEDS","").split(",") if x.strip()],
 "duration": int(os.getenv("VIDEO_DURATION_SECONDS","36")), "out": OUT, "data": DATA,
 "font": os.getenv("FONT_PATH",""), "piper": os.getenv("PIPER_BIN","piper"),
 "piper_model": os.getenv("PIPER_MODEL",""), "piper_config": os.getenv("PIPER_CONFIG",""),
 "piper_speaker": os.getenv("PIPER_SPEAKER_ID", ""),
 "piper_length_scale": float(os.getenv("PIPER_LENGTH_SCALE", "1.0")),
 "piper_noise_scale": float(os.getenv("PIPER_NOISE_SCALE", "0.667")),
 "piper_noise_w": float(os.getenv("PIPER_NOISE_W", "0.8")),
 "voice_required": flag("VOICE_REQUIRED"),
 "voice_style": os.getenv("VOICE_STYLE", "male-mixed"),
 "voice_test_text": os.getenv("VOICE_TEST_TEXT", "Assalam o alaikum! Aaj hum Artificial Intelligence, yani AI, ko simple examples ke saath samjhein ge."),
 "yt": flag("ENABLE_YOUTUBE"), "yt_secrets": os.getenv("YOUTUBE_CLIENT_SECRETS","client_secret.json"),
 "yt_token": os.getenv("YOUTUBE_TOKEN_FILE","token.json"), "yt_privacy": os.getenv("YOUTUBE_PRIVACY_STATUS","private"),
 "ig": flag("ENABLE_INSTAGRAM"), "ig_token": os.getenv("INSTAGRAM_ACCESS_TOKEN",""),
 "ig_user": os.getenv("INSTAGRAM_USER_ID",""), "tt": flag("ENABLE_TIKTOK"),
 "tt_token": os.getenv("TIKTOK_ACCESS_TOKEN",""),
 "comfy_url": os.getenv("COMFYUI_URL","http://127.0.0.1:8188"),
 "comfy_workflow": os.getenv("COMFYUI_WORKFLOW","workflows/sd15_api.json"),
 "comfy_enabled": flag("ENABLE_COMFYUI"),
 "comfy_timeout": int(os.getenv("COMFYUI_TIMEOUT_SECONDS","300"))
}
