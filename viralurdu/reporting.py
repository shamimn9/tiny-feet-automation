"""Daily JSON, Markdown, and HTML dashboard reporting for Tiny Feet$."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .state_store import StateStore
from .tinyfeets_config import TinyFeetsConfig


def _safe_json_loads(raw: str | None, fallback):
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return fallback


def generate_daily_reports(cfg: TinyFeetsConfig, store: StateStore, limit: int = 15) -> dict:
    """Generate JSON, Markdown, and HTML dashboard reports in logs/."""
    cfg.ensure_dirs()
    tz = ZoneInfo(cfg.timezone)
    now = datetime.now(tz)
    date_tag = now.strftime("%Y%m%d")
    jobs = store.list_jobs(limit=limit)
    latest = jobs[0] if jobs else None
    e2e_ok = store.count_successful_e2e_runs()
    auto_pub = store.is_auto_publish_enabled() or cfg.auto_publish_env

    payload = {
        "generated_at": now.isoformat(timespec="seconds"),
        "channel": f"{cfg.channel_name} ({cfg.channel_handle})",
        "timezone": cfg.timezone,
        "auto_publish_enabled": auto_pub,
        "successful_e2e_runs": e2e_ok,
        "total_uploads": store.count_uploads(),
        "config": cfg.safe_summary(),
        "latest_job": _format_job(latest) if latest else None,
        "recent_jobs": [_format_job(j) for j in jobs],
    }

    reports_dir = cfg.logs_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = reports_dir / f"report_{date_tag}.json"
    md_path = reports_dir / f"report_{date_tag}.md"
    html_path = cfg.logs_dir / "latest_report.html"

    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_render_markdown(payload), encoding="utf-8")
    html_path.write_text(_render_html(payload), encoding="utf-8")

    return {
        "json_report": str(json_path),
        "markdown_report": str(md_path),
        "html_dashboard": str(html_path),
    }


def _format_job(job: dict) -> dict:
    qa = _safe_json_loads(job.get("qa_report_json"), {})
    sources = _safe_json_loads(job.get("source_urls_json"), [])
    return {
        "job_id": job.get("job_id"),
        "run_date": job.get("run_date"),
        "status": job.get("status"),
        "dry_run": bool(job.get("dry_run")),
        "category": job.get("category"),
        "topic_title": job.get("topic_title"),
        "source_urls": sources,
        "script_path": job.get("script_path"),
        "video_path": job.get("video_path"),
        "srt_path": job.get("srt_path"),
        "duration_seconds": job.get("duration_seconds"),
        "qa_passed": None if job.get("qa_passed") is None else bool(job.get("qa_passed")),
        "qa_errors": qa.get("errors", []),
        "qa_checks": qa.get("checks", {}),
        "upload_status": job.get("upload_status"),
        "scheduled_publish_at": job.get("scheduled_publish_at"),
        "youtube_video_id": job.get("youtube_video_id"),
        "youtube_url": job.get("youtube_url"),
        "error_message": job.get("error_message"),
        "created_at": job.get("created_at"),
    }


def _render_markdown(payload: dict) -> str:
    lines = [
        f"# {payload['channel']} — Daily Pipeline Report",
        "",
        f"- **Generated:** {payload['generated_at']}",
        f"- **Auto-publish enabled:** {'YES' if payload['auto_publish_enabled'] else 'NO (DRY RUN)'}",
        f"- **Successful E2E runs:** {payload['successful_e2e_runs']}",
        f"- **Total uploads recorded:** {payload['total_uploads']}",
        "",
    ]
    latest = payload.get("latest_job")
    if latest:
        lines += [
            "## Latest Job",
            "",
            f"- **Job ID:** `{latest['job_id']}`",
            f"- **Status:** `{latest['status']}` ({'DRY RUN' if latest['dry_run'] else 'LIVE'})",
            f"- **Category:** {latest.get('category') or '-'}",
            f"- **Topic:** {latest.get('topic_title') or '-'}",
            f"- **Duration:** {latest.get('duration_seconds') or '-'}s",
            f"- **QA Passed:** {latest.get('qa_passed')}",
            f"- **Script:** `{latest.get('script_path') or '-'}`",
            f"- **Video:** `{latest.get('video_path') or '-'}`",
            f"- **Upload Status:** `{latest.get('upload_status') or '-'}`",
            f"- **Scheduled Publish:** `{latest.get('scheduled_publish_at') or '-'}`",
            f"- **YouTube URL:** {latest.get('youtube_url') or '-'}",
            "",
            "### Sources",
        ]
        for u in latest.get("source_urls") or []:
            lines.append(f"- {u}")
        if not latest.get("source_urls"):
            lines.append("- None recorded")
        if latest.get("qa_errors"):
            lines += ["", "### QA Errors"]
            for err in latest["qa_errors"]:
                lines.append(f"- {err}")
        if latest.get("error_message"):
            lines += ["", f"### Error Details\n\n`{latest['error_message']}`"]
    else:
        lines.append("No pipeline jobs recorded yet.")
    return "\n".join(lines) + "\n"


def _render_html(payload: dict) -> str:
    esc = html.escape
    badge_color = "#16a34a" if payload["auto_publish_enabled"] else "#d97706"
    badge_text = "AUTO-PUBLISH ENABLED" if payload["auto_publish_enabled"] else "DRY RUN MODE (SAFE)"

    rows = []
    for j in payload["recent_jobs"]:
        qa_str = "PASS" if j["qa_passed"] is True else ("FAIL" if j["qa_passed"] is False else "-")
        qa_cls = "ok" if j["qa_passed"] is True else ("bad" if j["qa_passed"] is False else "muted")
        yt_cell = (
            f'<a href="{esc(j["youtube_url"])}" target="_blank">{esc(j["youtube_video_id"] or "Open")}</a>'
            if j.get("youtube_url")
            else esc(j.get("upload_status") or "-")
        )
        src_links = "<br>".join(
            f'<a href="{esc(u)}" target="_blank">source {idx}</a>'
            for idx, u in enumerate((j.get("source_urls") or [])[:3], 1)
        ) or "-"
        err_html = f'<div class="err">{esc(j["error_message"])}</div>' if j.get("error_message") else ""
        rows.append(
            f"<tr>"
            f"<td><code>{esc(j['job_id'])}</code><br><small>{esc(j['run_date'] or '')}</small></td>"
            f"<td><span class='pill'>{esc(j['status'])}</span><br><small>{'DRY' if j['dry_run'] else 'LIVE'}</small></td>"
            f"<td><strong>{esc(j.get('category') or '-')}</strong><br>{esc(j.get('topic_title') or '-')}{err_html}</td>"
            f"<td>{src_links}</td>"
            f"<td>{esc(str(round(j['duration_seconds'], 1)) + 's' if j.get('duration_seconds') else '-')}</td>"
            f"<td class='{qa_cls}'>{qa_str}</td>"
            f"<td>{yt_cell}<br><small>{esc(j.get('scheduled_publish_at') or '')}</small></td>"
            f"</tr>"
        )

    table_rows = "\n".join(rows) if rows else "<tr><td colspan='7'>No jobs recorded yet.</td></tr>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(payload['channel'])} Pipeline Dashboard</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; background:#0b1220; color:#e5e7eb; margin:0; padding:24px; }}
  .wrap {{ max-width:1280px; margin:0 auto; }}
  header {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:20px; }}
  .badge {{ background:{badge_color}; color:#fff; padding:6px 14px; border-radius:999px; font-weight:600; font-size:13px; }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin-bottom:20px; }}
  .card {{ background:#111c33; border:1px solid #1f2f4d; border-radius:12px; padding:14px 16px; }}
  .card .k {{ color:#94a3b8; font-size:12px; text-transform:uppercase; }}
  .card .v {{ font-size:22px; font-weight:700; margin-top:4px; }}
  table {{ width:100%; border-collapse:collapse; background:#111c33; border-radius:12px; overflow:hidden; font-size:13px; }}
  th, td {{ padding:10px 12px; border-bottom:1px solid #1f2f4d; text-align:left; vertical-align:top; }}
  th {{ background:#0f172a; color:#94a3b8; font-weight:600; }}
  a {{ color:#38bdf8; text-decoration:none; }}
  .ok {{ color:#4ade80; font-weight:700; }}
  .bad {{ color:#f87171; font-weight:700; }}
  .muted {{ color:#94a3b8; }}
  .pill {{ background:#1e293b; padding:2px 8px; border-radius:6px; font-size:12px; }}
  .err {{ color:#fca5a5; font-size:12px; margin-top:4px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1 style="margin:0">{esc(payload['channel'])} — Daily Shorts Dashboard</h1>
      <div style="color:#94a3b8;font-size:13px;margin-top:4px">Updated {esc(payload['generated_at'])} ({esc(payload['timezone'])})</div>
    </div>
    <span class="badge">{badge_text}</span>
  </header>
  <div class="cards">
    <div class="card"><div class="k">Successful E2E Runs</div><div class="v">{payload['successful_e2e_runs']}</div></div>
    <div class="card"><div class="k">Total Uploads</div><div class="v">{payload['total_uploads']}</div></div>
    <div class="card"><div class="k">Publish Slot</div><div class="v">{esc(payload['config']['publish_time'])}</div></div>
    <div class="card"><div class="k">Voice</div><div class="v" style="font-size:16px">{esc(payload['config']['voice'])}</div></div>
  </div>
  <table>
    <thead>
      <tr><th>Job</th><th>Status</th><th>Topic</th><th>Sources</th><th>Duration</th><th>QA</th><th>YouTube / Schedule</th></tr>
    </thead>
    <tbody>
      {table_rows}
    </tbody>
  </table>
</div>
</body>
</html>
"""
