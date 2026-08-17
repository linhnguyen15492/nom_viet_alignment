import re

# Vietnamese OCR / editorial structural markers.
VIET_EXAM_RE = re.compile(
    r"^\s*(?:NĂM\b|NĂM\s+|ĐỜI\s+VUA\b|Đời Vua\b|ĐỜI VUA\b|"
    r"NIÊN-HIỆU\b|Niên-hiệu\b|ĐỜI\b)",
    re.I,
)
VIET_YEAR_RE = re.compile(
    r"\bNiên[-‑–—]?hiệu\b.*?\((\d{3,4})\)|\bNĂM\b.*?(\d{3,4})", re.I
)
VIET_PERSON_HEADING_RE = re.compile(
    r"^\s*(?:Trạng-nguyên|Trang-nguyên|Bảng-nhẫn|Bảng-nhãn|Thám-hoa|"
    r"Đệ nhất giáp|Đệ nhị giáp|Đệ tam giáp|Đỗ đầu|Thi đỗ đầu|"
    r"Đỗ thủ khoa|Tiến-sĩ|Tiến sĩ)\b",
    re.I,
)
VIET_SECTION_RE = re.compile(
    r"^\s*(?:Trạng-nguyên|Trang-nguyên|Bảng-nhẫn|Bảng-nhãn|Thám-hoa|"
    r"Đệ\s+(?:nhất|nhị|tam)\s+giáp|Đỗ đầu|Thi đỗ đầu|Đỗ thủ khoa|Tiến-sĩ|Tiến sĩ)\b.*",
    re.I,
)
VIET_PERSON_MARKER_RE = re.compile(
    r"(Trạng-nguyên|Trang-nguyên|Bảng-nhẫn|Bảng-nhãn|Thám-hoa|"
    r"Đệ\s+(?:nhất|nhị|tam)\s+giáp|Đỗ đầu|Thi đỗ đầu|Đỗ thủ khoa|Tiến-sĩ|Tiến sĩ)",
    re.I,
)

# Nom/Chinese structural markers found in the supplied corpus.
NOM_EXAM_RE = re.compile(
    r"^\s*(?:[甲乙丙丁戊己庚辛壬癸]{1,2}[^\s]{1,20}(?:年|元年)|" r".{0,12}(?:皇帝|帝))"
)
NOM_YEAR_RE = re.compile(r"[甲乙丙丁戊己庚辛壬癸]{1,2}[^ \n]{0,12}(?:年|元年)")
NOM_RANK_RE = re.compile(
    r"(第一甲|第二甲|第三甲|狀元|榜眼|探花|進士|同進士|會元|世科|父子登科|兄弟登科)"
)

# Common Vietnamese name line heuristic. Hyphenated historical names are common.
VIET_NAME_RE = re.compile(
    r"^(?!.*\b(?:giáp|người|vị|trúng|tiến|sĩ|nhãn|nhẫn|hoa|đầu|thi|và|làm|đến|khoa|cấp|đệ|thứ)\b)"
    r"(?![A-ZÀ-ỸĐ\s-]+$)"
    r"[A-ZÀ-ỸĐ][A-Za-zÀ-ỹĐđ]*(?:[-\s][A-Za-zÀ-ỹĐđ][A-Za-zÀ-ỹĐđ]*){1,6}\s*$"
)


def is_viet_exam_heading(line: str) -> bool:
    return bool(VIET_EXAM_RE.search(line))


def is_viet_person_heading(line: str) -> bool:
    return bool(VIET_PERSON_HEADING_RE.search(line))


def is_viet_section_heading(line: str) -> bool:
    return bool(VIET_SECTION_RE.search(line))


def find_viet_person_markers(line: str):
    return list(VIET_PERSON_MARKER_RE.finditer(line))


def is_nom_exam_marker(line: str) -> bool:
    return bool(NOM_YEAR_RE.search(line) or "皇帝" in line)


def nom_rank_matches(text: str):
    return NOM_RANK_RE.findall(text)


def is_probable_viet_name(line: str) -> bool:
    # Avoid treating obvious headings as names.
    if not line or len(line) > 100:
        return False
    if is_viet_exam_heading(line) or is_viet_person_heading(line):
        return False
    return bool(VIET_NAME_RE.match(line))
