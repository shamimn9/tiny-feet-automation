# ViralUrdu AI

Local-first Python starter for Urdu short-video production. It discovers topics from Google Trends RSS and optional RSS feeds, scores them, creates a template-based Urdu storyboard, renders 9:16 motion-graphic videos with FFmpeg, optionally uses a local Piper Urdu voice, and can upload to YouTube after OAuth setup.

## Honest scope
- Zero paid AI APIs. The baseline uses generated motion graphics, not photorealistic AI video.
- Google Trends RSS is a discovery signal, not a viral guarantee. Google's official Trends API is alpha/limited access.
- Piper voice is optional and must be downloaded separately.
- YouTube publishing is implemented but requires Google OAuth.
- Instagram and TikTok adapters intentionally refuse to publish until their official app permissions and media-hosting flows are configured.
- Review facts, Urdu spelling, music/asset rights and output quality before public posting.

## Install (Ubuntu/Debian)
```bash
sudo apt update && sudo apt install -y python3 python3-venv ffmpeg fonts-noto-core fonts-noto-extra
git clone <repo-url> ViralUrdu-AI && cd ViralUrdu-AI
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m viralurdu.cli discover
python -m viralurdu.cli run --dry-run
python -m viralurdu.cli schedule
```
Windows: install Python 3.11+, FFmpeg and Noto fonts; activate `.venv\Scripts\activate`.

## Commands
`discover` lists scored trends. `run --dry-run` renders a local MP4 without publishing. `run` publishes only when a platform is explicitly enabled and configured. `schedule` runs at 09:00 and 17:00 Europe/Berlin.

## Urdu narration
Install Piper and download an Urdu `ur_PK` ONNX voice plus its JSON config. Configure `PIPER_BIN`, `PIPER_MODEL`, `PIPER_CONFIG` in `.env`. Candidate voice/model and license notes are in `docs/MODELS_AND_LICENSES.md`. Without a voice, a silent visual preview is generated.

## Docker
```bash
cp .env.example .env
docker compose up --build -d
docker compose logs -f
```
Persist `output/` and `data/`. The container needs FFmpeg; Piper must also be installed in the image if you want narration.

## Production notes
Two scheduler runs per day are attempts, not a guarantee of two strong trends. Add persistent trend history, source verification, retries and analytics before unattended public publishing. Never scrape private accounts or automate browser logins.

## Phase 2: local AI images
See `docs/PHASE2_COMFYUI.md`. Run `python -m viralurdu.cli hardware` to identify NVIDIA GPU/VRAM. Install ComfyUI locally, add a checkpoint, set `ENABLE_COMFYUI=true`, and choose an API workflow. AI stills are animated with FFmpeg; the original graphics remain the fallback.

## Phase 3: Animated explainer style

See [docs/PHASE3_ANIMATED_EXPLAINER.md](docs/PHASE3_ANIMATED_EXPLAINER.md) for the new infographic-style renderer and Urdu font setup.

## Phase 4: Hybrid explainer style

Phase 4 combines topic-aware 2D vector illustrations with infographic-style layouts for Roman Urdu videos. See [docs/PHASE4_HYBRID_EXPLAINER.md](docs/PHASE4_HYBRID_EXPLAINER.md). It uses Pillow and FFmpeg; it does not claim to generate full AI video clips.


## Phase 5 — Roman Urdu narration and subtitles

Phase 5 adds scene-aligned Roman Urdu narration, burned-in captions and an editable SRT sidecar. Piper TTS is optional; without a compatible local voice model, the project creates a silent preview with subtitles. See `docs/PHASE5_NARRATION_SUBTITLES.md` for setup and limitations.


## Phase 5.1 — Male mixed Roman Urdu voice

See `docs/PHASE5_1_MALE_MIXED_VOICE.md` for Piper setup, voice checks and audition. New commands: `python -m viralurdu.cli voice-check` and `python -m viralurdu.cli voice-test`. Configure a compatible male ONNX voice model in `.env`; no model is bundled. Set `VOICE_REQUIRED=true` to prevent silent output when narration is expected.


## Experimental personal voice cloning

See [docs/VOICE_CLONING_PROTOTYPE.md](docs/VOICE_CLONING_PROTOTYPE.md). This is an audition-only adapter; Piper remains the production voice until the cloned sample is tested and approved.


## First cloned-voice Short

See [docs/FIRST_SHORT_AI_JOBS.md](docs/FIRST_SHORT_AI_JOBS.md) and run `python -m voice_clone.render_short` after model access is approved.

## VS Code Control Panel (Windows)
See [docs/VSCODE_CONTROL_PANEL.md](docs/VSCODE_CONTROL_PANEL.md). The local extension provides buttons for generation, topic discovery, diagnostics, cloned-voice demo and a safe 10:00/18:00 dry-run schedule. It does not publish automatically.

## Phase 6 — Cinematic English videos

