from pathlib import Path
import hashlib
import re

from .models import Exam, Record
from .patterns import NOM_RANK_RE


def stable_id(*parts):
    raw = "||".join(parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def compact(s):
    return re.sub(r"\s+", " ", s).strip()


EXAM_RE = re.compile(
    r"^\s*(?:"
    r"[甲乙丙丁戊己庚辛壬癸]{1,2}[^ \n]{0,24}(?:年|元年)|"
    r"[\u4e00-\u9fff]{1,10}皇帝|"
    r"Đời Vua\b|NĂM\b|Niên[-‑–—]?hiệu\b"
    r")",
    re.I,
)

HANI_TOKEN_RE = re.compile(r"^[\u3400-\u4dbf\u4e00-\u9fff]+$")
NAME_STOP_TOKENS = {
    "一名",
    "二名",
    "三名",
    "四名",
    "五名",
    "六名",
    "七名",
    "八名",
    "九名",
    "十名",
    "第一",
    "第二",
    "第三",
    "第一名",
    "第二名",
    "第三名",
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
    "父子登科",
    "兄弟登科",
    "黃甲",
    "黃甲以下",
    "出身",
    "及第",
    "節義",
    "名",
    "人",
    "仕至",
    "出身",
    "京",
    "寨",
}

RANK_MAP = {
    "第一甲": "first_class",
    "第二甲": "second_class",
    "第三甲": "third_class",
    "狀元": "trang_nguyen",
    "榜眼": "bang_nhan",
    "探花": "tham_hoa",
    "進士": "tien_si",
    "同進士": "tien_si",
    "會元": "tien_si",
    "世科": "tien_si",
}


def is_nom_exam_heading(line: str) -> bool:
    return bool(EXAM_RE.search(line))


def canonical_rank(label: str) -> str:
    for key, value in RANK_MAP.items():
        if key in label:
            return value
    return ""


def split_rank_chunks(line: str):
    matches = list(NOM_RANK_RE.finditer(line))
    if not matches:
        return []

    chunks = []
    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(line)
        chunks.append((match.group(0), line[start:end].strip()))
    return chunks


def strip_han(token: str) -> str:
    return "".join(
        ch
        for ch in token
        if "\u3400" <= ch <= "\u9fff" or "\U00020000" <= ch <= "\U0002a6df"
    )


def is_pure_name_line(line: str) -> bool:
    compacted = strip_han(compact(line))
    return 2 <= len(compacted) <= 4 and compacted == strip_han(line)


def is_plausible_nom_name(name: str) -> bool:
    if not name:
        return False
    compacted = strip_han(name)
    if compacted != name.replace(" ", ""):
        return False
    if compacted in NAME_STOP_TOKENS:
        return False
    if not (2 <= len(compacted) <= 4):
        return False
    if compacted.isdigit():
        return False
    return True


def extract_nom_name(text: str) -> str:
    cleaned = compact(text)
    if not cleaned:
        return ""

    cleaned = re.sub(
        r"^(?:"
        r"(?:第一|第二|第三)\s*甲\s*(?:一|二|三|四|五|六|七|八|九|十|\d+)?\s*名\s*|"
        r"(?:狀元|榜眼|探花|進士|同進士|會元|世科|父子登科|兄弟登科)\s*"
        r"(?:一|二|三|四|五|六|七|八|九|十|\d+)?\s*(?:名|位)?\s*"
        r")",
        "",
        cleaned,
    )
    cleaned = re.sub(r"^(?:黃甲(?:以下)?|京|寨)\s*", "", cleaned)
    cleaned = re.sub(
        r"^(?:一|二|三|四|五|六|七|八|九|十|\d+)\s*(?:名|位)\s*", "", cleaned
    )

    tokens = [tok for tok in re.split(r"\s+", cleaned) if tok]
    i = 0
    while i < len(tokens):
        raw = tokens[i]
        token = strip_han(raw)
        if not token or token in NAME_STOP_TOKENS:
            i += 1
            continue
        if not HANI_TOKEN_RE.match(token):
            i += 1
            continue

        if len(token) >= 2:
            return token if is_plausible_nom_name(token) else ""

        if i + 1 < len(tokens):
            nxt = strip_han(tokens[i + 1])
            if nxt and HANI_TOKEN_RE.match(nxt) and nxt not in NAME_STOP_TOKENS:
                candidate = token + nxt
                if len(candidate) >= 2:
                    return candidate if is_plausible_nom_name(candidate) else ""
        i += 1

    return ""


def parse_nom(path: Path):
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    lines = [x.strip() for x in lines]

    exams = []
    records = []
    current_exam = None
    current_rank = ""
    current_record = None
    exam_index = 0

    def current_section_id():
        if not current_exam:
            return ""
        anchor = current_rank or current_exam.heading
        return stable_id("nom-section", current_exam.exam_id, anchor)

    def flush_record():
        nonlocal current_record
        if not current_record:
            return
        text = compact(" ".join(current_record["text_lines"]))
        raw_lines = [current_record["name"], *current_record["text_lines"]]
        records.append(
            Record(
                doc_id="nom",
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

    def start_record(name: str, rank: str, line_no: int, raw_text: str = ""):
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
            "doc_id": "nom",
            "section_id": current_section_id(),
            "exam_id": current_exam.exam_id,
            "record_id": stable_id(
                "nom-record",
                current_exam.exam_id,
                str(record_index + 1),
                name,
            ),
            "name": compact(name),
            "rank": rank,
            "text_lines": [compact(raw_text)] if raw_text else [],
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

        if is_nom_exam_heading(line):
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
            current_rank = ""
            heading = compact(line)
            exam_id = stable_id("nom-exam", str(exam_index), heading)
            section_id = stable_id("nom-section", exam_id, heading)
            current_exam = Exam(
                "nom", section_id, exam_id, heading, lineno, lineno, line
            )
            exams.append(current_exam)

            # Some exam heading lines also carry person records inline.
            chunks = split_rank_chunks(line)
            if chunks:
                for marker, chunk in chunks:
                    rank = canonical_rank(marker)
                    name = extract_nom_name(chunk)
                    if not name:
                        continue
                    tail = compact(re.sub(r"^\s*" + re.escape(marker), "", chunk))
                    tail = tail[len(name) :].strip() if tail.startswith(name) else tail
                    record_index = (
                        sum(1 for row in records if row.exam_id == current_exam.exam_id)
                        + 1
                    )
                    records.append(
                        Record(
                            doc_id="nom",
                            section_id=stable_id(
                                "nom-section",
                                current_exam.exam_id,
                                rank or current_exam.heading,
                            ),
                            exam_id=current_exam.exam_id,
                            record_id=stable_id(
                                "nom-record",
                                current_exam.exam_id,
                                str(record_index),
                                name,
                                marker,
                            ),
                            name=name,
                            rank=rank,
                            text=compact(tail),
                            source_start_line=lineno,
                            source_end_line=lineno,
                            raw_text=chunk,
                            metadata={
                                "record_index_in_exam": record_index,
                                "source": "inline_exam_heading",
                                "marker": marker,
                            },
                        )
                    )
            continue

        if current_exam is None:
            continue

        rank_chunks = split_rank_chunks(line)
        if rank_chunks:
            flush_record()
            current_rank = ""
            for marker, chunk in rank_chunks:
                rank = canonical_rank(marker)
                name = extract_nom_name(chunk)
                if not name:
                    current_rank = rank or current_rank
                    continue

                tail = compact(re.sub(r"^\s*" + re.escape(marker), "", chunk))
                tail = tail[len(name) :].strip() if tail.startswith(name) else tail
                record_index = (
                    sum(1 for row in records if row.exam_id == current_exam.exam_id) + 1
                )
                records.append(
                    Record(
                        doc_id="nom",
                        section_id=stable_id(
                            "nom-section",
                            current_exam.exam_id,
                            rank or current_rank or current_exam.heading,
                        ),
                        exam_id=current_exam.exam_id,
                        record_id=stable_id(
                            "nom-record",
                            current_exam.exam_id,
                            str(record_index),
                            name,
                            marker,
                        ),
                        name=name,
                        rank=rank or current_rank,
                        text=compact(tail),
                        source_start_line=lineno,
                        source_end_line=lineno,
                        raw_text=chunk,
                        metadata={
                            "record_index_in_exam": record_index,
                            "source": "inline_marker",
                            "marker": marker,
                        },
                    )
                )
            continue

        name = extract_nom_name(line)
        if current_record is None:
            if name and is_pure_name_line(line):
                start_record(
                    name=name,
                    rank=current_rank,
                    line_no=lineno,
                    raw_text=line,
                )
            continue

        if name and not current_record["text_lines"] and is_pure_name_line(line):
            flush_record()
            start_record(
                name=name,
                rank=current_rank,
                line_no=lineno,
                raw_text=line,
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
