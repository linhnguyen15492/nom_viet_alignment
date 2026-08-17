from pathlib import Path
import hashlib
import re

from .models import Exam, Record
from .patterns import (
    is_probable_viet_name,
    is_viet_exam_heading,
    is_viet_person_heading,
    is_viet_section_heading,
)
from .parse_nom import (
    canonical_rank as nom_canonical_rank,
    compact as nom_compact,
    extract_nom_name,
    is_nom_exam_heading,
    split_rank_chunks,
)


def stable_id(*parts):
    raw = "||".join(parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def read_lines(path: Path):
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def is_pure_viet_name(line: str) -> bool:
    return is_probable_viet_name(line) and len(line.strip()) <= 80


def is_pure_nom_name(line: str) -> bool:
    clean = re.sub(r"\s+", "", line.strip())
    return bool(re.fullmatch(r"[\u3400-\u4dbf\u4e00-\u9fff]{2,4}", clean))


def dedupe_blocks(blocks):
    best = {}
    order = []
    for row in blocks:
        key = (row.exam_id, re.sub(r"\s+", "", row.name), row.rank.strip().lower())
        quality = len(row.text or "") + len(row.raw_text or "")
        if key not in best:
            best[key] = (quality, row)
            order.append(key)
        elif quality > best[key][0]:
            best[key] = (quality, row)
    return [best[key][1] for key in order]


def build_viet_person_blocks(raw_path: Path, exams):
    lines = read_lines(raw_path)
    blocks = []

    for exam_idx, exam in enumerate(sorted(exams, key=lambda x: x.start_line), start=1):
        current = None
        current_rank = ""

        def flush():
            nonlocal current
            if not current:
                return
            text = "\n".join(current["text_lines"]).strip()
            raw_text = "\n".join(current["raw_lines"]).strip()
            blocks.append(
                Record(
                    doc_id="vie",
                    section_id=current["section_id"],
                    exam_id=current["exam_id"],
                    record_id=current["record_id"],
                    name=current["name"],
                    rank=current["rank"],
                    text=text,
                    source_start_line=current["start_line"],
                    source_end_line=current["end_line"],
                    raw_text=raw_text,
                    metadata=current["metadata"],
                )
            )
            current = None

        for lineno in range(exam.start_line, exam.end_line + 1):
            line = lines[lineno - 1].strip()

            if not line:
                if current:
                    current["text_lines"].append("")
                    current["raw_lines"].append("")
                    current["end_line"] = lineno
                continue

            if is_viet_exam_heading(line):
                flush()
                current_rank = ""
                continue

            if is_viet_section_heading(line) or is_viet_person_heading(line):
                flush()
                current_rank = line
                continue

            if is_pure_viet_name(line):
                flush()
                record_index = len(blocks) + 1
                current = {
                    "section_id": stable_id(
                        "vie-person-section", exam.exam_id, current_rank or exam.heading
                    ),
                    "exam_id": exam.exam_id,
                    "record_id": stable_id(
                        "vie-person", exam.exam_id, str(record_index), line
                    ),
                    "name": line.strip(),
                    "rank": current_rank,
                    "text_lines": [line.strip()],
                    "raw_lines": [line],
                    "start_line": lineno,
                    "end_line": lineno,
                    "metadata": {"record_index_in_exam": record_index},
                }
                current_rank = ""
                continue

            if current:
                current["text_lines"].append(line)
                current["raw_lines"].append(line)
                current["end_line"] = lineno

        flush()

    return dedupe_blocks(blocks)


def build_viet_structured_text(raw_path: Path, exams):
    """
    Reflow Vietnamese OCR into paragraph-like chunks.

    Output rules:
    - keep exam and section headings as standalone lines
    - start a new paragraph at each likely person name line
    - merge subsequent biography lines into the same paragraph
    - treat blank lines as internal whitespace, not paragraph boundaries
    - separate chunks with a blank line
    """
    lines = read_lines(raw_path)
    chunks = []

    def is_heading_chunk(text: str) -> bool:
        return is_viet_exam_heading(text) or is_viet_section_heading(text)

    def append_chunk(text: str):
        if not text:
            return
        chunks.append(text)

    def flush(buffer):
        if not buffer:
            return
        text = re.sub(r"\s+", " ", " ".join(buffer)).strip()
        if text:
            append_chunk(text)
        buffer.clear()

    for exam in sorted(exams, key=lambda x: x.start_line):
        buffer = []

        for lineno in range(exam.start_line, exam.end_line + 1):
            line = lines[lineno - 1].strip()
            if not line:
                continue

            if (
                is_viet_exam_heading(line)
                or is_viet_section_heading(line)
                or is_viet_person_heading(line)
            ):
                flush(buffer)
                append_chunk(line)
                continue

            if is_pure_viet_name(line):
                flush(buffer)
                buffer.append(line)
                continue

            buffer.append(line)

        flush(buffer)

    merged = []
    for text in chunks:
        if (
            merged
            and not is_heading_chunk(merged[-1])
            and not is_heading_chunk(text)
            and not is_pure_viet_name(text)
            and re.match(r"^[a-zà-ỹđ]", text)
        ):
            merged[-1] = f"{merged[-1]} {text}".strip()
            continue
        merged.append(text)

    text = "\n\n".join(merged).strip()
    text = re.sub(r"\n{2,}(?=[a-zà-ỹđ])", " ", text)
    return text + "\n"


def build_nom_person_blocks(raw_path: Path, exams):
    lines = read_lines(raw_path)
    blocks = []

    for exam_idx, exam in enumerate(sorted(exams, key=lambda x: x.start_line), start=1):
        current = None
        current_rank = ""

        def flush():
            nonlocal current
            if not current:
                return
            text = "\n".join(current["text_lines"]).strip()
            raw_text = "\n".join(current["raw_lines"]).strip()
            blocks.append(
                Record(
                    doc_id="nom",
                    section_id=current["section_id"],
                    exam_id=current["exam_id"],
                    record_id=current["record_id"],
                    name=current["name"],
                    rank=current["rank"],
                    text=text,
                    source_start_line=current["start_line"],
                    source_end_line=current["end_line"],
                    raw_text=raw_text,
                    metadata=current["metadata"],
                )
            )
            current = None

        for lineno in range(exam.start_line, exam.end_line + 1):
            line = lines[lineno - 1].strip()

            if not line:
                if current:
                    current["text_lines"].append("")
                    current["raw_lines"].append("")
                    current["end_line"] = lineno
                continue

            if is_nom_exam_heading(line):
                flush()
                current_rank = ""
                continue

            # Section/rank context lines. We keep them as context, but they do not
            # start a person block on their own.
            if any(
                token in line
                for token in [
                    "第一甲",
                    "第二甲",
                    "第三甲",
                    "狀元",
                    "榜眼",
                    "探花",
                    "進士",
                    "同進士",
                    "會元",
                    "世科",
                ]
            ):
                current_rank = line

            chunks = split_rank_chunks(line)
            if chunks:
                flush()
                for idx, (marker, chunk) in enumerate(chunks):
                    name = extract_nom_name(chunk)
                    if not name:
                        continue
                    record_index = len(blocks) + 1
                    block = {
                        "section_id": stable_id(
                            "nom-person-section",
                            exam.exam_id,
                            current_rank or exam.heading,
                        ),
                        "exam_id": exam.exam_id,
                        "record_id": stable_id(
                            "nom-person", exam.exam_id, str(record_index), name, marker
                        ),
                        "name": name,
                        "rank": nom_canonical_rank(marker)
                        or nom_canonical_rank(current_rank),
                        "text_lines": [nom_compact(chunk)],
                        "raw_lines": [line],
                        "start_line": lineno,
                        "end_line": lineno,
                        "metadata": {
                            "record_index_in_exam": record_index,
                            "marker": marker,
                        },
                    }
                    # Keep only the last chunk open for continuation.
                    if idx < len(chunks) - 1:
                        blocks.append(
                            Record(
                                doc_id="nom",
                                section_id=block["section_id"],
                                exam_id=block["exam_id"],
                                record_id=block["record_id"],
                                name=block["name"],
                                rank=block["rank"],
                                text="\n".join(block["text_lines"]).strip(),
                                source_start_line=block["start_line"],
                                source_end_line=block["end_line"],
                                raw_text="\n".join(block["raw_lines"]).strip(),
                                metadata=block["metadata"],
                            )
                        )
                    else:
                        current = block
                current_rank = ""
                continue

            name = extract_nom_name(line)
            if name and (is_pure_nom_name(line) or len(line) <= 40 or current_rank):
                flush()
                record_index = len(blocks) + 1
                current = {
                    "section_id": stable_id(
                        "nom-person-section", exam.exam_id, current_rank or exam.heading
                    ),
                    "exam_id": exam.exam_id,
                    "record_id": stable_id(
                        "nom-person", exam.exam_id, str(record_index), name
                    ),
                    "name": name,
                    "rank": nom_canonical_rank(current_rank),
                    "text_lines": [nom_compact(line)],
                    "raw_lines": [line],
                    "start_line": lineno,
                    "end_line": lineno,
                    "metadata": {"record_index_in_exam": record_index},
                }
                current_rank = ""
                continue

            if current:
                current["text_lines"].append(line)
                current["raw_lines"].append(line)
                current["end_line"] = lineno

        flush()

    return dedupe_blocks(blocks)
