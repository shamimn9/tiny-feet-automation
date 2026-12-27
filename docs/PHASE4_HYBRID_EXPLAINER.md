# Phase 4 — Hybrid Explainer Renderer

Phase 4 combines **2D vector illustrations** with **infographic layouts**. It is designed for Roman Urdu vertical explainers and runs locally with Pillow + FFmpeg.

## What changed

- Topic-aware vector scenes: robot/AI network, phone, charts, globe, fact-check magnifier and process flow.
- A consistent branded frame, chapter marker, progress bar and key-concept chips.
- CTA appears on the final scene only; intermediate scenes use a quiet footer.
- Subtle per-scene Ken Burns movement rendered by FFmpeg.
- Existing ComfyUI still-image backgrounds remain optional. If disabled or unavailable, vector artwork is used.
- JSON result files are explicitly written as UTF-8 for Roman Urdu/Urdu compatibility on Windows.

## Windows setup

Open PowerShell in the Phase 4 project folder:

```powershell
conda activate viralurdu
python -m pip install -r requirements.txt
python -m viralurdu.cli hardware
python -m viralurdu.cli run --dry-run --topic "Masnooi Zehanat"
```

The MP4 is written to `output/`. Open the newest MP4 to review it.

## Important scope

This phase creates illustrated still frames and animates them with FFmpeg. It is **not** a full character-animation engine and does not create diffusion-generated video clips. ComfyUI can optionally supply still backgrounds; the built-in vector illustrations are the reliable low-VRAM fallback for the user's RTX 3050 Ti Laptop GPU with 4 GB VRAM.

## Customization

- Change colors and layout constants near the top of `viralurdu/renderer.py`.
- Add topic keywords and drawing functions in `illustration()`.
- Update `viralurdu/scriptwriter.py` to provide more specific scene `visual` hints and narration.
- Use `FONT_PATH` in `.env` to select a Latin font with good Roman Urdu coverage, such as Arial or Noto Sans.

## Quality checklist

1. Confirm Roman Urdu spelling and factual claims in the script.
2. Check captions do not overflow the frame.
3. Listen to the narration; the current audio module may still produce a silent preview if Piper is not configured.
4. Check the final MP4 before publishing. Social publishing remains disabled by default.
