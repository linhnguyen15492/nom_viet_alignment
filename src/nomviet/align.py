from pathlib import Path
import csv
import hashlib
import re

from .models import Alignment, read_jsonl, write_jsonl
from .patterns import is_probable_viet_name


def norm_name(s):
    s = (s or "").lower()
    s = s.replace("-", "").replace("–", "").replace("—", "")
    s = re.sub(r"[\s\.,:;，。]", "", s)
    return s


def load_dict(path):
    if not path:
        return {}
    d = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("nom_name") and row.get("vie_name"):
                d[norm_name(row["nom_name"])] = row["vie_name"]
    return d


def rank_group(value):
    s = norm_name(value)
    if not s:
        return ""
    if any(key in s for key in ["firstclass", "đệnhất", "第一甲"]):
        return "first_class"
    if any(key in s for key in ["secondclass", "đệnhị", "第二甲"]):
        return "second_class"
    if any(key in s for key in ["thirdclass", "đệtam", "第三甲"]):
        return "third_class"
    if any(key in s for key in ["trangnguyen", "狀元"]):
        return "trang_nguyen"
    if any(key in s for key in ["bangnhan", "榜眼"]):
        return "bang_nhan"
    if any(key in s for key in ["thamhoa", "探花"]):
        return "tham_hoa"
    if any(key in s for key in ["tiensi", "進士"]):
        return "tien_si"
    if "dodao" in s:
        return "do_dau"
    return s


def plausible_nom_name(name):
    cleaned = re.sub(r"\s+", "", name or "")
    if not cleaned:
        return False
    if not re.fullmatch(r"[\u3400-\u4dbf\u4e00-\u9fff]{2,4}", cleaned):
        return False
    if any(ch in cleaned for ch in "名位出身及第第一第二第三四五六七八九十"):
        return False
    if any(ch in cleaned for ch in "節別"):
        return False
    return True


def ordered_exams(records):
    grouped = {}
    order = []
    for row in records:
        exam_id = row["exam_id"]
        if exam_id not in grouped:
            grouped[exam_id] = []
            order.append(exam_id)
        grouped[exam_id].append(row)
    return order, grouped


def similarity(a, b):
    a, b = norm_name(a), norm_name(b)
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    # Lightweight normalized edit similarity.
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    dist = prev[-1]
    return 1 - dist / max(len(a), len(b))


def exam_alignment_pairs(nom_records, vie_records):
    nom_order, nom_grouped = ordered_exams(nom_records)
    vie_order, vie_grouped = ordered_exams(vie_records)

    n = min(len(nom_order), len(vie_order))
    pairs = []
    for idx in range(n):
        nom_exam_id = nom_order[idx]
        vie_exam_id = vie_order[idx]
        pairs.append((f"order_{idx:04d}", nom_exam_id, vie_exam_id, nom_grouped[nom_exam_id], vie_grouped[vie_exam_id]))
    return pairs


