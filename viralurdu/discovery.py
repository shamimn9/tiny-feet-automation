"""Multi-source RSS topic discovery, deduplication, and cross-source corroboration for Tiny Feet$."""
from __future__ import annotations

import email.utils
import html
import logging
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Iterable
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser

from .state_store import StateStore, sha256_text

logger = logging.getLogger(__name__)

# Direct publisher RSS feeds (real summaries + original URLs) with Google News RSS fallback.
RSS_FEEDS: dict[str, list[tuple[str, str, bool]]] = {
    # (source_name, url, is_direct_publisher)
    "AI": [
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", True),
        ("MIT Technology Review", "https://www.technologyreview.com/feed/", True),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab", True),
        ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", True),
        ("Google News AI", "https://news.google.com/rss/search?q=artificial+intelligence+when:5d&hl=en-US&gl=US&ceid=US:en", False),
    ],
    "Technology": [
        ("BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml", True),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", True),
        ("The Verge", "https://www.theverge.com/rss/index.xml", True),
        ("Google News Tech", "https://news.google.com/rss/search?q=technology+innovation+when:5d&hl=en-US&gl=US&ceid=US:en", False),
    ],
    "Science": [
        ("BBC Science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", True),
        ("ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", True),
        ("NASA News", "https://www.nasa.gov/news-release/feed/", True),
        ("Google News Science", "https://news.google.com/rss/search?q=science+research+discovery+when:5d&hl=en-US&gl=US&ceid=US:en", False),
    ],
    "Business": [
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", True),
        ("CNBC Business", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10001147", True),
        ("TechCrunch Startups", "https://techcrunch.com/category/startups/feed/", True),
        ("Google News Business", "https://news.google.com/rss/search?q=business+technology+economy+when:5d&hl=en-US&gl=US&ceid=US:en", False),
    ],
    "Innovation": [
        ("NASA News", "https://www.nasa.gov/news-release/feed/", True),
        ("ScienceDaily Tech", "https://www.sciencedaily.com/rss/top/technology.xml", True),
        ("MIT Technology Review", "https://www.technologyreview.com/feed/", True),
        ("Google News Innovation", "https://news.google.com/rss/search?q=space+NASA+innovation+breakthrough+when:5d&hl=en-US&gl=US&ceid=US:en", False),
    ],
}

# Alias compatibility with legacy Phase 7 naming
RSS_FEEDS["Space & Innovation"] = RSS_FEEDS["Innovation"]

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "oc", "ref", "guccounter",
}

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has",
    "have", "how", "in", "is", "it", "its", "new", "not", "of", "on", "or", "says",
    "that", "the", "this", "to", "was", "were", "what", "when", "why", "will",
    "with", "into", "over", "after", "about", "more", "than", "report", "news",
    "today", "week", "year", "years", "could", "would", "can", "may", "now",
}

# Avoid clickbait, deals, shopping, or pure opinion/roundup posts
LOW_SIGNAL_PATTERNS = re.compile(
    r"\b(best deals?|discount|coupon|promo code|buying guide|how to watch|live updates?|"
    r"wordle|crossword|gift guide|black friday|cyber monday|prime day|sponsored|"
    r"podcast:|newsletter:|roundup|what's happening this week|top \d+ things to buy)\b",
    re.IGNORECASE,
)


@dataclass
class TopicCandidate:
    category: str
    title: str
    raw_title: str
    summary: str
    url: str
    canonical_url: str
    url_hash: str
    norm_title: str
    source_name: str
    publisher: str
    published_at: str  # UTC ISO 8601
    is_direct_publisher: bool = True
    corroborating_sources: list[dict] = field(default_factory=list)
    score: float = 0.0

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "title": self.title,
            "summary": self.summary,
            "url": self.canonical_url or self.url,
            "source": self.publisher or self.source_name,
            "source_name": self.source_name,
            "published": self.published_at,
            "is_direct_publisher": self.is_direct_publisher,
            "corroborating_sources": self.corroborating_sources,
            "score": round(self.score, 2),
        }


def strip_html(text: str) -> str:
    unescaped = html.unescape(text or "")
    cleaned = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", cleaned).strip()


