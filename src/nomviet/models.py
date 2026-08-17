from dataclasses import dataclass, asdict
from typing import Optional
import json


@dataclass
class Record:
    doc_id: str
    section_id: str
    exam_id: str
    record_id: str
    name: str
    rank: str
    text: str
    source_start_line: int
    source_end_line: int
    raw_text: str = ""
    metadata: Optional[dict] = None

    def to_dict(self):
        return asdict(self)


@dataclass
class Exam:
    doc_id: str
    section_id: str
    exam_id: str
    heading: str
    start_line: int
    end_line: int
    raw_text: str

    def to_dict(self):
        return asdict(self)


@dataclass
class Alignment:
    alignment_id: str
    exam_id: str
    nom_record_id: str
    vie_record_id: str
    confidence: float
    method: str
    nom_name: str
    vie_name: str
    notes: str = ""

    def to_dict(self):
        return asdict(self)


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            obj = row.to_dict() if hasattr(row, "to_dict") else row
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
