from pathlib import Path
from nomviet.normalize import normalize_text

def test_normalize():
    assert normalize_text("  A   B\r\n\n C ") == "A B\n\nC"
