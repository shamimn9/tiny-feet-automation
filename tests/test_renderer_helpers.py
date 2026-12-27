from viralurdu.renderer import fit_lines


def test_fit_lines_wraps_long_text():
    lines = fit_lines("Artificial intelligence is changing the world", 18)
    assert len(lines) > 1
    assert all(isinstance(line, str) for line in lines)


def test_fit_lines_keeps_short_text():
    assert fit_lines("Salam dosto", 18) == ["Salam dosto"]
