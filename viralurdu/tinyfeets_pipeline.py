"""Unified CLI & orchestrator for the Tiny Feet$ daily automated YouTube Shorts pipeline."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .auto_producer import build_script
from .cinematic import render as render_cinematic
from .discovery import select_best_topic
from .publishers.youtube import next_publish_time_berlin, publish_scheduled, verify_channel_auth
from .qa import run_qa
from .reporting import generate_daily_reports
from .state_store import StateStore
from .stock_footage import get_credits_for_script
from .tinyfeets_config import TinyFeetsConfig, get_config


def _setup_logging(cfg: TinyFeetsConfig) -> Path:
    cfg.ensure_dirs()
    tz = ZoneInfo(cfg.timezone)
    log_file = cfg.logs_dir / f"tinyfeets_{datetime.now(tz):%Y%m%d}.log"
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    # Prevent duplicate handlers when called repeatedly in tests
    if not any(isinstance(h, logging.FileHandler) and Path(h.baseFilename) == log_file for h in root_logger.handlers):
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        root_logger.addHandler(fh)
    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in root_logger.handlers):
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        root_logger.addHandler(sh)
    return log_file


@contextmanager
def pipeline_lock(lock_path: Path, stale_seconds: int = 10800):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.is_file():
        age = time.time() - lock_path.stat().st_mtime
        if age < stale_seconds:
            raise RuntimeError(
                f"Another Tiny Feet$ pipeline run is active (lock: {lock_path}, age {int(age)}s). Aborting overlap."
            )
        logging.warning("Removing stale lock file older than %ds: %s", stale_seconds, lock_path)
        lock_path.unlink(missing_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    try:
        os.write(fd, f"{os.getpid()}:{datetime.now().isoformat()}\n".encode("utf-8"))
        os.close(fd)
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def effective_dry_run(cfg: TinyFeetsConfig, store: StateStore, force_dry_run: bool = False, allow_live_once: bool = False) -> bool:
    if force_dry_run:
        return True
    if allow_live_once:
        return False
    enabled = store.is_auto_publish_enabled() or cfg.auto_publish_env
    return not enabled


def run_pipeline(
    cfg: TinyFeetsConfig | None = None,
    *,
    force_dry_run: bool = False,
    allow_live_once: bool = False,
    category: str | None = None,
    voice: str | None = None,
    rate: str | None = None,
) -> dict:
    cfg = cfg or get_config()
    log_file = _setup_logging(cfg)
    store = StateStore(cfg.state_db_path, cfg.legacy_history_path)
    tz = ZoneInfo(cfg.timezone)
    now_local = datetime.now(tz)
    run_date = now_local.strftime("%Y-%m-%d")
    dry_run = effective_dry_run(cfg, store, force_dry_run=force_dry_run, allow_live_once=allow_live_once)
    chosen_voice = voice or cfg.voice
    chosen_rate = rate or cfg.speech_rate

    logger = logging.getLogger("tinyfeets")
    logger.info(
        "Starting Tiny Feet$ pipeline | date=%s | mode=%s | voice=%s | log=%s",
        run_date,
        "DRY_RUN" if dry_run else "LIVE_SCHEDULED",
        chosen_voice,
        log_file,
    )

    with pipeline_lock(cfg.lock_file_path):
        if not dry_run and store.has_published_for_date(run_date):
            msg = f"A video has already been published/scheduled for {run_date}. Skipping duplicate daily run."
            logger.info(msg)
            return {"status": "skipped_already_published", "message": msg, "run_date": run_date}

        job_id = store.create_job(run_date=run_date, dry_run=dry_run, category=category)
        try:
            # Step 1: Discover and verify topic with retry
            topic = None
            last_err: Exception | None = None
            for attempt in range(cfg.max_retries + 1):
                try:
                    topic = select_best_topic(
                        store=store,
                        categories=[category] if category else cfg.categories,
                        preferred_category=category,
                        max_age_days=cfg.max_topic_age_days,
                    )
                    break
                except Exception as exc:
                    last_err = exc
                    logger.warning("Topic discovery attempt %d failed: %s", attempt + 1, exc)
                    if attempt < cfg.max_retries:
                        time.sleep(2.0 * (attempt + 1))
            if topic is None:
                raise RuntimeError(f"Topic discovery failed: {last_err}")

            logger.info(
                "Selected topic [%s | score %.1f]: %s (source: %s)",
                topic.category, topic.score, topic.title, topic.publisher,
            )

            # Step 2: Generate script & research JSON
            script = build_script(
                topic.category,
                topic.to_dict(),
                topic.url_hash,
                channel_name=cfg.channel_name,
                channel_handle=cfg.channel_handle,
            )
            script["job_id"] = job_id
            script_path = cfg.scripts_dir / f"{topic.url_hash[:10]}.json"
            script_path.write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")

            store.update_job(
                job_id,
                status="script_ready",
                category=topic.category,
                topic_title=topic.title,
                topic_url_hash=topic.url_hash,
                source_urls_json=json.dumps(script.get("source_urls", []), ensure_ascii=False),
                script_path=str(script_path),
            )

            # Step 3: Render cinematic vertical Short with stock footage & Edge TTS
            stamp = now_local.strftime("%Y%m%d_%H%M")
            video_path = cfg.output_dir / f"tinyfeets_{stamp}_{topic.url_hash[:6]}.mp4"
            music_path = Path(cfg.music_file) if cfg.music_file else None
            if music_path and not music_path.is_absolute():
                music_path = cfg.music_dir / music_path

            render_info = None
            for attempt in range(cfg.max_retries + 1):
                try:
                    render_info = render_cinematic(
                        script_path=script_path,
                        output=video_path,
                        voice=chosen_voice,
                        rate=chosen_rate,
                        music=music_path,
                        auto_footage=True,
                        brand_label=cfg.channel_name,
                        state_store=store,
                        footage_providers=cfg.footage_providers,
                    )
                    break
                except Exception as exc:
                    last_err = exc
                    logger.warning("Render attempt %d failed: %s", attempt + 1, exc)
                    if attempt < cfg.max_retries:
                        time.sleep(3.0 * (attempt + 1))
            if render_info is None:
                raise RuntimeError(f"Video rendering failed: {last_err}")

            srt_path = Path(render_info["srt"])
            credits = render_info.get("credits") or get_credits_for_script(script_path, cfg.footage_dir)

            # Save rich video metadata JSON alongside MP4
            meta_path = video_path.with_suffix(".json")
            meta_path.write_text(
                json.dumps(
                    {
                        "job_id": job_id,
                        "channel": cfg.channel_name,
                        "handle": cfg.channel_handle,
                        "topic": topic.title,
                        "category": topic.category,
                        "source_url": topic.canonical_url,
                        "source_urls": script.get("source_urls", []),
                        "corroborating_sources": topic.corroborating_sources,
                        "published_at": topic.published_at,
                        "script": str(script_path),
                        "video": str(video_path),
                        "srt": str(srt_path),
                        "duration_seconds": render_info["duration_seconds"],
                        "footage_credits": credits,
                        "music_used": render_info.get("music_used"),
                        "dry_run": dry_run,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            # Step 4: Automated Quality Assurance gate
            qa_result = run_qa(
                video_path=video_path,
                srt_path=srt_path,
                script=script,
                credits=credits,
                min_duration=cfg.min_duration_seconds,
                max_duration=cfg.max_duration_seconds,
                expected_width=cfg.video_width,
                expected_height=cfg.video_height,
                state_store=store,
            )
            qa_path = video_path.with_suffix(".qa.json")
            qa_path.write_text(json.dumps(qa_result.to_dict(), indent=2), encoding="utf-8")

            store.update_job(
                job_id,
                video_path=str(video_path),
                srt_path=str(srt_path),
                video_sha256=qa_result.video_sha256,
                duration_seconds=qa_result.duration_seconds,
                qa_passed=1 if qa_result.passed else 0,
                qa_report_json=json.dumps(qa_result.to_dict(), ensure_ascii=False),
            )

            if not qa_result.passed:
                err_summary = "; ".join(qa_result.errors)
                logger.error("QA FAILED — publishing blocked: %s", err_summary)
                store.update_job(
                    job_id,
                    status="qa_failed",
                    upload_status="blocked_by_qa",
                    error_message=err_summary,
                )
                reports = generate_daily_reports(cfg, store)
                return {
                    "job_id": job_id,
                    "status": "qa_failed",
                    "qa": qa_result.to_dict(),
                    "video": str(video_path),
                    "reports": reports,
                }

            logger.info("QA PASSED (%.2fs, %dx%d, %d cues)", qa_result.duration_seconds, qa_result.width, qa_result.height, qa_result.subtitle_cues)

            # Step 5: YouTube Publishing / Scheduling (or dry-run validation)
            outcome = publish_scheduled(
                video_path=video_path,
                script=script,
                job_id=job_id,
                client_secrets=cfg.yt_client_secrets,
                token_file=cfg.yt_token_file,
                tz_name=cfg.timezone,
                publish_hour=cfg.publish_hour,
                publish_minute=cfg.publish_minute,
                min_lead_minutes=cfg.publish_min_lead_minutes,
                category_id=cfg.yt_category_id,
                expected_handle=cfg.channel_handle,
                credits=credits,
                state_store=store,
                dry_run=dry_run,
                max_retries=cfg.max_retries,
            )

            if not outcome.success:
                logger.error("Publish failed: %s", outcome.message)
                store.update_job(
                    job_id,
                    status="upload_failed",
                    upload_status="failed",
                    error_message=outcome.message,
                )
                reports = generate_daily_reports(cfg, store)
                return {
                    "job_id": job_id,
                    "status": "upload_failed",
                    "publish": outcome.to_dict(),
                    "reports": reports,
                }

            final_status = "dry_run_complete" if dry_run else "published_scheduled"
            store.mark_topic_used(topic.url_hash, job_id)
            store.update_job(
                job_id,
                status=final_status,
                upload_status="dry_run_validated" if dry_run else "scheduled",
                scheduled_publish_at=outcome.scheduled_publish_at,
                youtube_video_id=outcome.video_id,
                youtube_url=outcome.youtube_url,
            )

            # Mirror legacy history file for compatibility
            try:
                hist = json.loads(cfg.legacy_history_path.read_text(encoding="utf-8")) if cfg.legacy_history_path.is_file() else []
            except (OSError, json.JSONDecodeError):
                hist = []
            if topic.url_hash not in hist:
                hist.append(topic.url_hash)
                cfg.legacy_history_path.write_text(json.dumps(hist[-500:], indent=2), encoding="utf-8")

            reports = generate_daily_reports(cfg, store)
            logger.info(
                "Pipeline complete | status=%s | publish_at=%s | dashboard=%s",
                final_status,
                outcome.scheduled_publish_at,
                reports["html_dashboard"],
            )
            return {
                "job_id": job_id,
                "status": final_status,
                "topic": topic.to_dict(),
                "script": str(script_path),
                "video": str(video_path),
                "srt": str(srt_path),
                "qa": qa_result.to_dict(),
                "publish": outcome.to_dict(),
                "reports": reports,
            }

        except Exception as exc:
            logger.exception("Pipeline run %s failed", job_id)
            store.update_job(job_id, status="failed", error_message=str(exc))
            generate_daily_reports(cfg, store)
            raise


def cmd_status(cfg: TinyFeetsConfig, store: StateStore) -> int:
    next_slot = next_publish_time_berlin(
        hour=cfg.publish_hour,
        minute=cfg.publish_minute,
        tz_name=cfg.timezone,
        min_lead_minutes=cfg.publish_min_lead_minutes,
    )
    info = {
        "config": cfg.safe_summary(),
        "auto_publish_enabled": store.is_auto_publish_enabled() or cfg.auto_publish_env,
        "state_db_auto_publish": store.is_auto_publish_enabled(),
        "successful_e2e_runs": store.count_successful_e2e_runs(),
        "required_e2e_runs_to_enable": cfg.min_e2e_tests_to_enable,
        "total_uploads": store.count_uploads(),
        "next_publish_slot": next_slot,
        "recent_jobs": [
            {
                "job_id": j["job_id"],
                "status": j["status"],
                "dry_run": bool(j["dry_run"]),
                "qa_passed": j["qa_passed"],
                "duration_seconds": j["duration_seconds"],
                "topic_title": j["topic_title"],
                "youtube_url": j["youtube_url"],
            }
            for j in store.list_jobs(limit=5)
        ],
    }
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


def cmd_enable(cfg: TinyFeetsConfig, store: StateStore, force: bool = False) -> int:
    e2e = store.count_successful_e2e_runs()
    if not force and e2e < cfg.min_e2e_tests_to_enable:
        print(
            f"REFUSED: Only {e2e}/{cfg.min_e2e_tests_to_enable} successful E2E test runs completed. "
            "Complete required tests first, or pass --force after explicit review.",
            file=sys.stderr,
        )
        return 1
    if not force and not cfg.yt_token_file.is_file():
        print(
            f"REFUSED: YouTube OAuth token missing ({cfg.yt_token_file}). "
            "Run 'python -m viralurdu.tinyfeets_pipeline auth' first.",
            file=sys.stderr,
        )
        return 1
    store.set_auto_publish_enabled(True, reason="Enabled via CLI")
    print("AUTO-PUBLISH ENABLED for Tiny Feet$ (@tinyfeets786).")
    generate_daily_reports(cfg, store)
    return 0


def cmd_disable(cfg: TinyFeetsConfig, store: StateStore) -> int:
    store.set_auto_publish_enabled(False, reason="Disabled via CLI")
    print("AUTO-PUBLISH DISABLED. Pipeline is back in DRY RUN mode.")
    generate_daily_reports(cfg, store)
    return 0


def main() -> int:
    cfg = get_config()
    cfg.ensure_dirs()
    store = StateStore(cfg.state_db_path, cfg.legacy_history_path)

    parser = argparse.ArgumentParser(description="Tiny Feet$ automated YouTube Shorts pipeline")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run one complete production cycle")
    p_run.add_argument("--dry-run", action="store_true", help="Force dry-run (never uploads)")
    p_run.add_argument("--live", action="store_true", help="Allow live scheduled upload (requires OAuth & passing QA)")
    p_run.add_argument("--category", choices=cfg.categories, default=None)
    p_run.add_argument("--voice", default=None)
    p_run.add_argument("--rate", default=None)

    sub.add_parser("status", help="Show pipeline status and safe config")

    p_en = sub.add_parser("enable", help="Enable unattended public publishing")
    p_en.add_argument("--force", action="store_true", help="Override safety prerequisite checks")

    sub.add_parser("disable", help="Disable unattended publishing (return to DRY RUN)")
    sub.add_parser("auth", help="Run YouTube OAuth setup and verify channel handle")
    sub.add_parser("report", help="Regenerate daily JSON/Markdown/HTML dashboard reports")

    p_qa = sub.add_parser("qa", help="Run QA checks on an existing video and script")
    p_qa.add_argument("--video", required=True)
    p_qa.add_argument("--script", required=True)
    p_qa.add_argument("--srt", default=None)

    args = parser.parse_args()

    if args.cmd == "run":
        result = run_pipeline(
            cfg,
            force_dry_run=args.dry_run,
            allow_live_once=args.live and not args.dry_run,
            category=args.category,
            voice=args.voice,
            rate=args.rate,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result.get("status") in ("dry_run_complete", "published_scheduled", "skipped_already_published") else 1
    if args.cmd == "status":
        return cmd_status(cfg, store)
    if args.cmd == "enable":
        return cmd_enable(cfg, store, force=args.force)
    if args.cmd == "disable":
        return cmd_disable(cfg, store)
    if args.cmd == "auth":
        _setup_logging(cfg)
        info = verify_channel_auth(cfg.yt_client_secrets, cfg.yt_token_file, cfg.channel_handle, interactive=True)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0 if info.get("handle_matches") else 1
    if args.cmd == "report":
        out = generate_daily_reports(cfg, store)
        print(json.dumps(out, indent=2))
        return 0
    if args.cmd == "qa":
        vp = Path(args.video)
        sp = Path(args.script)
        srt = Path(args.srt) if args.srt else vp.with_suffix(".srt")
        script = json.loads(sp.read_text(encoding="utf-8"))
        credits = get_credits_for_script(sp, cfg.footage_dir)
        res = run_qa(
            video_path=vp,
            srt_path=srt,
            script=script,
            credits=credits,
            min_duration=cfg.min_duration_seconds,
            max_duration=cfg.max_duration_seconds,
            expected_width=cfg.video_width,
            expected_height=cfg.video_height,
            state_store=store,
        )
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if res.passed else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
