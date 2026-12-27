# Phase 3 — Animated explainer style

The default renderer now uses a clean infographic/explainer layout: progress bar, scene-specific geometric illustrations, a prominent Urdu caption panel, and a subtle FFmpeg zoom animation. If ComfyUI is enabled, generated images can still be used as darkened backgrounds behind the explainer graphics.

## Urdu font

For best Urdu typography, install a Unicode Urdu/Arabic font such as **Noto Naskh Arabic** or **Noto Nastaliq Urdu**. Set `FONT_PATH` in `.env` to the full `.ttf` path, for example:

```env
FONT_PATH=C:\\Users\\YOURNAME\\AppData\\Local\\Microsoft\\Windows\\Fonts\\NotoNaskhArabic-Regular.ttf
```

The renderer uses `arabic-reshaper` and `python-bidi` for connected glyph shaping and right-to-left display. If the chosen font does not contain Urdu glyphs, choose another font with Urdu support.

## Test

```powershell
conda activate viralurdu
python -m pip install -r requirements.txt
python -m viralurdu.cli run --dry-run --topic "مصنوعی ذہانت"
```

This phase creates animated infographic-style scenes from local graphics; it is not full character animation or AI-generated video. The video remains a silent preview unless a compatible Urdu voice is configured.


## Roman Urdu edition
This package is configured to create Roman Urdu (Latin-script) narration and captions.
Enter topic names in Roman Urdu for best results, for example: `Masnooi Zehanat`.
Roman Urdu is left-to-right, so Arabic RAQM text layout is not required.
