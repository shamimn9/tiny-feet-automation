# Phase 7 — Automatic Trending Stories to Video

Phase 7 adds a scheduled, hands-off local workflow for the selected categories: AI, Technology, Science, Business, and Space & Innovation.

## What it does

1. Reads current headlines from category-specific Google News RSS feeds.
2. Selects an unused story and keeps its original source URL and available summary in the generated script metadata.
3. Builds a short English five-scene script using a fixed editorial template. The script is designed for roughly 45–60 seconds; actual duration depends on the voice and the source summary.
4. Uses the Phase 6.4 renderer, Edge TTS, Pixabay footage search/download, burned-in sentence-synchronised captions, and a separate SRT file.
5. Saves the MP4, SRT, source metadata, generated JSON script, footage and Pixabay source manifest locally.
6. Tracks used source URLs in `data/phase7_history.json` to reduce repeats.

**Important limitation:** This is a deterministic RSS-based script builder, not an LLM researcher or fact-checker. It uses the RSS headline and summary, does not independently verify every claim, and cannot guarantee that every topic is genuinely trending. Review the saved source metadata before publishing. The configured automatic mode saves files without approval, but does not upload or publish them to social platforms.

## Requirements

- Windows, Conda environment `viralurdu-clone`
- `edge-tts`, Pillow, feedparser, python-dotenv (see requirements files)
- FFmpeg and ffprobe on PATH
- Internet connection
- `PIXABAY_API_KEY` in the project-root `.env`

## Install

```powershell
conda activate viralurdu-clone
python -m pip install -r requirements.txt
python -m pip install -r requirements-phase6.txt
```

Create or edit the project-root `.env` (do not overwrite existing settings):

```dotenv
PIXABAY_API_KEY=YOUR_PIXABAY_API_KEY
```

## Test without rendering

From the project root:

```powershell
python -m viralurdu.auto_producer --dry-run
```

This checks RSS access and writes a generated script under `content/generated`. It does not download footage or create a video.

## Generate one complete video

```powershell
python -m viralurdu.auto_producer
```

Optional category-specific run:

```powershell
python -m viralurdu.auto_producer --category "Space & Innovation"
```

Files are saved under `output`; scripts are saved under `content/generated`; footage is saved under `assets/footage`; `pixabay_sources.json` records source pages and creators.

## Schedule two videos daily

Run PowerShell as the logged-in Windows user, from the project root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/install_schedule.ps1 -ProjectRoot (Get-Location).Path -CondaEnv viralurdu-clone -CondaExe conda
```

The tasks run at 10:00 and 18:00 local time. Keep the laptop awake and connected to the internet. Tasks run only while this Windows user is logged in. To remove them:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/remove_schedule.ps1
```

Logs are saved in `output/scheduled-logs`.

## Validation and publishing

Inspect the MP4, SRT, JSON script, source URL and downloaded footage before publishing. Pixabay availability and relevance vary. No social publishing is enabled by this feature.
