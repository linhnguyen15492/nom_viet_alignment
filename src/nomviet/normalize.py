from pathlib import Path
import re
import unicodedata

CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SPACE_RE = re.compile(r"[ \t\u00a0]+")


def normalize_line(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = s.replace("\ufeff", "").replace("\r", "")
    s = CONTROL_RE.sub("", s)
    s = SPACE_RE.sub(" ", s)
    return s.strip()


def normalize_text(text: str) -> str:
    lines = [normalize_line(x) for x in text.splitlines()]
    # Keep blank lines because they are useful structural signals.
    return "\n".join(lines)


def normalize_file(src: Path, dst: Path):
    text = src.read_text(encoding="utf-8", errors="replace")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(normalize_text(text), encoding="utf-8")


def normalize_directory(raw_dir: Path, out_dir: Path):
    for p in raw_dir.glob("*.txt"):
        normalize_file(p, out_dir / p.name)
