# Phase 5 — Roman Urdu narration and synchronised subtitles

Phase 5 extends the Phase 4 hybrid explainer renderer. Each scene now has its own Roman Urdu narration line and matching subtitle. The subtitle is burned into the scene card and an editable `.srt` file is written beside the MP4.

## What changed

- Six scene-aligned narration lines and captions per generated template.
- Optional segmented Piper TTS: one WAV is generated per scene so visual duration follows the actual speech duration, with a short reading hold at the end.
- Silent-preview fallback remains available when Piper or a compatible voice model is not configured.
- Audio segments are padded to the scene duration and concatenated in scene order.
- An editable SRT sidecar is generated using the same scene timing.
- Existing Phase 4 hybrid vector illustrations, zoom animation, 1080x1920 output and H.264/AAC encoding remain.

## Install / update

Use the existing Conda environment:

```powershell
conda activate viralurdu
python -m pip install -r requirements.txt
```

Generate a preview:

```powershell
python -m viralurdu.cli run --dry-run --topic "Masnooi Zehanat"
```

The `output` folder will contain:

- `.mp4` — rendered vertical video with scene-synchronised captions and audio track.
- `.srt` — editable Roman Urdu subtitles.
- `.json` — script and scene metadata.
- `*_assets` — intermediate scene images, clips and audio segments for debugging.

## Optional Piper narration

Piper is optional. Configure the executable and a locally downloaded ONNX voice model in `.env`:

```dotenv
PIPER_BIN=piper
PIPER_MODEL=C:/models/your_voice.onnx
PIPER_CONFIG=C:/models/your_voice.onnx.json
```

The voice model must be compatible with Piper. **A model that supports English is not automatically a good Roman Urdu voice.** Test pronunciation with a short sample before making a full batch. No voice model is bundled in this project; model licensing and language support must be checked before use.

If Piper is not configured, Phase 5 still renders the subtitles and creates a silent audio bed so the MP4 has a valid audio stream. The log will indicate that narration is unavailable.

## Timing and limitations

- Synchronisation is scene-level, not word-by-word karaoke highlighting. Each subtitle appears for the duration of its corresponding narration scene.
- If TTS is available, scene duration is based on the generated WAV duration plus a short hold. Without TTS, the configured `VIDEO_DURATION_SECONDS` is divided across scenes.
- The current scriptwriter is a template, not an autonomous factual research system. It does not independently verify topic-specific claims. Add researched source material before publishing factual or breaking-news videos.
- AI character animation and diffusion-generated video are not included. The visuals remain locally drawn 2D illustrations and infographic graphics; optional ComfyUI still backgrounds remain a separate feature.
- Actual Piper pronunciation depends on the voice model selected and must be tested on the user's Windows machine.

## Troubleshooting

- `ffmpeg not found`: install FFmpeg and restart PowerShell; verify `ffmpeg -version` and `ffprobe -version`.
- No voice: verify `PIPER_BIN` resolves in PowerShell and `PIPER_MODEL` points to an existing `.onnx` file.
- Wrong pronunciation: try a voice model that explicitly supports Urdu, or use a human-reviewed voice track. Do not assume an English model will pronounce Roman Urdu naturally.
- Captions too dense: shorten the narration line in `viralurdu/scriptwriter.py`; the SRT and burned-in caption both use the same scene subtitle.
