# Nôm–Việt Alignment Pipeline

Pipeline heuristic dành cho corpus lịch sử Nôm/Chữ Hán ↔ Việt OCR.

## Mục tiêu

Không align trực tiếp theo dòng. Pipeline xây dựng cấu trúc:

RAW
→ normalization
→ Việt/Nôm structural parsing
→ exam alignment
→ person alignment
→ review report
→ final parallel corpus

Với dữ liệu `HVB_005`, parser sử dụng các tín hiệu như:

- triều đại / hoàng đế
- niên hiệu + năm
- `第一甲`, `第二甲`, `第三甲`
- `狀元`, `榜眼`, `探花`
- các heading tiếng Việt như `NĂM`, `Niên-hiệu`, `Trạng-nguyên`, `Bảng-nhẫn`, `Đệ nhất giáp`...
- thứ tự xuất hiện
- tùy chọn dictionary tên Nôm ↔ Việt

> Đây là heuristic parser, không phải parser ngôn ngữ lịch sử hoàn hảo. Cần QA trước khi dùng để train MT.

## Cài đặt

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows
# .venv\Scripts\activate

pip install -e .
```

## Chạy

Đặt raw files vào `data/raw/`, sau đó:

```bash
python -m nomviet.cli all
```

Hoặc:

```bash
python -m nomviet.cli normalize
python -m nomviet.cli parse
python -m nomviet.cli align
python -m nomviet.cli report
```

Kết quả:

```text
data/normalized/
data/structured/
data/aligned/
reports/
```

## Dictionary tên

Tạo:

```text
data/name_dictionary.csv
```

với:

```csv
nom_name,vie_name
阮賢,Nguyễn-Hiền
黎文休,Lê-văn-Hưu
鄧摩羅,Đặng-ma-La
```

Sau đó:

```bash
python -m nomviet.cli align --name-dict data/name_dictionary.csv
```

## Cấu trúc output

`nom_records.jsonl` và `vie_records.jsonl` chứa record có:

```json
{
  "doc_id": "...",
  "section_id": "...",
  "exam_id": "...",
  "record_id": "...",
  "name": "...",
  "rank": "...",
  "text": "...",
  "source_start_line": 123,
  "source_end_line": 130
}
```

`person_alignment.jsonl`:

```json
{
  "alignment_id": "...",
  "exam_id": "...",
  "nom_record_id": "...",
  "vie_record_id": "...",
  "confidence": 0.97,
  "method": "same_exam_order"
}
```

## Lưu ý

1. Không sửa raw files.
2. Không dùng output `aligned/` làm gold corpus ngay.
3. Kiểm tra `reports/alignment_review.tsv`.
4. Chỉ đưa các pair confidence cao vào MT training set.
5. Các trường hợp `1-to-N` nên xử lý ở bước segment alignment sau khi person alignment đã ổn định.
