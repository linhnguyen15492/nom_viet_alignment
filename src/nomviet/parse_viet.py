from pathlib import Path
import hashlib
import re

from .models import Exam, Record
from .patterns import (
    find_viet_person_markers,
    is_probable_viet_name,
    is_viet_exam_heading,
    is_viet_person_heading,
    is_viet_section_heading,
)


def stable_id(*parts):
    raw = "||".join(parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def compact(s):
    return re.sub(r"\s+", " ", s).strip()


SECTION_RANK_MAP = {
    "trạng-nguyên": "trang_nguyen",
    "trang-nguyên": "trang_nguyen",
    "bảng-nhãn": "bang_nhan",
    "bảng-nhẫn": "bang_nhan",
    "thám-hoa": "tham_hoa",
    "đệ nhất giáp": "first_class",
    "đệ nhị giáp": "second_class",
    "đệ tam giáp": "third_class",
    "tiến-sĩ": "tien_si",
    "tiến sĩ": "tien_si",
    "đỗ đầu": "do_dau",
    "thi đỗ đầu": "do_dau",
    "đỗ thủ khoa": "do_dau",
}

PERSON_NAME_RE = re.compile(
    r"[A-Za-zÀ-ỹĐđ][A-Za-zÀ-ỹĐđ]*(?:[-\s][A-Za-zÀ-ỹĐđ][A-Za-zÀ-ỹĐđ]*){1,6}"
)

COUNT_PREFIX_RE = re.compile(
    r"^\s*(?:trúng|cho trúng)?\s*(?:"
    r"\d+|[IVX]+|[一二三四五六七八九十]+"
    r")\s*(?:người|vị|名)?\s*[:：,，\-\s]*",
    re.I,
)


def canonical_viet_rank(label: str) -> str:
    cleaned = compact(label).lower()
    for key, value in SECTION_RANK_MAP.items():
        if key in cleaned:
            return value
    return ""


def extract_viet_name_and_bio(text: str):
    cleaned = COUNT_PREFIX_RE.sub("", compact(text))
    match = PERSON_NAME_RE.search(cleaned)
    if not match:
        return "", ""
    name = compact(match.group(0))
    if not is_probable_viet_name(name):
        return "", ""
    bio = compact(cleaned[match.end() :])
    return name, bio


def split_inline_person_chunks(line: str):
    markers = list(find_viet_person_markers(line))
    if not markers:
        return []

    chunks = []
    for idx, marker in enumerate(markers):
        start = marker.start()
        end = markers[idx + 1].start() if idx + 1 < len(markers) else len(line)
        chunks.append((marker.group(0), line[start:end].strip(), start))
    return chunks


def parse_vietnamese(path: Path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    lines = [x.strip() for x in lines]

    exams = []
    records = []

    current_exam = None
    current_section = ""
    current_record = None
    exam_index = 0

    def current_section_id():
        if not current_exam:
            return ""
        anchor = current_section or current_exam.heading
        return stable_id("vie-section", current_exam.exam_id, anchor)

    def flush_record():
        nonlocal current_record
        if not current_record:
            return

        text = compact(" ".join(current_record["text_lines"]))
        raw_lines = [current_record["name"], *current_record["text_lines"]]
        records.append(
            Record(
                doc_id="vie",
                section_id=current_record["section_id"],
                exam_id=current_record["exam_id"],
                record_id=current_record["record_id"],
                name=current_record["name"],
                rank=current_record["rank"],
                text=text,
                source_start_line=current_record["start_line"],
                source_end_line=current_record["end_line"],
                raw_text="\n".join(x for x in raw_lines if x),
                metadata=current_record["metadata"],
            )
        )
        current_record = None

    def start_record(name: str, rank: str, line_no: int, text_tail: str = ""):
        nonlocal current_record
        if not current_exam or not name:
            return

        record_index = sum(
            1 for row in records if row.exam_id == current_exam.exam_id
        ) + (
            1
            if current_record and current_record["exam_id"] == current_exam.exam_id
            else 0
        )
        current_record = {
            "doc_id": "vie",
            "section_id": current_section_id(),
            "exam_id": current_exam.exam_id,
            "record_id": stable_id(
                "vie-record",
                current_exam.exam_id,
                str(record_index + 1),
                name,
            ),
            "name": compact(name),
            "rank": rank,
            "text_lines": [compact(text_tail)] if text_tail else [],
            "start_line": line_no,
            "end_line": line_no,
            "metadata": {"record_index_in_exam": record_index + 1},
        }

    for lineno, line in enumerate(lines, start=1):
        if not line:
            if current_record:
                current_record["text_lines"].append("")
                current_record["end_line"] = lineno
            continue

        if is_viet_exam_heading(line):
            flush_record()
            if current_exam is not None:
                prev = exams[-1]
                exams[-1] = Exam(
                    prev.doc_id,
                    prev.section_id,
                    prev.exam_id,
                    prev.heading,
                    prev.start_line,
                    lineno - 1,
                    prev.raw_text,
                )

            exam_index += 1
            current_section = ""
            heading = compact(line)
            exam_id = stable_id("vie-exam", str(exam_index), heading)
            section_id = stable_id("vie-section", exam_id, heading)
            current_exam = Exam(
                "vie", section_id, exam_id, heading, lineno, lineno, line
            )
            exams.append(current_exam)
            continue

        if current_exam is None:
            continue

        if is_viet_section_heading(line) or is_viet_person_heading(line):
            flush_record()
            current_section = compact(line)
            continue

        chunks = split_inline_person_chunks(line)
        if chunks:
            flush_record()
            for marker, chunk, start_offset in chunks:
                rank = canonical_viet_rank(marker) or canonical_viet_rank(
                    current_section
                )
                tail = re.sub(r"^\s*" + re.escape(marker), "", chunk, flags=re.I)
                name, bio = extract_viet_name_and_bio(tail)
                if not name:
                    continue
                start_col = lineno
                record_index = (
                    sum(1 for row in records if row.exam_id == current_exam.exam_id) + 1
                )
                records.append(
                    Record(
                        doc_id="vie",
                        section_id=current_section_id(),
                        exam_id=current_exam.exam_id,
                        record_id=stable_id(
                            "vie-record",
                            current_exam.exam_id,
                            str(record_index),
                            name,
                            marker,
                        ),
                        name=name,
                        rank=rank,
                        text=bio,
                        source_start_line=start_col,
                        source_end_line=start_col,
                        raw_text=chunk,
                        metadata={
                            "record_index_in_exam": record_index,
                            "source": "inline_marker",
                            "marker": marker,
                        },
                    )
                )
            continue

        if current_record is None:
            if is_probable_viet_name(line):
                start_record(
                    name=line,
                    rank=canonical_viet_rank(current_section),
                    line_no=lineno,
                )
            continue

        if is_probable_viet_name(line) and not current_record["text_lines"]:
            flush_record()
            start_record(
                name=line,
                rank=canonical_viet_rank(current_section),
                line_no=lineno,
            )
            continue

        current_record["text_lines"].append(line)
        current_record["end_line"] = lineno

    flush_record()
    if exams:
        last = exams[-1]
        exams[-1] = Exam(
            last.doc_id,
            last.section_id,
            last.exam_id,
            last.heading,
            last.start_line,
            len(lines),
            last.raw_text,
        )

    return exams, records