The new optional English workflow is documented in `docs/PHASE6_CINEMATIC_ENGLISH.md`. Install `requirements-phase6.txt`, add licensed footage to `assets/footage`, then run `python -m viralurdu.cinematic ...`. This workflow uses online Edge TTS for English narration and FFmpeg for local cinematic assembly; it is separate from the Urdu/Piper and OmniVoice experiments.

### Phase 6.1 — Automatic footage

The cinematic English workflow can automatically download missing scene clips from Pexels. Add `PEXELS_API_KEY=...` to your private project `.env` file, then use **Generate cinematic English sample (auto footage)** in the VS Code panel. See `docs/PHASE6_1_AUTO_FOOTAGE.md` for setup, licensing notes and troubleshooting.


## Phase 6.1 — Pixabay automatic footage

Phase 6.1 uses the official Pixabay Video API. Add `PIXABAY_API_KEY=...` to your private project `.env` file, then use the VS Code control panel button **Generate cinematic English sample (auto footage)**. Setup and usage: `docs/PHASE6_1_AUTO_FOOTAGE.md`. Existing clips are reused and downloaded source pages are logged in `assets/footage/pixabay_sources.json`. Review all footage and licensing before publishing.

### Phase 6.2 — sentence-synchronised subtitles

The cinematic renderer now creates one Edge TTS audio segment per narration sentence and displays that exact sentence during its corresponding segment. It also exports a sentence-level `.srt` file beside the MP4. See `docs/SENTENCE_SYNC_SUBTITLES.md`.

## Phase 7 — Automatic Trending Stories

See `docs/PHASE7_AUTOMATIC_PRODUCTION.md`. Phase 7 discovers RSS headlines across AI, Technology, Science, Business, and Space & Innovation, builds a sourced English script, and runs the Phase 6.4 cinematic/Pixabay/synchronised-subtitle renderer. It can be scheduled at 10:00 and 18:00. It saves videos locally and does not publish to social platforms. The RSS template generator is deterministic, not an LLM or independent fact-checker; review sources before publishing.

---

## Tiny Feet$ (`@tinyfeets786`) — Automated Daily YouTube Shorts Pipeline

This project now includes a dedicated, DST-safe daily YouTube Shorts pipeline targeting **Tiny Feet$ (`@tinyfeets786`)**, publishing **1 English vertical Short (1080×1920, 45–60s)** daily at **18:00 Europe/Berlin**.

### Key Safety Guarantees
- **DRY RUN by default:** Unattended public publishing is **disabled** until you complete OAuth setup, verify **at least 3 successful end-to-end tests**, and explicitly run `enable`.
- **No duplicate uploads:** SQLite state DB (`data/tinyfeets_state.db`) enforces unique job IDs, topic deduplication, and unique video SHA-256 hashes.
- **No secrets logged:** API keys and OAuth tokens are read from `.env` / `client_secret.json` / `token.json` and never printed or logged.
- **Automated QA gate:** Blocks upload if duration is outside `45–60s`, resolution is not `1080×1920`, audio is missing/silent, SRT is out of sync, sources are missing, or the file fails decoding.

### Setup
1. Copy settings from `.env.tinyfeets.example` into your private `.env` (keep `TINYFEETS_AUTO_PUBLISH=false` and `TINYFEETS_DRY_RUN=true` during testing).
2. Configure at least one stock footage key (`PIXABAY_API_KEY` and/or `PEXELS_API_KEY`).
3. *(Optional)* For background music, place properly licensed tracks in `assets/music/` and record each track's license in `assets/music/licenses.json`.
4. For YouTube publishing, download Desktop App OAuth credentials from Google Cloud Console (YouTube Data API v3 enabled) and save as `client_secret.json` in the project root, then run:
   ```powershell
   C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline auth
   ```

### Single-Command Operating Guide
```powershell
# Run one pipeline cycle (DRY RUN by default until explicitly enabled)
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline run

# Force a safe dry run (never uploads)
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline run --dry-run

# Inspect config, next 18:00 Europe/Berlin publish slot, and recent jobs
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline status

# Generate/refresh JSON, Markdown, and HTML dashboard reports (logs/latest_report.html)
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline report

# Run standalone QA check on an existing render
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline qa --video output\your.mp4 --script content\generated\your.json

# Activate / Deactivate unattended public publishing
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline enable
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m viralurdu.tinyfeets_pipeline disable
```

### Windows Task Scheduler (Daily at 17:00 Europe/Berlin → Publishes at 18:00)
```powershell
# Install daily scheduled task (runs at 17:00 so rendering finishes before the 18:00 publish slot)
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install_schedule.ps1

# Remove scheduled task(s)
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\remove_schedule.ps1
```
Logs are written to `logs\`. The PC must be awake and connected to the internet when the task runs. Missing a day will never trigger a stale upload.

### Running Tests
```powershell
C:\Users\MohammedShamir\anaconda3\envs\viralurdu-clone\python.exe -m unittest tests.test_phase7_auto_producer tests.test_tinyfeets_pipeline -v
```
