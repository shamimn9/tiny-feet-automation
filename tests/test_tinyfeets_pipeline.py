"""Unit tests for the Tiny Feet$ automated YouTube Shorts pipeline."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

from viralurdu.auto_producer import build_script
from viralurdu.cinematic import split_sentences, verify_licensed_music
from viralurdu.discovery import (
    TopicCandidate,
    attach_corroboration_and_score,
    canonicalize_url,
    clean_headline,
    is_similar_title,
)
from viralurdu.publishers.youtube import (
    build_video_body,
    format_credits_block,
    next_publish_time_berlin,
    publish_scheduled,
)
from viralurdu.qa import parse_and_validate_srt
from viralurdu.state_store import StateStore, sha256_text
from viralurdu.stock_footage import _score_clip, build_search_queries
from viralurdu.tinyfeets_config import TinyFeetsConfig
from viralurdu.tinyfeets_pipeline import effective_dry_run, pipeline_lock


class TestDiscovery(unittest.TestCase):
    def test_clean_headline_strips_publisher_suffix(self):
        title, pub = clean_headline("New quantum chip cuts energy use sharply - Reuters")
        self.assertEqual(title, "New quantum chip cuts energy use sharply")
        self.assertEqual(pub, "Reuters")

    def test_canonicalize_url_strips_tracking(self):
        url = "https://Example.COM/article/?utm_source=x&id=42&fbclid=abc#frag"
        self.assertEqual(canonicalize_url(url), "https://example.com/article/?id=42")

    def test_similar_title_detects_duplicates(self):
        self.assertTrue(
            is_similar_title(
                "openai launches new reasoning model developers",
                "openai launches new reasoning model for developers today",
            )
        )
        self.assertFalse(
            is_similar_title(
                "nasa telescope maps distant exoplanet atmosphere",
                "european bank updates interest rate forecast",
            )
        )

    def test_corroboration_links_distinct_publishers(self):
        now = datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc)
        c1 = TopicCandidate(
            category="AI", title="OpenAI releases new coding agent for developers",
            raw_title="", summary="A detailed summary of the release explaining key capabilities and limits.",
            url="https://a.com/1", canonical_url="https://a.com/1", url_hash="h1",
            norm_title="openai releases new coding agent for developers",
            source_name="TechCrunch", publisher="TechCrunch", published_at=now.isoformat(),
        )
        c2 = TopicCandidate(
            category="AI", title="OpenAI releases coding agent targeting developers",
            raw_title="", summary="Another outlet confirms the release.",
            url="https://b.com/2", canonical_url="https://b.com/2", url_hash="h2",
            norm_title="openai releases coding agent targeting developers",
            source_name="The Verge", publisher="The Verge", published_at=now.isoformat(),
        )
        ranked = attach_corroboration_and_score([c1, c2], preferred_category="AI", now_utc=now)
        self.assertEqual(len(ranked[0].corroborating_sources), 1)
        self.assertEqual(ranked[0].corroborating_sources[0]["source"], "The Verge")


class TestScriptAndSubtitles(unittest.TestCase):
    def test_script_branding_and_word_count(self):
        story = {
            "title": "Breakthrough battery design doubles electric drone range - BBC News",
            "summary": "Researchers demonstrated a lighter solid-state battery prototype that doubled flight time in early lab tests. Commercial production is still years away.",
            "url": "https://www.bbc.com/news/technology-12345",
            "source": "BBC News",
            "published": "2026-12-27T10:00:00+00:00",
            "corroborating_sources": [{"source": "ScienceDaily", "url": "https://sciencedaily.com/1"}],
        }
        script = build_script("Technology", story, "deadbeef123456")
        joined = " ".join(s["spoken"] for s in script["scenes"])
        self.assertIn("Tiny Feet$", joined)
        self.assertNotIn("ViralUrdu", joined)
        self.assertNotIn("- BBC News", script["headline"])
        self.assertLessEqual(len(script["title"]), 100)
        self.assertGreaterEqual(script["word_count"], 100)
        self.assertLessEqual(script["word_count"], 155)
        self.assertIn("ScienceDaily", script["description"])

    def test_split_sentences_merges_orphaned_fragments(self):
        parts = split_sentences("What is changing in economics? - Deloitte. Here is the summary.")
        self.assertEqual(len(parts), 2)
        self.assertIn("Deloitte", parts[0])


class TestYouTubeSchedulingAndDedup(unittest.TestCase):
    def test_berlin_dst_winter_and_summer_offsets(self):
        # Winter CET (+01:00)
        winter_now = datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc)
        winter_iso = next_publish_time_berlin(hour=18, minute=0, tz_name="Europe/Berlin", now=winter_now)
        self.assertEqual(winter_iso, "2026-12-27T18:00:00+01:00")

        # Past 18:00 Berlin -> next day
        late_winter = datetime(2026, 12, 27, 17, 55, tzinfo=timezone.utc)
        late_iso = next_publish_time_berlin(hour=18, minute=0, tz_name="Europe/Berlin", now=late_winter)
        self.assertEqual(late_iso, "2026-12-28T18:00:00+01:00")

        # Summer CEST (+02:00)
        summer_now = datetime(2027, 7, 15, 14, 0, tzinfo=timezone.utc)
        summer_iso = next_publish_time_berlin(hour=18, minute=0, tz_name="Europe/Berlin", now=summer_now)
        self.assertEqual(summer_iso, "2027-07-15T18:00:00+02:00")

    def test_video_body_private_and_scheduled(self):
        script = {
            "title": "Test AI Update #Shorts",
            "description": "Concise summary.\nSource: https://example.com",
            "hashtags": ["#AI", "#Shorts"],
            "tags": ["AI", "Tiny Feet$"],
            "language": "en",
        }
        credits = [{"provider": "Pixabay", "user": "creator1", "source_page": "https://pixabay.com/videos/id-1/"}]
        body = build_video_body(script, "2026-12-27T18:00:00+01:00", credits=credits)
        self.assertEqual(body["status"]["privacyStatus"], "private")
        self.assertEqual(body["status"]["publishAt"], "2026-12-27T18:00:00+01:00")
        self.assertFalse(body["status"]["selfDeclaredMadeForKids"])
        self.assertIn("creator1", body["snippet"]["description"])

    def test_duplicate_upload_blocked_by_state_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            store = StateStore(tdir / "state.db")
            video = tdir / "test.mp4"
            video.write_bytes(b"fake-video-content-bytes" * 100)
            from viralurdu.state_store import sha256_file
            vhash = sha256_file(video)
            store.create_job("2026-12-27", dry_run=False)
            job_id = store.list_jobs(1)[0]["job_id"]
            store.record_upload(
                job_id=job_id,
                video_sha256=vhash,
                topic_url_hash=sha256_text("https://example.com/story"),
                youtube_video_id="VID123",
                youtube_url="https://youtube.com/shorts/VID123",
                privacy_status="private",
                scheduled_publish_at="2026-12-27T18:00:00+01:00",
                verified_status="ok",
            )
            outcome = publish_scheduled(
                video_path=video,
                script={"title": "Dup", "description": "desc", "source_url": "https://example.com/story"},
                job_id="new_job",
                client_secrets=tdir / "client_secret.json",
                token_file=tdir / "token.json",
                state_store=store,
                dry_run=True,
            )
            self.assertFalse(outcome.success)
            self.assertIn("Duplicate blocked", outcome.message)


class TestQAAndSafety(unittest.TestCase):
    def test_srt_validation_pass_and_drift_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            srt = Path(tmp) / "test.srt"
            srt.write_text(
                "1\n00:00:00,000 --> 00:00:25,000\nFirst line.\n\n"
                "2\n00:00:25,000 --> 00:00:50,000\nSecond line.\n",
                encoding="utf-8",
            )
            ok, cues, _ = parse_and_validate_srt(srt, 50.5)
            self.assertTrue(ok)
            self.assertEqual(cues, 2)
            ok2, _, msg = parse_and_validate_srt(srt, 58.0)
            self.assertFalse(ok2)
            self.assertIn("drifts", msg)

    def test_footage_scoring_prefers_vertical_hd(self):
        portrait = _score_clip(1080, 1920, 12.0)
        landscape = _score_clip(1920, 1080, 12.0)
        self.assertGreater(portrait, landscape)

    def test_build_search_queries_short_and_unique(self):
        queries = build_search_queries({"search_terms": "quantum chip lab", "title": "Quantum"}, {"category": "Technology"})
        self.assertIn("quantum chip lab", queries)
        self.assertEqual(len(queries), len(set(queries)))

    def test_unlicensed_music_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_mp3 = Path(tmp) / "track.mp3"
            fake_mp3.write_bytes(b"mp3")
            self.assertIsNone(verify_licensed_music(fake_mp3))

    def test_effective_dry_run_defaults_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.db")
            cfg = TinyFeetsConfig(auto_publish_env=False)
            self.assertTrue(effective_dry_run(cfg, store))
            store.set_auto_publish_enabled(True, reason="test")
            self.assertFalse(effective_dry_run(cfg, store))
            self.assertTrue(effective_dry_run(cfg, store, force_dry_run=True))

    def test_pipeline_lock_blocks_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "pipeline.lock"
            with pipeline_lock(lock):
                with self.assertRaises(RuntimeError):
                    with pipeline_lock(lock):
                        pass
            self.assertFalse(lock.exists())


if __name__ == "__main__":
    unittest.main()
