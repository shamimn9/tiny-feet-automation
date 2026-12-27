# Operations

## Daily operation

- Windows Task Scheduler launches the pipeline at 17:00 Europe/Berlin.
- The intended YouTube public release slot is 18:00 Europe/Berlin.
- The computer needs power and internet access during generation and upload.
- After YouTube accepts a scheduled upload, YouTube handles the public release.

## Manual operation

Use the desktop shortcut created on the Windows machine. Treat it as a live production action while auto-publishing is enabled. Do not launch it while another run is active.

## Recovery

Check pipeline status and the local log/report folders on the Windows machine. These runtime artifacts are intentionally ignored by Git and should remain local.
