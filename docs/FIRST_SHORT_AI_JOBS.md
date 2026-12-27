# First ViralUrdu Short: AI and Jobs

This folder includes `content/ai_jobs_short.json` and a runner that generates
one cloned-voice audio segment per scene, then uses the existing 9:16 renderer.

## Run on Windows PowerShell

Activate the separate clone environment, then from this project root run:

```powershell
conda activate viralurdu-clone
cd "C:\Users\MohammedShamir\Desktop\Channel AI\ViralUrdu-AI-5v2"
python -m voice_clone.render_short --script content/ai_jobs_short.json --reference data/shamir_voice_reference.wav --out output/ai-jobs-with-shamir-voice.mp4 --device cpu
```

This requires the gated model access to be approved, the voice-cloning dependencies
installed in `viralurdu-clone`, and FFmpeg/ffprobe available on PATH. First run
uses CPU for safety on the 4 GB RTX 3050 Ti. The model loads once, then generates
six scene clips. CPU generation may take time.

The render outputs an MP4 and an SRT file. The subtitles are Roman Urdu; spoken
narration is Urdu script for the Urdu voice model. Inspect the result before
publishing. No automatic social publishing is triggered.

## Content fact-check

The script uses the ILO's May 2025 finding that one in four workers globally
are in occupations with some degree of GenAI exposure. Exposure is not a
prediction of job loss; most jobs are expected to be transformed rather than
made redundant. Verify the cited ILO report before making edits:
https://www.ilo.org/publications/generative-ai-and-jobs-2025-update
