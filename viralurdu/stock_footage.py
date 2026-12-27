"""Fetch scene-matched stock video from Pexels and Pixabay with caching and rate-limit handling.

Supports both official APIs using PEXELS_API_KEY and/or PIXABAY_API_KEY from the
project-root .env file (or process environment). Never logs API keys.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import time
import urllib.error
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
PIXABAY_API = "https://pixabay.com/api/videos/"
PEXELS_API = "https://api.pexels.com/videos/search"
USER_AGENT = "TinyFeetsBot/1.0 (+https://youtube.com/@tinyfeets786)"

CATEGORY_FALLBACKS = {
    "AI": ["artificial intelligence", "robot technology", "computer data"],
    "Technology": ["modern technology", "computer chip", "digital innovation"],
    "Science": ["science laboratory", "scientific research", "microscope lab"],
    "Business": ["business office", "business meeting", "financial chart"],
    "Innovation": ["rocket launch", "astronomy space", "future technology"],
    "Space & Innovation": ["space rocket", "astronomy space", "space technology"],
}

GENERIC_FALLBACKS = ["technology innovation", "modern city night", "computer screen"]


def load_project_env(root: Path = ROOT) -> None:
    env_file = root / ".env"
    if not env_file.is_file():
        return
    for raw in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _http_json_with_retry(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 45,
    max_retries: int = 3,
) -> dict:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            req = Request(url, headers=req_headers)
            with urlopen(req, timeout=timeout) as response:
                remaining = response.headers.get("X-RateLimit-Remaining")
                if remaining is not None:
                    try:
                        if int(remaining) <= 2:
                            logger.info("Stock API rate limit low (%s remaining); pausing.", remaining)
                            time.sleep(2.0)
                    except ValueError:
                        pass
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429 or 500 <= exc.code < 600:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait = float(retry_after) if retry_after else min(30.0, 2.0 ** (attempt + 1))
                except ValueError:
                    wait = min(30.0, 2.0 ** (attempt + 1))
                if attempt < max_retries:
                    logger.warning("Stock API HTTP %s; retrying in %.1fs.", exc.code, wait)
                    time.sleep(wait)
                    continue
            raise RuntimeError(f"Stock API request failed with HTTP {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < max_retries:
                wait = min(15.0, 2.0 ** (attempt + 1))
                logger.warning("Stock API network error; retrying in %.1fs: %s", wait, exc)
                time.sleep(wait)
                continue
            raise RuntimeError(f"Stock API network failure: {exc}") from exc
    raise RuntimeError(f"Stock API failed after retries: {last_err}")


def download(url: str, target: Path, max_retries: int = 2) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(req, timeout=180) as response, tmp.open("wb") as out:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            if not tmp.exists() or tmp.stat().st_size < 1024:
                raise RuntimeError("Downloaded video file is empty or incomplete.")
            tmp.replace(target)
            return
        except Exception as exc:
            last_err = exc
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            if attempt < max_retries:
                time.sleep(2.0 * (attempt + 1))
                continue
    raise RuntimeError(f"Video download failed: {last_err}")


def _choose_pixabay_variant(hit: dict) -> dict | None:
    videos = hit.get("videos") or {}
    for quality in ("large", "medium", "small", "tiny"):
        item = videos.get(quality) or {}
        url = item.get("url")
        if url:
            return {
                "url": url,
                "quality": quality,
                "width": int(item.get("width") or 0),
                "height": int(item.get("height") or 0),
            }
    return None


def _score_clip(width: int, height: int, duration: float) -> float:
    score = 0.0
    if height > width and height > 0:
        score += 40.0  # Portrait/vertical ideal for 9:16 Shorts
    elif height >= 720 and width >= 1280:
        score += 20.0
    if max(width, height) >= 1080:
        score += 15.0
    if 6.0 <= duration <= 30.0:
        score += 15.0
    elif duration >= 4.0:
        score += 5.0
    return score


def _search_pixabay(query: str, api_key: str, exclude_ids: set[str]) -> dict | None:
    params = urlencode({
        "key": api_key,
        "q": query,
        "per_page": 20,
        "safesearch": "true",
    })
    payload = _http_json_with_retry(f"{PIXABAY_API}?{params}")
    candidates = []
    for hit in payload.get("hits", []):
        vid_id = str(hit.get("id", ""))
        if not vid_id or f"pixabay:{vid_id}" in exclude_ids:
            continue
        variant = _choose_pixabay_variant(hit)
        if not variant:
            continue
        dur = float(hit.get("duration") or 0.0)
        sc = _score_clip(variant["width"], variant["height"], dur)
        candidates.append((sc, {
            "provider": "pixabay",
            "remote_id": vid_id,
            "video_url": variant["url"],
            "quality": variant["quality"],
            "width": variant["width"],
            "height": variant["height"],
            "duration_seconds": dur,
            "source_page": hit.get("pageURL", ""),
            "creator": hit.get("user", "unknown"),
            "tags": hit.get("tags", ""),
            "search_query": query,
        }))
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def _search_pexels(query: str, api_key: str, exclude_ids: set[str]) -> dict | None:
    params = urlencode({
        "query": query,
        "per_page": 15,
        "orientation": "portrait",
    })
    payload = _http_json_with_retry(f"{PEXELS_API}?{params}", headers={"Authorization": api_key})
    candidates = []
    for video in payload.get("videos", []):
        vid_id = str(video.get("id", ""))
        if not vid_id or f"pexels:{vid_id}" in exclude_ids:
            continue
        files = [f for f in (video.get("video_files") or []) if f.get("link") and "mp4" in (f.get("file_type") or "mp4")]
        if not files:
            continue
        # Prefer HD portrait MP4 closest to 1080x1920
        files.sort(
            key=lambda f: (
                1 if int(f.get("height") or 0) >= int(f.get("width") or 0) else 0,
                1 if 720 <= int(f.get("width") or 0) <= 1440 else 0,
                int(f.get("height") or 0),
            ),
            reverse=True,
        )
        chosen = files[0]
        w = int(chosen.get("width") or 0)
        h = int(chosen.get("height") or 0)
        dur = float(video.get("duration") or 0.0)
        user = video.get("user") or {}
        candidates.append((_score_clip(w, h, dur), {
            "provider": "pexels",
            "remote_id": vid_id,
            "video_url": chosen["link"],
            "quality": chosen.get("quality") or f"{w}x{h}",
            "width": w,
            "height": h,
            "duration_seconds": dur,
            "source_page": video.get("url", ""),
            "creator": user.get("name", "unknown"),
            "tags": query,
            "search_query": query,
        }))
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def _normalise_query(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9\s-]", " ", value or "")
    words = value.lower().split()
    stop = {
        "latest", "news", "story", "report", "says", "said", "what", "why",
        "how", "the", "and", "for", "with", "from", "about", "after",
        "before", "into", "this", "that", "their", "your", "breaking", "update",
    }
    words = [w for w in words if w not in stop]
    return " ".join(words[:5]).strip()


def build_search_queries(scene: dict, data: dict) -> list[str]:
    category = str(data.get("category") or "Technology")
    candidates = [
        scene.get("search_terms", ""),
        scene.get("visual_keywords", ""),
        scene.get("title", ""),
    ]
    candidates.extend(CATEGORY_FALLBACKS.get(category, []))
    candidates.extend(GENERIC_FALLBACKS)
    queries = []
    for candidate in candidates:
        query = _normalise_query(str(candidate))
        if query and query not in queries:
            queries.append(query)
    return queries[:8]


def _read_manifest(path: Path) -> list[dict]:
    try:
        if path.is_file():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                return loaded
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _write_manifest(path: Path, entries: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")


def _active_providers(preferred: list[str] | None = None) -> list[tuple[str, str]]:
    order = preferred or [
        p.strip().lower()
        for p in os.getenv("TINYFEETS_FOOTAGE_PROVIDERS", "pexels,pixabay").split(",")
        if p.strip()
    ]
    available: list[tuple[str, str]] = []
    for name in order:
        if name == "pexels":
            key = os.getenv("PEXELS_API_KEY", "").strip()
            if key:
                available.append(("pexels", key))
        elif name == "pixabay":
            key = os.getenv("PIXABAY_API_KEY", "").strip()
            if key:
                available.append(("pixabay", key))
    return available


def fetch_for_script(
    script_path: Path,
    footage_dir: Path | None = None,
    providers: list[str] | None = None,
    state_store: Any | None = None,
) -> list[Path]:
    """Fetch missing stock video clips for a script and return local paths.

    Stores manifests under ROOT/assets/footage/sources_manifest.json and populates
    sidecar attribution data in <script_id>_credits.json next to the footage.
    """
    load_project_env(ROOT)
    active = _active_providers(providers)
    if not active:
        raise RuntimeError(
            "No stock footage API key configured. Set PIXABAY_API_KEY and/or PEXELS_API_KEY in .env."
        )

    target_dir = (footage_dir or (ROOT / "assets" / "footage")).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(script_path.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])
    if not scenes:
        raise ValueError("Script has no scenes.")

    manifest_path = target_dir / "sources_manifest.json"
    manifest = _read_manifest(manifest_path)

    # Also index legacy manifest in content/assets/footage if present (read-only lookup)
    legacy_manifest = _read_manifest(ROOT / "content" / "assets" / "footage" / "pixabay_sources.json")
    manifest_by_name: dict[str, dict] = {}
    for entry in legacy_manifest + manifest:
        f = entry.get("file", "")
        if f:
            manifest_by_name[Path(f).name] = entry

    used_remote_ids: set[str] = set()
    results: list[Path] = []
    credits: list[dict] = []

    for i, scene in enumerate(scenes, 1):
        asset = Path(scene.get("asset", f"../../assets/footage/scene{i:02d}.mp4"))
        target = asset if asset.is_absolute() else (script_path.parent / asset).resolve()
        if target.is_file() and target.stat().st_size > 1024:
            print(f"[footage] Scene {i}: existing clip kept: {target.name}", flush=True)
            results.append(target)
            existing_meta = manifest_by_name.get(target.name)
            if existing_meta:
                credits.append(existing_meta)
                if existing_meta.get("provider") and existing_meta.get("video_id"):
                    used_remote_ids.add(f"{str(existing_meta['provider']).lower()}:{existing_meta['video_id']}")
            continue

        queries = build_search_queries(scene, data)
        selected: dict | None = None
        for provider_name, api_key in active:
            for query in queries:
                print(f"[footage] Scene {i}: searching {provider_name} for: {query}", flush=True)
                try:
                    if provider_name == "pexels":
                        selected = _search_pexels(query, api_key, used_remote_ids)
                    else:
                        selected = _search_pixabay(query, api_key, used_remote_ids)
                except RuntimeError as exc:
                    logger.warning("Scene %d search error on %s (%s): %s", i, provider_name, query, exc)
                    continue
                if selected:
                    break
                time.sleep(0.25)
            if selected:
                break

        if not selected:
            raise RuntimeError(
                f"No suitable stock video found for scene {i} across providers "
                f"({', '.join(p for p, _ in active)}) after trying: {', '.join(queries)}."
            )

        remote_key = f"{selected['provider']}:{selected['remote_id']}"
        used_remote_ids.add(remote_key)

        # Reuse cached file if already downloaded in StateStore
        reused_from_cache = False
        if state_store is not None:
            cached = state_store.get_cached_footage(selected["provider"], selected["remote_id"])
            if cached and Path(cached["local_path"]).is_file() and Path(cached["local_path"]).stat().st_size > 1024:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cached["local_path"], target)
                reused_from_cache = True
                print(f"[footage] Scene {i}: reused cached {remote_key} -> {target.name}", flush=True)

        if not reused_from_cache:
            print(
                f"[footage] Downloading {selected['provider']} video {selected['remote_id']} "
                f"({selected['quality']}, {selected['width']}x{selected['height']}) -> {target.name}",
                flush=True,
            )
            download(selected["video_url"], target)

        try:
            relative_file = str(target.relative_to(ROOT))
        except ValueError:
            relative_file = str(target)

        record = {
            "scene": i,
            "file": relative_file,
            "provider": selected["provider"].title(),
            "video_id": selected["remote_id"],
            "source_page": selected["source_page"],
            "user": selected["creator"],
            "tags": selected["tags"],
            "width": selected["width"],
            "height": selected["height"],
            "duration_seconds": selected["duration_seconds"],
            "search_query": selected["search_query"],
            "downloaded_at_unix": int(time.time()),
        }
        manifest.append(record)
        credits.append(record)
        _write_manifest(manifest_path, manifest)

        if state_store is not None:
            state_store.cache_footage(
                provider=selected["provider"],
                remote_id=str(selected["remote_id"]),
                local_path=str(target),
                source_page=selected["source_page"],
                creator=selected["creator"],
                tags=selected["tags"],
                search_query=selected["search_query"],
                width=selected["width"],
                height=selected["height"],
                duration_seconds=selected["duration_seconds"],
            )

        print(
            f"[footage] Source page: {selected['source_page']} | creator: {selected['creator']}",
            flush=True,
        )
        results.append(target)
        time.sleep(0.35)

    # Save per-script credits for QA & YouTube description attribution
    credits_path = target_dir / f"{data.get('id', script_path.stem)}_credits.json"
    _write_manifest(credits_path, credits)
    return results


def get_credits_for_script(script_path: Path, footage_dir: Path | None = None) -> list[dict]:
    target_dir = (footage_dir or (ROOT / "assets" / "footage")).resolve()
    data = json.loads(script_path.read_text(encoding="utf-8"))
    credits_path = target_dir / f"{data.get('id', script_path.stem)}_credits.json"
    if credits_path.is_file():
        return _read_manifest(credits_path)
    # Fallback lookup from combined manifests
    combined = _read_manifest(ROOT / "content" / "assets" / "footage" / "pixabay_sources.json") + _read_manifest(
        target_dir / "sources_manifest.json"
    )
    by_name = {Path(e.get("file", "")).name: e for e in combined if e.get("file")}
    out = []
    for scene in data.get("scenes", []):
        name = Path(scene.get("asset", "")).name
        if name in by_name:
            out.append(by_name[name])
    return out
