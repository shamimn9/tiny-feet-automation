# Tiny Feet$ — Automated YouTube Shorts Pipeline

A Windows-first Python project for producing and scheduling one vertical YouTube Short per day for the **Tiny Feet$** channel.

## Current operating profile

- Channel: `Tiny Feet$` (`@tinyfeets786`)
- Target: one Short per day
- Format: vertical 1080 × 1920, approximately 45–60 seconds
- Narration: English, male voice
- Editorial areas: AI, science, technology, business and innovation
- Style: cinematic visuals, stock footage and synchronized captions
- Time zone: `Europe/Berlin`
- Intended public release: 18:00 local time
- Windows Task Scheduler launch: 17:00 local time
- Manual launch: supported

> **Important:** This repository is intended for source code and documentation only. Generated videos, research outputs, logs, local state databases, OAuth credentials, API keys and tokens are excluded from Git.

## Safety first

The pipeline can publish real videos when auto-publishing is enabled. A normal `run` may therefore upload and schedule a video. Use `--dry-run` for a non-publishing test.

Never commit:
- Google OAuth `client_secret*.json` or `token*.json`
- `.env` files or API keys
- Generated videos, audio, captions or thumbnails
- Local state databases, reports or logs

If a secret is accidentally committed, removing it in a later commit is not enough: revoke/rotate the credential and clean the repository history.

## Project structure

The existing working project contains the production modules. Keep those source modules in this repository, for example:

```text
viralurdu/
  tinyfeets_pipeline.py
  tinyfeets_config.py
  state_store.py
  auto_producer.py
  discovery.py
  cinematic.py
  stock_footage.py
  qa.py
  reporting.py
  publishers/
    youtube.py
scripts/
  install_schedule.ps1
  remove_schedule.ps1
  run_scheduled.ps1
tests/
README.md
.gitignore
.env.tinyfeets.example
requirements.txt
```

Do not replace working pipeline modules with placeholders. Copy the actual source files from your working Windows project folder into this repository.

## Windows setup

Open PowerShell in the repository folder:

```powershell
conda activate viralurdu-clone
python -m pip install -r requirements.txt
```

Create your local environment file from the example if the project uses one:

```powershell
Copy-Item .env.tinyfeets.example .env
```

Keep `.env` local. Add your Google OAuth client file locally according to the configuration in `tinyfeets_config.py`.

## Useful commands

```powershell
# Check pipeline status
python -m viralurdu.tinyfeets_pipeline status

# Safe test: never uploads
python -m viralurdu.tinyfeets_pipeline run --dry-run

# Authenticate and verify the configured YouTube channel
python -m viralurdu.tinyfeets_pipeline auth

# Enable unattended publishing only after reviewing the project and tests
python -m viralurdu.tinyfeets_pipeline enable

# Disable unattended publishing; normal runs return to dry-run mode
python -m viralurdu.tinyfeets_pipeline disable

# Run one production cycle (may upload when auto-publish is enabled)
python -m viralurdu.tinyfeets_pipeline run
```

## Windows Task Scheduler

The working project already includes PowerShell scheduling scripts. Keep them under `scripts/` and review their configured project path and run time before installing:

```powershell
powershell -ExecutionPolicy Bypass -File ".\scripts\install_schedule.ps1"
```

The scheduled task starts production at 17:00. The pipeline schedules the resulting Short for the next eligible 18:00 Europe/Berlin publication slot. The PC must be powered on or successfully wake from sleep, and have internet access. Wake timers cannot start a fully shut-down computer.

## GitHub setup

Create an **empty private GitHub repository** first. Then, from the project folder:

```powershell
git init
git add .
git status
```

Review `git status` carefully. Confirm that no `.env`, OAuth JSON, token, database, log, report, or media file is staged.

```powershell
git commit -m "Initial Tiny Feet automation project"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/tiny-feet-automation.git
git push -u origin main
```

Replace `YOUR-USERNAME` with your GitHub username. Do not paste credentials or tokens into chat or commit them.

## Before publishing changes

1. Run the test suite.
2. Run at least one `--dry-run`.
3. Check `git status` and inspect staged files.
4. Verify the configured channel handle.
5. Confirm the auto-publish flag is disabled when testing.
6. Only enable live publishing after reviewing the exact changes.

## Known operating constraint

The GitHub repository does not run the daily production job by itself. The current automation runs on your Windows computer through Task Scheduler. GitHub stores and versions the source code; it does not host your local video rendering environment or your OAuth credentials.
