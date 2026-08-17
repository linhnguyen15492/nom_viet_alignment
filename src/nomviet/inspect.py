from pathlib import Path
from collections import Counter
import re

# ============================================================
# Configuration
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

NOM_FILE = ROOT / "data" / "normalized" / "HVB_005_sino_raw.txt"
VIE_FILE = ROOT / "data" / "normalized" / "HVB_005_vie_raw.txt"


# ============================================================
# Structural patterns
# ============================================================

VIET_PATTERNS = {
    "exam_year": re.compile(
        r"\bNĂM\b",
        re.IGNORECASE,
    ),
    "era": re.compile(
        r"\bNiên[--–—]?hiệu\b",
        re.IGNORECASE,
    ),
    "emperor": re.compile(
        r"\bĐời\s+Vua\b|\bĐỜI\s+VUA\b",
        re.IGNORECASE,
    ),
    "trang_nguyen": re.compile(
        r"\bTrạng[--–—]?nguyên\b|\bTrang[--–—]?nguyên\b",
        re.IGNORECASE,
    ),
    "bang_nhan": re.compile(
        r"\bBảng[--–—]?(?:nhẫn|nhãn)\b",
        re.IGNORECASE,
    ),
    "tham_hoa": re.compile(
        r"\bThám[--–—]?hoa\b",
        re.IGNORECASE,
    ),
    "de_nhat_giap": re.compile(
        r"\bĐệ\s+nhất\s+giáp\b",
        re.IGNORECASE,
    ),
    "de_nhi_giap": re.compile(
        r"\bĐệ\s+nhị\s+giáp\b",
        re.IGNORECASE,
    ),
    "de_tam_giap": re.compile(
        r"\bĐệ\s+tam\s+giáp\b",
        re.IGNORECASE,
    ),
    "tien_si": re.compile(
        r"\bTiến[--–—]?(?:sĩ|si)\b",
        re.IGNORECASE,
    ),
    "do_dau": re.compile(
        r"\bĐỗ\s+đầu\b|\bthi\s+đỗ\s+đầu\b",
        re.IGNORECASE,
    ),
}


NOM_PATTERNS = {
    "year": re.compile(r"[甲乙丙丁戊己庚辛壬癸]{1,2}.{0,15}(?:年|元年)"),
    "emperor": re.compile(r"皇帝|帝"),
    "first_class": re.compile(r"第一甲"),
    "second_class": re.compile(r"第二甲"),
    "third_class": re.compile(r"第三甲"),
    "trang_nguyen": re.compile(r"狀元"),
    "bang_nhan": re.compile(r"榜眼"),
    "tham_hoa": re.compile(r"探花"),
    "tien_si": re.compile(r"進士"),
    "first_person": re.compile(r"第一名"),
    "second_person": re.compile(r"第二名"),
    "third_person": re.compile(r"第三名"),
}


# ============================================================
# Basic statistics
# ============================================================


