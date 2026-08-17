from pathlib import Path
from .models import read_jsonl


def make_report(
    structured_dir: Path,
    aligned_dir: Path,
    report_dir: Path,
    final_dir: Path | None = None,
):
    report_dir.mkdir(parents=True, exist_ok=True)
    nom_path = structured_dir / "nom_records.jsonl"
    vie_path = structured_dir / "vie_records.jsonl"
    if not nom_path.exists():
        nom_path = structured_dir / "nom_segments.jsonl"
    if not vie_path.exists():
        vie_path = structured_dir / "vie_records.jsonl"
    if not vie_path.exists():
        vie_path = structured_dir / "vie_segments.jsonl"
    nom = read_jsonl(nom_path)
    vie = read_jsonl(vie_path)
    al_path = aligned_dir / "person_alignment.jsonl"
    if not al_path.exists():
        al_path = aligned_dir / "segment_alignment.jsonl"
    al = read_jsonl(al_path)
    final_rows = []
    if final_dir and (final_dir / "parallel_corpus.jsonl").exists():
        final_rows = read_jsonl(final_dir / "parallel_corpus.jsonl")

    lines = [
        "# Nôm–Việt alignment report",
        "",
        f"- Nôm records: {len(nom)}",
        f"- Việt records: {len(vie)}",
        f"- Alignment candidates: {len(al)}",
        f"- High-confidence pairs: {len(final_rows)}",
        "",
        "## Confidence distribution",
    ]
    buckets = {">=0.95": 0, "0.80-0.95": 0, "<0.80": 0}
    for x in al:
        c = float(x["confidence"])
        if c >= 0.95:
            buckets[">=0.95"] += 1
        elif c >= 0.80:
            buckets["0.80-0.95"] += 1
        else:
            buckets["<0.80"] += 1
    for k, v in buckets.items():
        lines.append(f"- {k}: {v}")

    if final_rows:
        lines.extend(
            [
                "",
                "## Final corpus",
                f"- Rows written: {len(final_rows)}",
            ]
        )

    (report_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    review_name = "alignment_review.tsv"
    if al and "nom_name" not in al[0]:
        review_name = "alignment_review_full.tsv"

    with open(report_dir / review_name, "w", encoding="utf-8") as f:
        if review_name == "alignment_review.tsv":
            f.write("alignment_id\texam_id\tnom_name\tvie_name\tconfidence\tmethod\n")
            for x in al:
                f.write(
                    f"{x['alignment_id']}\t{x['exam_id']}\t{x['nom_name']}\t"
                    f"{x['vie_name']}\t{x['confidence']}\t{x['method']}\n"
                )
        else:
            f.write(
                "alignment_id\texam_id\tnom_segment_id\tvie_segment_id\tconfidence\tmethod\n"
            )
            for x in al:
                f.write(
                    f"{x['alignment_id']}\t{x['exam_id']}\t{x['nom_segment_id']}\t"
                    f"{x['vie_segment_id']}\t{x['confidence']}\t{x['method']}\n"
                )
