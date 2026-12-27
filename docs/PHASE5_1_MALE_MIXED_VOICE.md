# Phase 5.1 — Male voice, mixed Pakistani Roman Urdu

This release adds configurable segmented Piper narration, a voice readiness check, a short audition command, mixed Roman Urdu/English technical phrasing, and an optional fail-fast setting so a requested voice render cannot silently become a silent MP4.

## Important voice-model limitation

The project does **not** bundle a voice model. Piper's gender, accent, language and pronunciation are determined by the selected `.onnx` model. Setting `VOICE_STYLE=male-mixed` documents the desired style; it does not convert an arbitrary voice into a Pakistani male voice. A generic English model may pronounce Roman Urdu badly. Choose a male model whose pronunciation is acceptable for Urdu/Roman Urdu and listen to the sample before batch production.

## Configure on Windows

1. Install Piper and obtain a compatible male ONNX voice model from a source whose licence permits your intended use. Keep the `.onnx` and its matching `.onnx.json` together.
2. Copy `.env.example` to `.env`.
3. Set paths using forward slashes, for example:

```dotenv
PIPER_BIN=C:/tools/piper/piper.exe
PIPER_MODEL=C:/models/male_voice.onnx
PIPER_CONFIG=C:/models/male_voice.onnx.json
VOICE_STYLE=male-mixed
VOICE_REQUIRED=true
PIPER_LENGTH_SCALE=1.0
PIPER_NOISE_SCALE=0.667
PIPER_NOISE_W=0.8
```

`PIPER_SPEAKER_ID` is only needed for a multi-speaker model. Do not invent a speaker ID; use one listed by that model.

## Verify and audition before rendering

```powershell
conda activate viralurdu
python -m pip install -r requirements.txt
python -m viralurdu.cli voice-check
python -m viralurdu.cli voice-test
```

Play `output/voice-test.wav`. Check Urdu words, English technical terms (AI, data, assistant, recommendation), pace and voice gender. If pronunciation is poor, try a different licensed voice model. Do not proceed to full production until this sample sounds acceptable.

## Generate a narrated video

```powershell
python -m viralurdu.cli run --dry-run --topic "Artificial Intelligence"
```

With `VOICE_REQUIRED=true`, missing or failing Piper configuration stops the render instead of producing a silent preview. With `VOICE_REQUIRED=false`, the existing silent-preview fallback remains available. Each scene is synthesized separately and the scene duration follows the generated speech plus a short reading hold. SRT timing remains scene-level, not word-level karaoke timing.

## Notes

- Narration text is a starter template, not researched reporting. Verify factual claims and edit script text before publishing.
- No voice model, music track or cloud TTS service is bundled.
- This is offline local TTS; actual pronunciation and quality depend on the selected model and must be checked on the target Windows machine.