def align_records(nom_records, vie_records, name_dict=None):
    name_dict = name_dict or {}
    alignments = []

    for exam_key, nom_exam_id, vie_exam_id, ns, vs in exam_alignment_pairs(nom_records, vie_records):
        if not ns or not vs:
            continue

        for i, n in enumerate(ns):
            candidate_indices = {i}
            if len(ns) != len(vs):
                if len(ns) == 1:
                    candidate_indices.update({0})
                elif len(vs) == 1:
                    candidate_indices.update({0})
                else:
                    center = round(i * (len(vs) - 1) / max(1, len(ns) - 1))
                    candidate_indices.update({max(0, center - 1), center, min(len(vs) - 1, center + 1)})

            best = None
            for j in sorted(candidate_indices):
                if j < 0 or j >= len(vs):
                    continue
                v = vs[j]
                order_score = 1 - abs(
                    (i / max(1, len(ns) - 1)) - (j / max(1, len(vs) - 1))
                )
                n_rank = rank_group(n.get("rank", ""))
                v_rank = rank_group(v.get("rank", ""))
                if n_rank and n_rank == v_rank:
                    rank_score = 1.0
                elif not n_rank and not v_rank:
                    rank_score = 0.6
                elif n_rank or v_rank:
                    rank_score = 0.35
                else:
                    rank_score = 0.0

                dict_match = name_dict.get(norm_name(n.get("name", "")))
                dict_score = 1.0 if dict_match and norm_name(dict_match) == norm_name(v.get("name", "")) else 0.0
                name_score = similarity(n.get("name", ""), v.get("name", ""))

                score = (
                    0.52 * order_score
                    + 0.28 * rank_score
                    + 0.10 * dict_score
                    + 0.10 * name_score
                )
                if best is None or score > best[0]:
                    best = (score, j, order_score, rank_score, dict_score, name_score)

            if best is None:
                continue

            score, j, order_score, rank_score, dict_score, name_score = best
            v = vs[j]
            method = "order"
            if dict_score:
                method = "dictionary+order"
            elif rank_score >= 0.99:
                method = "rank+order"
            elif name_score >= 0.85:
                method = "name+order"
            aid = hashlib.sha1(f"{n['record_id']}::{v['record_id']}".encode("utf-8")).hexdigest()[:12]
            notes = ""
            alignments.append(
                Alignment(
                    aid,
                    exam_key,
                    n["record_id"],
                    v["record_id"],
                    round(float(score), 4),
                    method,
                    n["name"],
                    v["name"],
                    notes,
                )
            )

    return alignments


def write_review(path, alignments):
    with open(path, "w", encoding="utf-8") as f:
        f.write("alignment_id\texam_id\tnom_name\tvie_name\tconfidence\tmethod\n")
        for a in alignments:
            f.write(
                f"{a.alignment_id}\t{a.exam_id}\t{a.nom_name}\t{a.vie_name}\t{a.confidence}\t{a.method}\n"
            )


def build_parallel_corpus(nom_records, vie_records, alignments, min_confidence=0.85):
    nom_by_id = {row["record_id"]: row for row in nom_records}
    vie_by_id = {row["record_id"]: row for row in vie_records}
    rows = []
    for al in alignments:
        if al.method != "dictionary+order":
            continue
        if al.confidence < min_confidence:
            continue
        n = nom_by_id.get(al.nom_record_id)
        v = vie_by_id.get(al.vie_record_id)
        if not n or not v:
            continue
        if not plausible_nom_name(n.get("name", "")):
            continue
        if not is_probable_viet_name(v.get("name", "")):
            continue
        rows.append(
            {
                "alignment_id": al.alignment_id,
                "exam_id": al.exam_id,
                "nom_record_id": al.nom_record_id,
                "vie_record_id": al.vie_record_id,
                "confidence": al.confidence,
                "method": al.method,
                "nom_name": al.nom_name,
                "vie_name": al.vie_name,
                "nom_text": n.get("text", ""),
                "vie_text": v.get("text", ""),
                "nom_rank": n.get("rank", ""),
                "vie_rank": v.get("rank", ""),
                "nom_source_start_line": n.get("source_start_line"),
                "nom_source_end_line": n.get("source_end_line"),
                "vie_source_start_line": v.get("source_start_line"),
                "vie_source_end_line": v.get("source_end_line"),
            }
        )
    return rows


def build_full_segments_from_exams(raw_path: Path, exams, doc_id: str):
    lines = raw_path.read_text(encoding="utf-8", errors="replace").splitlines()
    segments = []
    for exam_index, exam in enumerate(sorted(exams, key=lambda x: x.start_line), start=1):
        for line_no in range(exam.start_line, exam.end_line + 1):
            if line_no < 1 or line_no > len(lines):
                continue
            text = lines[line_no - 1].strip()
            if not text:
                continue
            segment_id = hashlib.sha1(
                f"{doc_id}::{exam.exam_id}::{line_no}::{text[:120]}".encode("utf-8")
            ).hexdigest()[:12]
            segments.append(
                {
                    "doc_id": doc_id,
                    "exam_id": exam.exam_id,
                    "exam_index": exam_index,
                    "segment_id": segment_id,
                    "line_no": line_no,
                    "text": text,
                    "segment_type": "line",
                    "heading": exam.heading,
                }
            )
    return segments


