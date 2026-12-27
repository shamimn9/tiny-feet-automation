from viralurdu.scriptwriter import create_script
def test_script():
    s=create_script("مصنوعی ذہانت")
    assert s["language"]=="ur-Latn"
    assert len(s["scenes"])==6
    assert "مصنوعی ذہانت" in s["topic"]
