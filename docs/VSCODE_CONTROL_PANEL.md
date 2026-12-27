# VS Code Control Panel (Windows)

This folder contains a local VS Code extension and Windows Task Scheduler scripts.

## Install the extension
1. Open the `ViralUrdu-AI-5v2` project folder in VS Code.
2. Open `vscode-extension` in a second VS Code window, or use **File → Open Folder** and select that folder.
3. Press `F5` to launch an Extension Development Host window.
4. In that new window, open the ViralUrdu project folder, then run **Ctrl+Shift+P → ViralUrdu AI: Open Control Panel**.
5. In VS Code Settings, search `ViralUrdu` and set the main Conda environment (`viralurdu` by default), clone environment (`viralurdu-clone`), and Conda executable if `conda` is not on PATH.

## What the controls do
- **Generate video** runs `python -m viralurdu.cli run --dry-run` in the main environment. It uses the pipeline's currently configured voice (Piper if configured); it does not automatically use OmniVoice.
- **Run cloned-voice demo** runs the existing fixed `content/ai_jobs_short.json` script with the experimental OmniVoice adapter in the clone environment. Hugging Face model access and dependencies must already work.
- **Discover topics**, **Check hardware**, and **Check Piper voice** run the corresponding existing CLI commands.
- **Enable daily schedule** registers two Windows tasks at 10:00 and 18:00 local time. Each runs the existing pipeline in dry-run mode, writes logs to `output/scheduled-logs`, and attempts a desktop message. **Disable daily schedule** removes these two tasks.

## Important limitations
- Keep the laptop on, awake, and the Windows user logged in at the scheduled times.
- Scheduled runs are sequential and do not publish to YouTube, Instagram, or TikTok.
- The current OmniVoice clone integration is a separate experimental fixed-script demo. The main daily topic-to-video pipeline has not yet been wired to OmniVoice.
- Topic discovery and video quality are not guaranteed; inspect each MP4 before publishing.
- The extension is an unpackaged local development extension, not a Marketplace installation. No administrator rights should be needed for per-user scheduled tasks, but Windows policy may restrict task registration.
