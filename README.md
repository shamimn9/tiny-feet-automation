# Tiny Feet\$ Automation

**AI-powered YouTube Shorts production and automated publishing
system.**

Tiny Feet\$ Automation is a Python-based project designed to streamline
the production and publishing of short-form videos for the [Tiny Feet\$
YouTube channel](https://www.youtube.com/@tinyfeets786).

The intended workflow combines topic discovery, script generation,
narration, visual production, captions, quality checks, and YouTube
publishing.

> **Project status:** This repository's README describes the intended
> workflow. Confirm that the corresponding source modules, dependencies,
> and scripts are present before treating a fresh clone as
> production-ready.

## Features

-   Discover topics across AI, science, technology, business, and
    innovation.
-   Generate concise scripts for short-form videos.
-   Produce English male voice narration.
-   Assemble vertical videos with cinematic visuals.
-   Add synchronized captions.
-   Run quality checks before upload.
-   Upload and schedule videos through the YouTube Data API.
-   Support scheduled and manual pipeline execution.
-   Record production and publishing status.
-   Reduce accidental duplicate uploads through publishing-state checks.

## Channel configuration

  Setting                 Configuration
  ----------------------- --------------------------------------------------------
  Channel                 Tiny Feet\$
  Handle                  [@tinyfeets786](https://www.youtube.com/@tinyfeets786)
  Platform                YouTube Shorts
  Target frequency        1 video per day
  Target public release   18:00
  Time zone               Europe/Berlin
  Language                English
  Narration               Male voice
  Target duration         45--60 seconds
  Target resolution       1080 × 1920
  Target visibility       Public
  Topic areas             AI, science, technology, business, innovation

These are the configured targets, not a guarantee that every run will
publish successfully.

## Workflow

``` text
Topic discovery
      |
      v
Topic selection and script
      |
      v
Voice narration
      |
      v
Visual asset selection
      |
      v
Video assembly and captions
      |
      v
Quality assurance
      |
      v
YouTube upload
      |
      v
Scheduled public release
      |
      v
Status/report recording
```

## Technology

The project is designed around:

-   Python 3.11
-   Conda
-   FFmpeg
-   YouTube Data API v3
-   Google OAuth 2.0
-   Windows Task Scheduler
-   Git and GitHub

Check the actual dependency files in the repository for the definitive
installation requirements.

## Installation

### 1. Clone the repository

``` powershell
git clone https://github.com/shamimn9/tiny-feet-automation.git
cd tiny-feet-automation
```

### 2. Set up the Python environment

If the repository contains an `environment.yml` file:

``` powershell
conda env create -f environment.yml
conda activate viralurdu-clone
```

Otherwise, create a Python 3.11 environment and install the dependencies
listed in the repository's `requirements.txt`, if provided.

### 3. Configure local credentials

If `.env.tinyfeets.example` is present, copy it to a local `.env` file:

``` powershell
Copy-Item .env.tinyfeets.example .env
```

Fill in the required values locally. Do not commit the real `.env` file.

### 4. Configure YouTube API access

YouTube publishing requires a Google Cloud project with YouTube Data API
v3 enabled and OAuth credentials configured for the account that owns
the channel.

Keep the OAuth client secret and token files local. If the project
expects `client_secret.json`, place it in the location specified by the
source code or project configuration.

Authenticate using the project command, if the pipeline module is
present:

``` powershell
python -m viralurdu.tinyfeets_pipeline auth
```

## Running the pipeline

From the project root, if `viralurdu.tinyfeets_pipeline` is included:

Check status:

``` powershell
python -m viralurdu.tinyfeets_pipeline status
```

Run a dry-run preview:

``` powershell
python -m viralurdu.tinyfeets_pipeline run --dry-run
```

Run the normal pipeline:

``` powershell
python -m viralurdu.tinyfeets_pipeline run
```

**Important:** If persistent auto-publishing is enabled, the normal
`run` command may upload a real video and schedule it for publication.
Use `--dry-run` for testing.

Enable or disable automatic publishing, if supported by the installed
pipeline version:

``` powershell
python -m viralurdu.tinyfeets_pipeline enable
python -m viralurdu.tinyfeets_pipeline disable
```

## Windows Task Scheduler

If the scripts exist in `scripts/`, install the daily scheduled task
with:

``` powershell
powershell -ExecutionPolicy Bypass -File ".\scripts\install_schedule.ps1"
```

Remove it with:

``` powershell
powershell -ExecutionPolicy Bypass -File ".\scripts\remove_schedule.ps1"
```

The local computer must be running or successfully wake from sleep, and
have internet access, while the production and upload process executes.
Wake-from-sleep depends on Windows power settings and hardware; a
scheduled task cannot start a computer that is fully shut down. After
YouTube accepts a scheduled upload, YouTube manages the public release
time.

## Testing

If the repository includes a pytest-compatible test suite:

``` powershell
python -m pytest
```

Use dry-run mode during development. Before enabling live publishing,
verify the authenticated channel, video output, scheduling behavior, and
publishing settings.

## Security

Never commit any of the following:

-   `client_secret.json`
-   `token.json`
-   `.env` files containing real credentials
-   API keys, OAuth tokens, or private keys
-   Personal account information

Generated videos, audio, images, temporary files, logs, local databases,
and runtime state should normally remain outside the public source
repository.

Review `.gitignore` and the staged files before every push:

``` powershell
git status
```

If a secret has ever been committed, removing it in a later commit is
not sufficient. Revoke or rotate the exposed credential.

See [`docs/SECURITY.md`](docs/SECURITY.md) if that file is included in
the repository.

## Project goals

The long-term goal is to build a dependable AI-assisted content workflow
that can discover ideas, create short videos, validate outputs, publish
consistently, and report results with minimal manual effort.

## Limitations and compliance

Successful operation depends on valid API credentials, quota
availability, third-party services, local hardware, and network
connectivity. Review YouTube's current terms, API policies, copyright
rules, and Community Guidelines before publishing. Ensure that generated
or reused media is properly licensed and that any required
synthetic-content disclosures are made.

## Author

**Mohammad Shamir**

-   GitHub: [@shamimn9](https://github.com/shamimn9)
-   Repository:
    [tiny-feet-automation](https://github.com/shamimn9/tiny-feet-automation)
-   YouTube: [Tiny Feet\$](https://www.youtube.com/@tinyfeets786)

------------------------------------------------------------------------

*Built to make consistent, AI-assisted video production and publishing
easier.*
