from viralurdu.scriptwriter import create_script


def test_phase5_has_scene_aligned_roman_urdu_subtitles():
    script = create_script("Masnooi Zehanat")
    assert script["language"] == "ur-Latn"
    assert len(script["scenes"]) == len(script["narration"]) == 6
    assert all(scene["subtitle"] for scene in script["scenes"])
    assert [scene["subtitle"] for scene in script["scenes"]] == script["narration"]
