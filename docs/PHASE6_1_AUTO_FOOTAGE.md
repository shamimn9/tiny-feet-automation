# Phase 6.1 — Automatic stock footage (Pixabay)

The cinematic English renderer can search and download missing scene clips through the official Pixabay Video API. Existing scene clips are kept. Downloaded clips are saved to the asset paths in the script (normally `assets/footage/scene01.mp4` through `scene05.mp4`). A source manifest is written to `assets/footage/pixabay_sources.json`.

## One-time setup

1. Sign in to your Pixabay account and open the API documentation: https://pixabay.com/api/docs/ . Your API key is shown in the documentation page when signed in.
2. In the project root, open your existing `.env` file and add:

   `PIXABAY_API_KEY=PASTE_YOUR_KEY_HERE`

   Do not share the key or commit `.env` to GitHub. Do not remove your other settings.
3. The downloader uses Python's standard library; no extra package is required for stock footage.

## Run from Anaconda Prompt / PowerShell

```powershell
conda activate viralurdu-clone
cd "C:\ViralUrdu-AI-5v2-VSCode-FIXED"
python -m pip install -r requirements-phase6.txt
python -m viralurdu.cinematic --script content/phase6_ai_future.json --out output/phase6-ai-future.mp4 --voice en-US-GuyNeural --rate=-3% --auto-footage
```

Or open the project in VS Code and click **Generate cinematic English sample (auto footage)** in the ViralUrdu AI control panel.

## Behaviour and important limits

- It downloads only clips whose configured asset files are missing; existing clips are reused.
- It searches Pixabay video results and prefers the large/medium MP4 variant when available.
- Scene search terms are in `content/phase6_ai_future.json`; edit them to improve relevance.
- The API key is sent to Pixabay's API as required by its documented API. Keep the key private.
- A source manifest is written to `assets/footage/pixabay_sources.json`. Review the source page and creator for every clip before publishing, especially for commercial use, recognizable people, trademarks, and other third-party rights. Follow the current Pixabay license and API terms; API availability does not guarantee every possible use is cleared.
- This is stock-footage retrieval, not generative video. Results may not perfectly match narration. Review the rendered video before publishing.
- If the key, network, quota, or search fails, the process stops with a clear error. You can add a properly licensed clip manually and rerun.
