# Sentence-synchronised subtitles (Phase 6.2)

The cinematic renderer now synthesizes each narration sentence as its own Edge TTS audio segment. It measures each generated segment with ffprobe, renders that sentence as the visible subtitle for the matching video segment, and writes sentence-level timestamps to the accompanying SRT file. This avoids assigning one static summary caption to an entire scene.

Run the usual Phase 6.1 command:

```powershell
conda activate viralurdu-clone
python -m pip install -r requirements-phase6.txt
python -m viralurdu.cinematic --script content/phase6_ai_future.json --out output/phase6-ai-future.mp4 --voice en-US-GuyNeural --rate=-3% --auto-footage
```

The MP4 has subtitles burned into the picture. A matching `.srt` file is also written next to the MP4. Sentence splitting follows `.`, `?`, and `!`; abbreviations may need punctuation adjustments in the script. Timing is based on the duration of each separately generated TTS sentence, so review the final render before publishing.
