# Phase 6 — Cinematic English Video Engine

This phase adds a separate English production path; it does not overwrite the Urdu/Piper or OmniVoice prototype. It uses Microsoft Edge TTS voices through `edge-tts` and local visual assets assembled by FFmpeg. Internet is required when generating narration. Once footage is placed locally, the visual render is local.

## Hardware fit

The RTX 3050 Ti 4 GB is not used for diffusion video generation. FFmpeg handles scaling, crop, subtle zoom and compositing; this is substantially more practical on the existing laptop. Video rendering still takes time and depends on clip duration and CPU/GPU encoder availability.

## 1. Install in the existing clone environment

PowerShell:

```powershell
cd C:\ViralUrdu-AI-5v2-VSCode-FIXED
conda activate viralurdu-clone
python -m pip install -r requirements-phase6.txt
ffmpeg -version
ffprobe -version
```

If your project folder has a different name/location, change the `cd` path to the folder that contains `viralurdu`, `content`, and `vscode-extension`.

## 2. Add footage

Put five licensed vertical clips in `assets\footage`:

- `scene01.mp4` — AI/data centre or a strong technology opening
- `scene02.mp4` — science, healthcare, robotics, logistics or software
- `scene03.mp4` — people working with computers / human collaboration
- `scene04.mp4` — close-up of practical work, engineering or analysis
- `scene05.mp4` — hopeful human/technology closing shot

Use footage you own, generate, or have a licence to use. Do not download random social-media clips. The renderer also accepts JPG/PNG still images, but video footage gives better results.

## 3. Generate the sample English Short

```powershell
python -m viralurdu.cinematic --script content/phase6_ai_future.json --out output/phase6-ai-future.mp4 --voice en-US-GuyNeural --rate=-3%
```

Other Edge voices can be listed with:

```powershell
edge-tts --list-voices | findstr /i "en-US"
```

Example alternatives include `en-US-ChristopherNeural`, `en-US-EricNeural`, and `en-US-GuyNeural`. Voice availability may vary. Internet is required for Edge TTS.

Optional background music (use a track cleared for your intended platforms):

```powershell
python -m viralurdu.cinematic --script content/phase6_ai_future.json --out output/phase6-ai-future.mp4 --voice en-US-GuyNeural --rate=-3% --music assets\music\licensed-track.mp3
```

## 4. Output

- MP4: 1080x1920, 30 fps, H.264/AAC
- SRT: editable subtitle file next to the MP4
- Intermediate scene clips/audio: `output\<video-name>_cinematic_assets`

## Current limitations (be transparent)

- This phase does not automatically research trending topics or fetch stock footage. The supplied sample script is a fixed demo; replace it with a fact-checked script and suitable footage for each new topic.
- It does not publish to YouTube, Instagram or TikTok.
- Edge TTS is an online voice service, not a local voice clone. Check the service's current terms and voice usage rights before commercial use.
- Music is optional and must be properly licensed.
- The first render is a production test, not a promise of viral performance.

## Quality-control checklist

Watch the full MP4 and check pronunciation, factual claims, visual relevance, caption safe areas, music level, and platform rights before publishing. Do not schedule automatic publishing until this review is consistently passed.
