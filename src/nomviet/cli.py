from pathlib import Path
import argparse, shutil
from .normalize import normalize_directory
from .parse_viet import parse_vietnamese
from .parse_nom import parse_nom
from .models import write_jsonl, read_jsonl
from .cluster_people import (
    build_nom_person_blocks,
    build_viet_person_blocks,
    build_viet_structured_text,
)
from .align import (
    align_records,
    build_parallel_corpus,
    build_full_segments_from_exams,
    build_full_segment_alignment,
    load_dict,
    norm_name,
)
from .report import make_report

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw"
NORM = ROOT / "data/normalized"
STRUCT = ROOT / "data/structured"
STRUCT_FULL = ROOT / "data/structured_full"
PERSON = ROOT / "data/person_blocks"
TXT = ROOT / "data/structured_txt"
ALIGNED = ROOT / "data/aligned"
ALIGNED_FULL = ROOT / "data/aligned_full"
FINAL = ROOT / "data/final"
FINAL_FULL = ROOT / "data/final_full"
PERSON_ALIGNED = ROOT / "data/aligned_people"
PERSON_FINAL = ROOT / "data/final_people"
REPORT = ROOT / "reports"


def do_normalize():
    normalize_directory(RAW, NORM)
    print("Normalized files written to", NORM)


def do_parse():
    vie_path = NORM / "HVB_005_vie_raw.txt"
    nom_path = NORM / "HVB_005_sino_raw.txt"
    if not vie_path.exists() or not nom_path.exists():
        do_normalize()
    vie_exams, vie_records = parse_vietnamese(vie_path)
    nom_exams, nom_records = parse_nom(nom_path)

    def dedupe(rows):
        best = {}
        order = []
        for row in rows:
            key = (
                row.exam_id,
                norm_name(row.name),
                row.rank.strip().lower(),
            )
            quality = len(row.text or "") + len(row.raw_text or "")
            if key not in best:
                best[key] = (quality, row)
                order.append(key)
            elif quality > best[key][0]:
                best[key] = (quality, row)
        return [best[key][1] for key in order]

    vie_records = dedupe(vie_records)
    nom_records = dedupe(nom_records)

    STRUCT.mkdir(parents=True, exist_ok=True)
    write_jsonl(STRUCT / "vie_exams.jsonl", vie_exams)
    write_jsonl(STRUCT / "vie_records.jsonl", vie_records)
    write_jsonl(STRUCT / "nom_exams.jsonl", nom_exams)
    write_jsonl(STRUCT / "nom_records.jsonl", nom_records)
    print("Parsed:")
    print("  Việt exams:", len(vie_exams), "records:", len(vie_records))
    print("  Nôm exams:", len(nom_exams), "records:", len(nom_records))

    # Full-coverage segmentation: keep every non-empty raw line inside the
    # detected exam blocks so the raw books can be aligned end-to-end.
    STRUCT_FULL.mkdir(parents=True, exist_ok=True)
    nom_full_segments = build_full_segments_from_exams(
        NORM / "HVB_005_sino_raw.txt", nom_exams, "nom"
    )
    vie_full_segments = build_full_segments_from_exams(
        NORM / "HVB_005_vie_raw.txt", vie_exams, "vie"
    )
    write_jsonl(STRUCT_FULL / "nom_segments.jsonl", nom_full_segments)
    write_jsonl(STRUCT_FULL / "vie_segments.jsonl", vie_full_segments)
    print("  Full segments:")
    print("    Nôm segments:", len(nom_full_segments))
    print("    Việt segments:", len(vie_full_segments))


def do_cluster_people():
    vie_path = NORM / "HVB_005_vie_raw.txt"
    nom_path = NORM / "HVB_005_sino_raw.txt"
    if not vie_path.exists() or not nom_path.exists():
        do_normalize()

    vie_exams, _ = parse_vietnamese(vie_path)
    nom_exams, _ = parse_nom(nom_path)

    PERSON.mkdir(parents=True, exist_ok=True)
    vie_people = build_viet_person_blocks(vie_path, vie_exams)
    nom_people = build_nom_person_blocks(nom_path, nom_exams)
    write_jsonl(PERSON / "vie_people.jsonl", vie_people)
    write_jsonl(PERSON / "nom_people.jsonl", nom_people)
    print("Person blocks:")
    print("  Việt people:", len(vie_people))
    print("  Nôm people:", len(nom_people))