def clean_headline(raw_title: str) -> tuple[str, str]:
    """Strip trailing publisher suffixes like ' - Deloitte' or ' | Reuters'."""
    text = strip_html(raw_title)
    publisher = ""
    # Only strip ' - Publisher' when suffix looks like a short source name (<= 5 words)
    m = re.match(r"^(.*?)\s+[-–—|]\s+([A-Za-z0-9.&' ]{2,40})$", text)
    if m and len(m.group(1).split()) >= 4 and len(m.group(2).split()) <= 5:
        text = m.group(1).strip()
        publisher = m.group(2).strip()
    text = re.sub(r"\s+", " ", text).strip(" \t\n\r-–—")
    return text, publisher


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    try:
        parts = urlparse(url.strip())
        query_pairs = [
            (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
            if k.lower() not in TRACKING_PARAMS
        ]
        clean = parts._replace(
            scheme=(parts.scheme or "https").lower(),
            netloc=parts.netloc.lower(),
            query=urlencode(sorted(query_pairs)),
            fragment="",
        )
        return urlunparse(clean).rstrip("/")
    except Exception:
        return url.strip()


def normalize_title(title: str) -> str:
    lowered = re.sub(r"[^a-z0-9\s]", " ", (title or "").lower())
    return re.sub(r"\s+", " ", lowered).strip()


def title_tokens(title: str) -> set[str]:
    return {w for w in normalize_title(title).split() if len(w) > 2 and w not in STOPWORDS}


def is_similar_title(norm_a: str, norm_b: str, threshold: float = 0.62) -> bool:
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    toks_a = {w for w in norm_a.split() if len(w) > 2 and w not in STOPWORDS}
    toks_b = {w for w in norm_b.split() if len(w) > 2 and w not in STOPWORDS}
    if toks_a and toks_b:
        overlap = len(toks_a & toks_b)
        union = len(toks_a | toks_b)
        if union and (overlap / union) >= 0.55 and overlap >= 3:
            return True
    return SequenceMatcher(None, norm_a, norm_b).ratio() >= threshold


def parse_published_date(entry) -> datetime | None:
    parsed_struct = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed_struct:
        try:
            return datetime(*parsed_struct[:6], tzinfo=timezone.utc)
        except Exception:
            pass
    for field_name in ("published", "updated"):
        raw = entry.get(field_name)
        if raw:
            try:
                dt = email.utils.parsedate_to_datetime(raw)
                return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except Exception:
                pass
            try:
                dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except Exception:
                pass
    return None


def fetch_feed(url: str, timeout: int = 20, retries: int = 2) -> list[dict]:
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "TinyFeetsBot/1.0 (+https://youtube.com/@tinyfeets786)"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_bytes = resp.read()
            parsed = feedparser.parse(raw_bytes)
            return list(parsed.entries or [])
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    logger.warning("RSS feed failed (%s): %s", url, last_err)
    return []


def _extract_summary(entry, clean_title: str) -> str:
    raw = entry.get("summary") or entry.get("description") or ""
    if not raw and entry.get("content"):
        raw = entry["content"][0].get("value", "")
    text = strip_html(raw)
    # Remove Google News trailing publisher echo and 'Continue reading...' boilerplate
    text = re.sub(r"\s*(Read more|Continue reading|The post .* appeared first on .*)\.?$", "", text, flags=re.I).strip()
    if normalize_title(text) == normalize_title(clean_title):
        return ""
    # Google News descriptions frequently repeat the exact title + source name
    if text and clean_title and text.startswith(clean_title) and len(text) - len(clean_title) < 40:
        return ""
    return text


def collect_candidates(
    categories: Iterable[str],
    max_age_days: int = 7,
    per_feed_limit: int = 18,
    now_utc: datetime | None = None,
) -> list[TopicCandidate]:
    now = now_utc or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=max_age_days)
    seen_hashes: set[str] = set()
    candidates: list[TopicCandidate] = []

    for category in categories:
        feeds = RSS_FEEDS.get(category, [])
        for source_name, url, is_direct in feeds:
            entries = fetch_feed(url)
            for entry in entries[:per_feed_limit]:
                raw_title = entry.get("title", "")
                link = entry.get("link", "")
                if not raw_title or not link:
                    continue
                title, extracted_pub = clean_headline(raw_title)
                if len(title.split()) < 4 or LOW_SIGNAL_PATTERNS.search(title):
                    continue
                pub_dt = parse_published_date(entry)
                if pub_dt and pub_dt < cutoff:
                    continue
                # Extract publisher tag from Google News entry.source when present
                entry_source = ""
                if isinstance(entry.get("source"), dict):
                    entry_source = strip_html(entry["source"].get("title", ""))
                publisher = entry_source or extracted_pub or source_name
                canon = canonicalize_url(link)
                url_hash = sha256_text(canon)
                if url_hash in seen_hashes:
                    continue
                seen_hashes.add(url_hash)
                summary = _extract_summary(entry, title)
                candidates.append(
                    TopicCandidate(
                        category=category,
                        title=title,
                        raw_title=raw_title,
                        summary=summary,
                        url=link,
                        canonical_url=canon,
                        url_hash=url_hash,
                        norm_title=normalize_title(title),
                        source_name=source_name,
                        publisher=publisher,
                        published_at=(pub_dt or now).astimezone(timezone.utc).isoformat(),
                        is_direct_publisher=is_direct,
                    )
                )
    return candidates


