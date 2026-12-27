"""Phase 7 / Tiny Feet$: discover current stories, build sourced 45-60s scripts, and render."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ["AI", "Technology", "Science", "Business", "Space & Innovation"]
FEEDS = {
    "AI": ["https://news.google.com/rss/search?q=artificial+intelligence+when:7d&hl=en-US&gl=US&ceid=US:en"],
    "Technology": ["https://news.google.com/rss/search?q=technology+innovation+when:7d&hl=en-US&gl=US&ceid=US:en"],
    "Science": ["https://news.google.com/rss/search?q=science+research+discovery+when:7d&hl=en-US&gl=US&ceid=US:en"],
    "Business": ["https://news.google.com/rss/search?q=business+economy+companies+when:7d&hl=en-US&gl=US&ceid=US:en"],
    "Space & Innovation": ["https://news.google.com/rss/search?q=space+NASA+astronomy+innovation+when:7d&hl=en-US&gl=US&ceid=US:en"],
}

CATEGORY_SCENE_QUERIES: dict[str, list[str]] = {
    "AI": [
        "artificial intelligence computer",
        "neural network technology",
        "data center server",
        "software developer coding",
        "futuristic robot technology",
    ],
    "Technology": [
        "modern technology circuit",
        "computer microchip closeup",
        "engineer laboratory tech",
        "developer laptop screen",
        "future city skyline night",
    ],
    "Science": [
        "science laboratory research",
        "scientist microscope lab",
        "dna biology research",
        "chemistry glass tubes",
        "space earth science",
    ],
    "Business": [
        "modern office skyscraper",
        "business team meeting",
        "stock market data chart",
        "corporate strategy desk",
        "global city night lights",
    ],
    "Innovation": [
        "rocket launch night",
        "astronaut space station",
        "planet earth from space",
        "engineering prototype lab",
        "futuristic innovation city",
    ],
    "Space & Innovation": [
        "rocket launch night",
        "astronaut space station",
        "planet earth from space",
        "space telescope stars",
        "futuristic space technology",
    ],
}

CATEGORY_HASHTAGS: dict[str, list[str]] = {
    "AI": ["#AI", "#ArtificialIntelligence", "#TechNews", "#Innovation", "#Shorts"],
    "Technology": ["#Technology", "#TechNews", "#FutureTech", "#Innovation", "#Shorts"],
    "Science": ["#Science", "#Research", "#Discovery", "#TechAndScience", "#Shorts"],
    "Business": ["#Business", "#TechBusiness", "#Economy", "#Innovation", "#Shorts"],
    "Innovation": ["#Innovation", "#Space", "#FutureTech", "#Science", "#Shorts"],
    "Space & Innovation": ["#Space", "#NASA", "#Innovation", "#Science", "#Shorts"],
}


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def _strip_publisher_suffix(title: str) -> str:
    text = clean(title)
    m = re.match(r"^(.*?)\s+[-–—|]\s+([A-Za-z0-9.&' ]{2,40})$", text)
    if m and len(m.group(1).split()) >= 4 and len(m.group(2).split()) <= 5:
        text = m.group(1).strip()
    return text.rstrip(" .")


def _clean_summary_sentences(summary: str, max_chars: int = 240) -> str:
    """Return complete, clean sentences from the source summary without cutting mid-sentence."""
    text = re.sub(r"\s+", " ", (summary or "")).strip()
    if not text:
        return ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    kept: list[str] = []
    total = 0
    for sent in sentences:
        # Skip WordPress/RSS truncated tail fragments like "... according […]"
        if "[…]" in sent or "[...]" in sent:
            continue
        if len(sent) < 20:
            continue
        if total + len(sent) <= max_chars or not kept:
            if len(sent) > max_chars + 40 and not kept:
                # Last resort: cut at word boundary and end cleanly with a period.
                trimmed = sent[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:-")
                kept.append(trimmed + ".")
                break
            if not sent.endswith((".", "!", "?")):
                sent += "."
            kept.append(sent)
            total += len(sent) + 1
        else:
            break
    return " ".join(kept).strip()


def _extract_visual_keywords(title: str, category: str) -> str:
    stop = {
        "a", "an", "the", "and", "or", "but", "for", "with", "from", "about", "after",
        "before", "into", "over", "under", "new", "says", "said", "will", "could",
        "how", "why", "what", "when", "this", "that", "their", "your", "more", "than",
        "just", "first", "next", "make", "makes", "report", "breaking", "latest",
    }
    words = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", title) if w.lower() not in stop]
    if len(words) >= 2:
        return " ".join(words[:3])
    return CATEGORY_SCENE_QUERIES.get(category, ["modern technology"])[0]


def _word_count(text: str) -> int:
    return len(text.split())


def collect(category: str):
    entries = []
    for url in FEEDS[category]:
        request = urllib.request.Request(url, headers={"User-Agent": "TinyFeetsBot/1.0"})
        with urllib.request.urlopen(request, timeout=25) as response:
            root = ET.fromstring(response.read())
        for item in root.findall(".//item")[:25]:
            title = clean(item.findtext("title", ""))
            summary = clean(item.findtext("description", ""))
            link = item.findtext("link", "")
            if title and link:
                entries.append({
                    "title": title,
                    "summary": summary,
                    "url": link,
                    "published": item.findtext("pubDate", ""),
                    "source": "Google News RSS",
                })
    return entries


def history_path():
    return ROOT / "data" / "phase7_history.json"


def load_history():
    p = history_path()
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def choose_story(category: str, entries: list[dict]):
    used = set(load_history())
    candidates = []
    for e in entries:
        key = hashlib.sha256(e["url"].encode()).hexdigest()
        if key not in used:
            candidates.append((e, key))
    if not candidates:
        raise RuntimeError(
            f"No unused {category} stories found in RSS feeds. Try again later or clear data/phase7_history.json."
        )
    return candidates[0]


def build_script(
    category: str,
    story: dict,
    key: str,
    channel_name: str = "Tiny Feet$",
    channel_handle: str = "@tinyfeets786",
) -> dict:
    """Build a fact-grounded 45-60 second English YouTube Shorts script with 5 scenes."""
    headline = _strip_publisher_suffix(story.get("title", "Breaking update"))
    source_label = clean(story.get("source") or "recent reporting")
    raw_summary = story.get("summary", "").strip()
    summary = _clean_summary_sentences(raw_summary, max_chars=230)
    if len(summary) < 45:
        summary = f"According to {source_label}, this {category.lower()} development centers on {headline}."

    corroborating = story.get("corroborating_sources") or []
    corr_note = ""
    if corroborating:
        other_names = ", ".join(dict.fromkeys(c.get("source", "") for c in corroborating if c.get("source")))
        if other_names:
            corr_note = f" Similar coverage is also being reported by {other_names}."

    cat_lower = category.lower()
    hook_sentence = f"Stop scrolling. A major shift in {cat_lower} just made headlines: {headline}."
    # Ensure headline ending doesn't double punctuation
    hook_sentence = re.sub(r"([?!])\.$", r"\1", hook_sentence)

    sentences = [
        hook_sentence,
        f"Here is what we know from {source_label}. {summary}",
        (
            f"Why does this matter right now? Because moves like this signal where {cat_lower} is heading next, "
            f"shaping how teams build, compete, and adapt over the coming months.{corr_note}"
        ),
        (
            "Still, stay skeptical of quick headlines. Real impact depends on execution, independent testing, "
            "and verified follow-through, so we always link the original reporting below."
        ),
        (
            f"What do you think happens next? Drop your take in the comments, "
            f"and subscribe to {channel_name} for sharp daily updates in under sixty seconds."
        ),
    ]

    # Calibrate total narration length toward ~115-140 words (~47-57s at Edge TTS en-US-GuyNeural default rate)
    total_words = sum(_word_count(s) for s in sentences)
    if total_words < 110:
        sentences[3] = (
            "Still, a headline is only part of the picture. Real impact depends on long-term execution, "
            "independent verification, costs, and how fast people actually adopt it. "
            "Always check the original reporting linked in the description before jumping to conclusions."
        )
    elif total_words > 142:
        shorter_summary = _clean_summary_sentences(raw_summary, max_chars=155)
        if len(shorter_summary) >= 40:
            sentences[1] = f"Here is what {source_label} reports. {shorter_summary}"

    # Build scene metadata & stock search queries
    queries = list(CATEGORY_SCENE_QUERIES.get(category, CATEGORY_SCENE_QUERIES["Technology"]))
    # Use a focused topic keyword for scene 1 to make the opening visual feel relevant
    queries[0] = _extract_visual_keywords(headline, category)

    scene_titles = [
        "Breaking Update",
        "Key Details",
        "Why It Matters",
        "Keep Context",
        "Your Take?",
    ]
    visual_descriptions = [
        f"Cinematic opening shot reflecting {headline}",
        f"Realistic b-roll supporting {cat_lower} news details",
        f"Dynamic visual showing real-world {cat_lower} impact",
        "Focused modern editorial visual reinforcing careful analysis",
        "Engaging closing visual inviting viewer discussion",
    ]

    scenes = []
    for i, spoken in enumerate(sentences, 1):
        scenes.append({
            "title": scene_titles[i - 1],
            "spoken": spoken,
            "visual_description": visual_descriptions[i - 1],
            "asset": f"../../assets/footage/{key}_scene{i:02d}.mp4",
            "search_terms": queries[i - 1],
        })

    # YouTube metadata
    hashtags = list(CATEGORY_HASHTAGS.get(category, ["#TechNews", "#Innovation", "#Shorts"]))
    yt_title = headline if len(headline) <= 90 else headline[:87].rsplit(" ", 1)[0] + "..."
    if "#Shorts" not in yt_title and len(yt_title) <= 92:
        yt_title = f"{yt_title} #Shorts"

    source_urls = [story["url"]] + [c["url"] for c in corroborating if c.get("url")]
    desc_lines = [
        headline,
        "",
        summary,
        "",
        f"Source ({source_label}): {story['url']}",
    ]
    for c in corroborating:
        if c.get("url") and c.get("source"):
            desc_lines.append(f"Related ({c['source']}): {c['url']}")
    desc_lines += [
        "",
        f"Daily {cat_lower} briefings by {channel_name} ({channel_handle}).",
        "Verify key facts against the original sources above.",
        "",
        " ".join(hashtags),
    ]

    tags = [
        channel_name,
        category,
        "YouTube Shorts",
        "Tech News",
        "Science News",
        "Innovation",
        "Daily Explainer",
    ]
    # Add up to 5 clean topic keywords as tags
    for w in re.findall(r"[A-Za-z0-9]{4,}", headline):
        lw = w.lower()
        if lw not in {"this", "that", "with", "from", "what", "when", "will", "have", "about"} and w not in tags:
            tags.append(w)
        if len(tags) >= 12:
            break

    return {
        "id": key[:10],
        "title": yt_title,
        "headline": headline,
        "category": category,
        "language": "en",
        "channel_name": channel_name,
        "channel_handle": channel_handle,
        "created_at": datetime.now().astimezone().isoformat(),
        "source_url": story["url"],
        "source_urls": list(dict.fromkeys(source_urls)),
        "source_name": source_label,
        "published": story.get("published", ""),
        "source_summary": summary,
        "corroborating_sources": corroborating,
        "description": "\n".join(desc_lines),
        "hashtags": hashtags,
        "tags": tags,
        "duration_target_seconds": "45-60",
        "word_count": sum(_word_count(s) for s in sentences),
        "scenes": scenes,
    }


def run_once(category: str | None = None, voice: str = "en-US-GuyNeural", rate: str = "+0%", dry_run: bool = False):
    cats = [category] if category else CATEGORIES
    options = []
    for cat in cats:
        for item in collect(cat):
            options.append((cat, item))
    if not options:
        raise RuntimeError("No RSS stories were returned. Check internet access and try again.")
    history = load_history()
    preferred = cats[len(history) % len(cats)] if not category else category
    ordered = sorted(options, key=lambda x: (x[0] != preferred))
    for cat, item in ordered:
        key = hashlib.sha256(item["url"].encode()).hexdigest()
        if key not in set(history):
            break
    else:
        raise RuntimeError("No new stories available in selected categories.")
    script = build_script(cat, item, key)
    scripts_dir = ROOT / "content" / "generated"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    script_path = scripts_dir / f"{key[:10]}.json"
    script_path.write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    if dry_run:
        print(f"DRY RUN: {cat} | {item['title']}\nSCRIPT: {script_path}\nSOURCE: {item['url']}")
        return script_path
    out = ROOT / "output" / f"{datetime.now():%Y%m%d_%H%M}_{key[:6]}.mp4"
    from .cinematic import render

    render(script_path, out, voice, rate, None, True)
    history.append(key)
    history_path().write_text(json.dumps(history[-500:], indent=2), encoding="utf-8")
    meta = out.with_suffix(".json")
    meta.write_text(
        json.dumps(
            {
                "topic": item["title"],
                "category": cat,
                "source_url": item["url"],
                "script": str(script_path),
                "video": str(out),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"AUTO VIDEO SAVED: {out}")
    return out


def main():
    p = argparse.ArgumentParser(description="Discover a current RSS story, write a sourced script and render a short video.")
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--voice", default="en-US-GuyNeural")
    p.add_argument("--rate", default="+0%")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    run_once(a.category, a.voice, a.rate, a.dry_run)


if __name__ == "__main__":
    main()