def do_structure_vie():
    vie_path = NORM / "HVB_005_vie_raw.txt"
    if not vie_path.exists():
        do_normalize()
    vie_exams, _ = parse_vietnamese(vie_path)
    TXT.mkdir(parents=True, exist_ok=True)
    out_path = TXT / "HVB_005_vie_structured.txt"
    out_path.write_text(
        build_viet_structured_text(vie_path, vie_exams), encoding="utf-8"
    )
    print("Structured Vietnamese TXT written to", out_path)


def do_align(name_dict=None):
    nom = read_jsonl(STRUCT / "nom_records.jsonl")
    vie = read_jsonl(STRUCT / "vie_records.jsonl")
    d = load_dict(name_dict)
    al = align_records(nom, vie, d)
    ALIGNED.mkdir(parents=True, exist_ok=True)
    write_jsonl(ALIGNED / "person_alignment.jsonl", al)
    FINAL.mkdir(parents=True, exist_ok=True)
    final_rows = build_parallel_corpus(nom, vie, al, min_confidence=0.80)
    write_jsonl(FINAL / "parallel_corpus.jsonl", final_rows)
    print("Alignment candidates:", len(al))
    print("High-confidence pairs:", len(final_rows))


def do_full_align():
    if (
        not (STRUCT_FULL / "nom_segments.jsonl").exists()
        or not (STRUCT_FULL / "vie_segments.jsonl").exists()
    ):
        do_parse()
    nom_exams = read_jsonl(STRUCT / "nom_exams.jsonl")
    vie_exams = read_jsonl(STRUCT / "vie_exams.jsonl")
    nom_segments = read_jsonl(STRUCT_FULL / "nom_segments.jsonl")
    vie_segments = read_jsonl(STRUCT_FULL / "vie_segments.jsonl")
    full_alignments = build_full_segment_alignment(
        nom_segments, vie_segments, nom_exams, vie_exams
    )
    ALIGNED_FULL.mkdir(parents=True, exist_ok=True)
    write_jsonl(ALIGNED_FULL / "segment_alignment.jsonl", full_alignments)
    FINAL_FULL.mkdir(parents=True, exist_ok=True)
    write_jsonl(FINAL_FULL / "parallel_corpus.jsonl", full_alignments)
    print("Full segment alignments:", len(full_alignments))


def do_person_align(name_dict=None):
    if (
        not (PERSON / "nom_people.jsonl").exists()
        or not (PERSON / "vie_people.jsonl").exists()
    ):
        do_cluster_people()
    nom = read_jsonl(PERSON / "nom_people.jsonl")
    vie = read_jsonl(PERSON / "vie_people.jsonl")
    d = load_dict(name_dict)
    al = align_records(nom, vie, d)
    PERSON_ALIGNED.mkdir(parents=True, exist_ok=True)
    write_jsonl(PERSON_ALIGNED / "person_alignment.jsonl", al)
    PERSON_FINAL.mkdir(parents=True, exist_ok=True)
    final_rows = build_parallel_corpus(nom, vie, al, min_confidence=0.80)
    write_jsonl(PERSON_FINAL / "parallel_corpus.jsonl", final_rows)
    print("Person alignment candidates:", len(al))
    print("Person high-confidence pairs:", len(final_rows))


def do_report():
    make_report(STRUCT, ALIGNED, REPORT, FINAL)
    if (ALIGNED_FULL / "segment_alignment.jsonl").exists():
        make_report(STRUCT_FULL, ALIGNED_FULL, REPORT, FINAL_FULL)
    print("Reports written to", REPORT)


def do_all(name_dict=None):
    do_normalize()
    do_parse()
    do_structure_vie()
    do_cluster_people()
    do_align(name_dict)
    do_person_align(name_dict)
    do_full_align()
    do_report()


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("normalize")
    sub.add_parser("parse")
    a = sub.add_parser("align")
    a.add_argument("--name-dict", default=None)
    sub.add_parser("report")
    sub.add_parser("full")
    sub.add_parser("cluster-people")
    sub.add_parser("structure-vie")
    pa = sub.add_parser("align-people")
    pa.add_argument("--name-dict", default=None)
    aa = sub.add_parser("all")
    aa.add_argument("--name-dict", default=None)
    args = p.parse_args()
    if args.cmd == "normalize":
        do_normalize()
    elif args.cmd == "parse":
        do_parse()
    elif args.cmd == "align":
        do_align(args.name_dict)
    elif args.cmd == "report":
        do_report()
    elif args.cmd == "full":
        do_full_align()
    elif args.cmd == "cluster-people":
        do_cluster_people()
    elif args.cmd == "structure-vie":
        do_structure_vie()
    elif args.cmd == "align-people":
        do_person_align(args.name_dict)
    elif args.cmd == "all":
        do_all(args.name_dict)


if __name__ == "__main__":
    main()