def attach_corroboration_and_score(
    candidates: list[TopicCandidate],
    preferred_category: str | None = None,
    now_utc: datetime | None = None,
) -> list[TopicCandidate]:
    """Find corroborating articles from distinct publishers and score candidates."""
    now = now_utc or datetime.now(timezone.utc)
    token_cache = [title_tokens(c.title) for c in candidates]

    for i, cand in enumerate(candidates):
        toks_i = token_cache[i]
        corr: list[dict] = []
        seen_pubs = {cand.publisher.lower()}
        if len(toks_i) >= 3:
            for j, other in enumerate(candidates):
                if i == j or other.publisher.lower() in seen_pubs:
                    continue
                toks_j = token_cache[j]
                overlap = toks_i & toks_j
                if len(overlap) >= 3 and (len(overlap) / max(1, min(len(toks_i), len(toks_j)))) >= 0.45:
                    seen_pubs.add(other.publisher.lower())
                    corr.append({
                        "source": other.publisher,
                        "title": other.title,
                        "url": other.canonical_url,
                        "published": other.published_at,
                    })
                    if len(corr) >= 3:
                        break
        cand.corroborating_sources = corr

        score = 50.0
        if cand.is_direct_publisher:
            score += 20.0
        if len(cand.summary) >= 120:
            score += 18.0
        elif len(cand.summary) >= 60:
            score += 10.0
        else:
            score -= 18.0
        score += min(len(corr) * 10.0, 20.0)
        # Recency bonus
        try:
            pub_dt = datetime.fromisoformat(cand.published_at.replace("Z", "+00:00"))
            age_hours = max(0.0, (now - pub_dt).total_seconds() / 3600.0)
            score += max(0.0, 15.0 - (age_hours / 12.0))
        except Exception:
            pass
        # Slight penalty for overly long headlines
        if len(cand.title) > 95:
            score -= 8.0
        if preferred_category and cand.category == preferred_category:
            score += 12.0
        cand.score = score

    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates


def select_best_topic(
    store: StateStore,
    categories: list[str],
    preferred_category: str | None = None,
    max_age_days: int = 7,
) -> TopicCandidate:
    candidates = collect_candidates(categories, max_age_days=max_age_days)
    if not candidates:
        raise RuntimeError("No RSS stories were returned from any configured feed. Check internet connectivity.")

    used_hashes = store.get_used_url_hashes()
    used_titles = store.get_used_normalized_titles()

    # Rotate category if not explicitly requested
    if not preferred_category and categories:
        used_count = len(used_hashes)
        preferred_category = categories[used_count % len(categories)]

    ranked = attach_corroboration_and_score(candidates, preferred_category=preferred_category)
    # Require real summary first; fall back to any unseen candidate if feeds are unusually sparse.
    for require_summary in (True, False):
        for cand in ranked:
            if cand.url_hash in used_hashes:
                continue
            if any(is_similar_title(cand.norm_title, old) for old in used_titles):
                continue
            if require_summary and len(cand.summary) < 60:
                continue
            store.record_topic(
                url_hash=cand.url_hash,
                canonical_url=cand.canonical_url,
                title=cand.title,
                norm_title=cand.norm_title,
                category=cand.category,
                source_name=cand.publisher,
                published_at=cand.published_at,
                corroborating_sources=cand.corroborating_sources,
                mark_used=False,
            )
            return cand

    raise RuntimeError("No unused, non-duplicate stories available in the selected categories.")
