import unittest
from viralurdu.auto_producer import build_script, CATEGORIES

class Phase7Tests(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(CATEGORIES, ["AI", "Technology", "Science", "Business", "Space & Innovation"])
    def test_script_is_english_and_has_five_scene_assets(self):
        story={"title":"A new satellite mission announced","summary":"The agency has announced a new satellite mission to study the atmosphere and improve climate observations. The launch date has not yet been confirmed.","url":"https://example.com/story","source":"Example News","published":"today"}
        script=build_script("Space & Innovation",story,"abc123456789")
        self.assertEqual(script["language"],"en")
        self.assertEqual(len(script["scenes"]),5)
        self.assertTrue(all(s["spoken"] and s["asset"].endswith(".mp4") for s in script["scenes"]))
        self.assertEqual(script["source_url"],story["url"])
        self.assertIn("45-60",script["duration_target_seconds"])

if __name__ == "__main__": unittest.main()