def _ordered_exam_ids(exams):
    return [
        e["exam_id"] if isinstance(e, dict) else e.exam_id
        for e in sorted(
            exams,
            key=lambda x: x["start_line"] if isinstance(x, dict) else x.start_line,
        )
    ]


def _proportional_index(src_idx, src_len, dst_len):
    if src_len <= 1 or dst_len <= 1:
        return 0
    return round(src_idx * (dst_len - 1) / max(1, src_len - 1))


def build_full_segment_alignment(nom_segments, vie_segments, nom_exams, vie_exams):
    nom_exam_ids = _ordered_exam_ids(nom_exams)
    vie_exam_ids = _ordered_exam_ids(vie_exams)

    if not nom_exam_ids or not vie_exam_ids:
        return []

    # Bidirectional exam pairing to cover all exam blocks on both sides.
    pair_keys = []
    seen = set()

    for i, nom_exam_id in enumerate(nom_exam_ids):
        j = _proportional_index(i, len(nom_exam_ids), len(vie_exam_ids))
        key = (nom_exam_id, vie_exam_ids[j])
        if key not in seen:
            seen.add(key)
            pair_keys.append(key)

    for j, vie_exam_id in enumerate(vie_exam_ids):
        i = _proportional_index(j, len(vie_exam_ids), len(nom_exam_ids))
        key = (nom_exam_ids[i], vie_exam_id)
        if key not in seen:
            seen.add(key)
            pair_keys.append(key)

    nom_by_exam = {}
    vie_by_exam = {}
    for seg in nom_segments:
        nom_by_exam.setdefault(seg["exam_id"], []).append(seg)
    for seg in vie_segments:
        vie_by_exam.setdefault(seg["exam_id"], []).append(seg)

    alignments = []
    for nom_exam_id, vie_exam_id in pair_keys:
        ns = nom_by_exam.get(nom_exam_id, [])
        vs = vie_by_exam.get(vie_exam_id, [])
        if not ns or not vs:
            continue

        pair_count = max(len(ns), len(vs))
        for idx in range(pair_count):
            ni = _proportional_index(idx, pair_count, len(ns))
            vi = _proportional_index(idx, pair_count, len(vs))
            n = ns[ni]
            v = vs[vi]
            length_score = 1 - abs(len(n["text"]) - len(v["text"])) / max(len(n["text"]), len(v["text"]), 1)
            order_score = 1 - abs(
                (ni / max(1, len(ns) - 1)) - (vi / max(1, len(vs) - 1))
            )
            text_score = similarity(n["text"], v["text"])
            score = round(0.35 * order_score + 0.25 * length_score + 0.40 * text_score, 4)
            alignment_id = hashlib.sha1(
                f"{n['segment_id']}::{v['segment_id']}".encode("utf-8")
            ).hexdigest()[:12]
            alignments.append(
                {
                    "alignment_id": alignment_id,
                    "exam_id": f"{nom_exam_id}::{vie_exam_id}",
                    "nom_exam_id": nom_exam_id,
                    "vie_exam_id": vie_exam_id,
                    "nom_segment_id": n["segment_id"],
                    "vie_segment_id": v["segment_id"],
                    "nom_line_no": n["line_no"],
                    "vie_line_no": v["line_no"],
                    "confidence": score,
                    "method": "full_line_order",
                    "nom_text": n["text"],
                    "vie_text": v["text"],
                }
            )
    return alignments