def read_lines(path: Path):
    """
    Read normalized text while preserving line numbers.
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    text = path.read_text(
        encoding="utf-8",
        errors="replace",
    )

    return text.splitlines()


def basic_statistics(lines):
    """
    Return basic statistics of a text file.
    """
    total = len(lines)
    empty = sum(1 for line in lines if not line.strip())
    non_empty = total - empty

    lengths = [len(line.strip()) for line in lines if line.strip()]

    return {
        "total_lines": total,
        "non_empty_lines": non_empty,
        "empty_lines": empty,
        "min_length": min(lengths) if lengths else 0,
        "max_length": max(lengths) if lengths else 0,
        "avg_length": (sum(lengths) / len(lengths) if lengths else 0),
    }


# ============================================================
# Pattern inspection
# ============================================================


def find_pattern_occurrences(lines, patterns):
    """
    Find all lines matching each structural pattern.

    Returns:
        {
            pattern_name: [
                (line_number, line),
                ...
            ]
        }
    """
    results = {}

    for name, pattern in patterns.items():
        matches = []

        for idx, line in enumerate(lines, start=1):
            if pattern.search(line):
                matches.append((idx, line))

        results[name] = matches

    return results


def print_pattern_statistics(lines, patterns):
    """
    Print number of occurrences for every pattern.
    """
    print("\n" + "=" * 80)
    print("PATTERN STATISTICS")
    print("=" * 80)

    occurrences = find_pattern_occurrences(
        lines,
        patterns,
    )

    for name, matches in occurrences.items():
        print(f"{name:25s}: {len(matches):6d}")


# ============================================================
# Context inspection
# ============================================================


def print_context(
    lines,
    line_number,
    context=3,
):
    """
    Print lines around a target line.

    line_number is 1-based.
    """
    start = max(1, line_number - context)
    end = min(len(lines), line_number + context)

    print()
    print("-" * 80)
    print(f"Context around line {line_number} " f"(lines {start}-{end})")
    print("-" * 80)

    for number in range(start, end + 1):
        marker = ">>>" if number == line_number else "   "
        text = lines[number - 1]

        print(f"{marker} {number:6d} | {text}")


def show_pattern_examples(
    lines,
    patterns,
    examples_per_pattern=3,
    context=2,
):
    """
    Show a few examples for every pattern.
    """
    occurrences = find_pattern_occurrences(
        lines,
        patterns,
    )

    for name, matches in occurrences.items():

        if not matches:
            continue

        print("\n" + "=" * 80)
        print(f"PATTERN: {name} " f"({len(matches)} occurrences)")
        print("=" * 80)

        for line_number, _ in matches[:examples_per_pattern]:

            print_context(
                lines,
                line_number,
                context=context,
            )


# ============================================================
# Long / short line inspection
# ============================================================


def print_extreme_lines(
    lines,
    n=10,
):
    """
    Show shortest and longest non-empty lines.

    Useful for discovering whether the OCR file contains
    unexpectedly long paragraphs or fragmented lines.
    """
    indexed = [(idx, line) for idx, line in enumerate(lines, start=1) if line.strip()]

    if not indexed:
        return

    shortest = sorted(
        indexed,
        key=lambda x: len(x[1]),
    )[:n]

    longest = sorted(
        indexed,
        key=lambda x: len(x[1]),
        reverse=True,
    )[:n]

    print("\n" + "=" * 80)
    print("SHORTEST NON-EMPTY LINES")
    print("=" * 80)

    for idx, line in shortest:
        print(f"{idx:6d} | " f"{len(line):4d} chars | " f"{line}")

    print("\n" + "=" * 80)
    print("LONGEST NON-EMPTY LINES")
    print("=" * 80)

    for idx, line in longest:
        print(f"{idx:6d} | " f"{len(line):4d} chars | " f"{line}")


# ============================================================
# Repeated line detection
# ============================================================


def print_repeated_lines(
    lines,
    min_count=3,
    top_n=30,
):
    """
    Find repeated non-empty lines.

    This is useful for identifying:
      - repeated headers
      - OCR artifacts
      - section titles
      - boilerplate
    """
    counter = Counter(line.strip() for line in lines if line.strip())

    repeated = [(line, count) for line, count in counter.items() if count >= min_count]

    repeated.sort(
        key=lambda x: x[1],
        reverse=True,
    )

    print("\n" + "=" * 80)
    print("REPEATED LINES")
    print("=" * 80)

    if not repeated:
        print("No repeated lines found.")
        return

    for line, count in repeated[:top_n]:
        print(f"{count:5d} times | {line}")


# ============================================================
# Character statistics
# ============================================================


def character_statistics(lines):
    """
    Basic Unicode character statistics.

    Particularly useful for the Nôm/Chinese file.
    """
    counter = Counter(char for line in lines for char in line if not char.isspace())

    print("\n" + "=" * 80)
    print("MOST COMMON CHARACTERS")
    print("=" * 80)

    for char, count in counter.most_common(50):

        # Make whitespace/control chars visible.
        display = repr(char)

        print(f"{display:10s} | {count:8d}")


# ============================================================
# File inspection
# ============================================================


def inspect_file(
    path: Path,
    patterns,
    name: str,
    examples_per_pattern=3,
    context=2,
):
    """
    Inspect one corpus file.
    """
    lines = read_lines(path)

    stats = basic_statistics(lines)

    print("\n")
    print("#" * 80)
    print(f"# {name}")
    print(f"# {path}")
    print("#" * 80)

    print("\nBasic statistics:")
    print(f"  Total lines       : " f"{stats['total_lines']}")
    print(f"  Non-empty lines   : " f"{stats['non_empty_lines']}")
    print(f"  Empty lines       : " f"{stats['empty_lines']}")
    print(f"  Minimum line len  : " f"{stats['min_length']}")
    print(f"  Maximum line len  : " f"{stats['max_length']}")
    print(f"  Average line len  : " f"{stats['avg_length']:.2f}")

    print_pattern_statistics(
        lines,
        patterns,
    )

    show_pattern_examples(
        lines,
        patterns,
        examples_per_pattern=examples_per_pattern,
        context=context,
    )

    print_extreme_lines(lines)

    print_repeated_lines(lines)

    character_statistics(lines)


# ============================================================
# Main entry point
# ============================================================


def inspect_all(
    nom_file: Path = NOM_FILE,
    vie_file: Path = VIE_FILE,
):
    """
    Inspect both normalized files.
    """
    inspect_file(
        vie_file,
        VIET_PATTERNS,
        "VIETNAMESE OCR",
    )

    inspect_file(
        nom_file,
        NOM_PATTERNS,
        "NÔM / CHỮ HÁN",
    )


if __name__ == "__main__":
    inspect_all()
