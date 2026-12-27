from viralurdu.scriptwriter import create_script
from viralurdu.audio import voice_status

def test_phase51_script_uses_mixed_roman_urdu():
    script = create_script("Artificial Intelligence")
    joined = " ".join(script["narration"])
    assert script["voice_style"] == "male-mixed"
    assert "Artificial Intelligence" in joined
    assert "data" in joined
    assert "trusted sources" in joined
    assert len(script["narration"]) == 6

def test_voice_status_is_actionable():
    status = voice_status()
    assert status["engine"] == "Piper (offline)"
    assert "ready" in status
