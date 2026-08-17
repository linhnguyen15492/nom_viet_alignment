# Nôm–Việt Machine Translation Corpus

## Data Processing & Alignment Investigation Notes

> Ghi lại các bước đã tìm hiểu, các phát hiện từ corpus, quyết định thiết kế hiện tại và các vấn đề còn tồn đọng trước khi xây dựng parallel corpus Nôm–Việt.

---

## 1. Bối cảnh bài toán

Dataset gồm hai file TXT:

- **Nôm / Hán-Nôm**: văn bản viết tương đối liền mạch.
- **Việt**: bản OCR, bị xuống dòng rất nhiều.

File Việt có đặc điểm:

- Một dòng có thể là tên người đỗ đạt.
- Các dòng tiếp theo có thể là phần giới thiệu/tiểu sử.
- OCR line break không nhất thiết phản ánh cấu trúc văn bản gốc.

Mục tiêu cuối là tạo corpus song song ở mức:

```text
Nôm biography <-> Việt biography
```

---

## 2. Pipeline tổng thể

Không align trực tiếp hai file raw.

```text
RAW TXT
   ↓
1. Normalization
   ↓
2. Structural Inspection
   ↓
3. Vietnamese Parsing
   ↓
4. Nôm Parsing
   ↓
5. Exam Alignment
   ↓
6. Person Alignment
   ↓
7. Biography / Segment Alignment
   ↓
8. Quality Control
   ↓
9. Train / Validation / Test
   ↓
10. MT Dataset
```

Nguyên tắc: đưa cả hai corpus về representation có cấu trúc trước khi alignment.

---

## 3. Bước 1 — Normalization

Mục tiêu:

- Chuẩn hóa Unicode.
- Chuẩn hóa whitespace.
- Giữ line boundary.
- Không làm mất thông tin vị trí trong source.
- Không normalization quá mạnh làm thay đổi Hán-Nôm hoặc OCR.

Nên giữ được:

```text
source line number
original text
normalized text
```

**Trạng thái: đã thực hiện.**

---

## 4. Bước 2 — Structural Inspection

Sau normalization, cần khảo sát structure trước khi viết parser.

Mục tiêu:

1. Đếm số dòng.
2. Đếm dòng rỗng / không rỗng.
3. Thống kê độ dài dòng.
4. Tìm structural markers.
5. Xem context xung quanh marker.
6. Phát hiện repeated lines.
7. Phát hiện OCR fragmentation.
8. Phân biệt marker thực sự với marker chỉ xuất hiện trong biography.

Đã xây dựng `inspect.py` cho bước này.

---

## 5. Kết quả inspection của file Nôm

Đã thu được:

```text
year                     :     98
emperor                  :     60
first_class              :    137
second_class             :    200
third_class              :    223
trang_nguyen             :     30
bang_nhan                :     18
tham_hoa                 :     24
tien_si                  :    405
first_person             :      6
second_person            :      8
third_person             :    110
```

### Các marker

**Exam-related candidates**

- `year`
- `emperor`

**Rank / section candidates**

- `first_class`
- `second_class`
- `third_class`

**Specific ranks**

- `trang_nguyen`
- `bang_nhan`
- `tham_hoa`

**Degree / classification**

- `tien_si`

**Person rank candidates**

- `first_person`
- `second_person`
- `third_person`

---

## 6. Phát hiện quan trọng từ thống kê Nôm

Không được giả định mọi marker là exam boundary.

Ví dụ:

```text
year       = 98
emperor    = 60
tien_si    = 405
```

Do đó `進士` không thể đơn giản được coi là exam boundary.

Tương tự, không nên dùng:

```python
if "狀元" in line:
    new_exam()
```

Các marker này nhiều khả năng là metadata về rank/degree/person.

---

## 7. `第一甲 / 第二甲 / 第三甲`

Các pattern xuất hiện nhiều:

```text
第一甲
第二甲
第三甲
```

Hypothesis hiện tại:

```text
Exam
├── 第一甲
├── 第二甲
└── 第三甲
```

Tức đây có khả năng là rank/section structure trong một exam.

Tuy nhiên cần tiếp tục kiểm chứng bằng context.

---

## 8. Inspection file Việt — phát hiện quan trọng

Đã kiểm tra context của `Đệ nhất giáp`.

### Case 1 — Section heading

```text
208 | Đệ nhất giáp, trúng 3 người : (thiếu tên hai người).
209 | Lưu-thúc-Du
210 | Người hạt Gia-định làng Trạm-lộ, tiền - tộ ông
```

Đây là heading của một nhóm người.

Ngoài ra có metadata:

```text
trúng 3 người
(thiếu tên hai người)
```

Đây là signal hữu ích cho QA.

### Case 2 — Section heading

```text
261 | Đệ nhất Giáp :
262 | Phạm-công-Bình
263 | Người huyện An-lạc.
```

`Đệ nhất Giáp :` là section heading.

Sau heading là tên người, rồi biography.

### Case 3 — Không phải section heading

```text
558 | Người làng Đồng-lý, huyện An-định, khoa ấy ông
559 | không chịu nhận trúng tuyển vì không dỗ được đệ nhất
560 | giáp cấp đệ, khoa sau dỗ lại đệ nhất giáp cấp đệ.
561 | Trần-Bàn
```

Ở đây `đệ nhất giáp` chỉ là nội dung biography.

**Kết luận:** không thể dùng:

```python
if "Đệ nhất giáp" in line:
    section = "Đệ nhất giáp"
```

---

## 9. Thiết kế parser Việt

Regex kiểu:

```python
r"\bĐệ\s+nhất\s+giáp\b"
```

là quá rộng.

Cần phân biệt:

```text
SECTION HEADER
```

và:

```text
MENTION INSIDE BIOGRAPHY
```

Do đó cần:

```python
is_section_header(line)
```

thay vì chỉ:

```python
contains_section_keyword(line)
```

---

## 10. State-machine parser

Parser nên theo state:

```text
DOCUMENT
   ↓
EXAM
   ↓
RANK SECTION
   ↓
PERSON
   ↓
BIOGRAPHY
```

Ví dụ:

```text
Exam
├── Đệ nhất giáp
│     ├── Person
│     │    └── Biography
│     └── Person
│          └── Biography
├── Đệ nhị giáp
│     └── ...
└── Đệ tam giáp
      └── ...
```

Một occurrence của `đệ nhất giáp` bên trong biography không được làm thay đổi state.

---

## 11. Person detection

Không nên xác định person chỉ bằng regex tên.

Ví dụ:

```text
Đệ nhất Giáp :
Phạm-công-Bình
Người huyện An-lạc.
```

`Phạm-công-Bình` có confidence cao là tên người vì:

```text
SECTION HEADER
       ↓
NAME
       ↓
BIOGRAPHY
```

Person detection nên dùng context/state.

Evidence có thể gồm:

- Vị trí ngay sau section header.
- Rank metadata.
- Từ khóa chỉ người.
- Hình thức tên.
- Biography phía sau.
- Thứ tự trong section.
- Số lượng người được công bố.

---

## 12. Expected count

Ví dụ:

```text
Đệ nhất giáp, trúng 3 người : (thiếu tên hai người).
```

Nên parse thành:

```json
{
  "section": "Đệ nhất giáp",
  "expected_count": 3,
  "note": "thiếu tên hai người"
}
```

Sau đó kiểm tra:

```text
expected_count = 3
observed_people = 1
missing = 2
```

Không nên ép hệ thống tạo fake alignment cho người không có dữ liệu.

---

## 13. Representation đề xuất

Sau parsing, Nôm và Việt cần cùng schema:

```json
{
  "exam_id": "...",
  "section": "...",
  "rank": "...",
  "name": "...",
  "biography": "...",
  "start_line": 123,
  "end_line": 128
}
```

Có thể mở rộng:

```json
{
  "exam_id": "...",
  "section": "...",
  "rank": "...",
  "name": "...",
  "biography": "...",
  "expected_count": null,
  "source": {
    "file": "...",
    "start_line": 123,
    "end_line": 128
  }
}
```

`start_line/end_line` cần được giữ để:

- Audit.
- Debug parser.
- Debug alignment.
- Trace record về raw data.
- Review thủ công.

---

## 14. Alignment strategy

Không:

```text
Nôm raw ↔ Việt raw
```

Mà:

```text
Nôm
 └── Exam
      └── Person
           └── Biography

Việt
 └── Exam
      └── Person
           └── Biography
```

Alignment theo tầng:

```text
1. Exam alignment
      ↓
2. Section/rank alignment
      ↓
3. Person alignment
      ↓
4. Biography alignment
```

---

## 15. Exam alignment

Ưu tiên các signal:

- năm
- niên hiệu
- vua
- thứ hạng
- số lượng người
- thứ tự

Không nên align person trên toàn corpus ngay từ đầu vì search space lớn và dễ false positive.

---

## 16. Person alignment

Sau khi align exam, chỉ cần matching người trong cùng exam.

### Strong signals

- Tên người.
- Thứ hạng.
- Thứ tự xuất hiện.
- Section.
- Số lượng người.

### Medium signals

- Địa phương.
- Chức quan.
- Địa danh.
- Quan hệ gia đình.
- Sự kiện lịch sử.

### Weak / semantic signals

- Embedding similarity.
- LLM matching.

LLM/embedding nên tập trung vào các trường hợp rule-based không đủ.

---

## 17. Không nên dùng LLM ngay từ đầu

Chiến lược:

```text
Deterministic parsing
        ↓
Rule-based alignment
        ↓
Uncertain cases
        ↓
Embedding
        ↓
LLM / human review
```

Lý do:

- Structure có nhiều marker rõ.
- Rule-based dễ debug.
- Có thể giải thích alignment.
- Giảm chi phí LLM.
- Dễ tạo high-confidence gold data.

---

## 18. Các vấn đề còn tồn đọng

### 18.1. Nôm parser chưa hoàn thiện

Chưa xác định chắc chắn hierarchy:

```text
year
↓
exam
↓
section
↓
person
↓
biography
```

Cần tiếp tục xem context của:

- `第一甲`
- `第二甲`
- `第三甲`
- `狀元`
- `榜眼`
- `探花`
- `第一名`
- `第二名`
- `第三名`

### 18.2. Việt parser chưa hoàn thiện

`Đệ nhất giáp` có thể là section heading hoặc nội dung biography.

### 18.3. Exam boundary chưa xác định chính xác

Không nên dùng một marker duy nhất.

Cần nghiên cứu kết hợp:

```text
year + emperor + niên hiệu + rank section + surrounding text
```

### 18.4. Person boundary chưa xác định chính xác

Đặc biệt với:

- OCR xuống dòng.
- Một section có nhiều người.
- Một line có nhiều thông tin.
- Người bị thiếu tên.
- Biography nhiều dòng.

### 18.5. OCR errors

Cần xử lý các biến thể như:

```text
Đệ nhất / Đệ  nhất
Đệ nhất Giáp / Đệ nhất giáp
thi đỗ / thi dỗ
```

Nhưng normalization không được làm thay đổi nội dung quá mạnh.

### 18.6. Tên người Nôm ↔ Việt chưa có mapping

Cần cơ chế matching tên, đây có thể là signal mạnh nhất của person alignment.

### 18.7. Missing persons

Các ghi chú như:

```text
trúng 3 người
(thiếu tên hai người)
```

phải được biểu diễn rõ ràng, không tạo record giả.

### 18.8. Chưa có alignment confidence

Nên lưu:

```json
{
  "nom_id": "...",
  "vie_id": "...",
  "confidence": 0.96,
  "evidence": {
    "same_exam": true,
    "same_rank": true,
    "name_similarity": 0.94,
    "order_match": true
  }
}
```

### 18.9. Chưa có human review interface

Nên có giao diện để xem Nôm/Việt song song và chọn:

```text
[Match] [Reject] [Uncertain]
```

kèm source line.

---

## 19. Việc cần làm tiếp theo

```text
[1] Inspect thêm Nôm
        ↓
[2] Inspect thêm Việt
        ↓
[3] Thiết kế Nôm parser
        ↓
[4] Thiết kế Việt state-machine parser
        ↓
[5] Chạy parser
        ↓
[6] Kiểm tra output thủ công
        ↓
[7] Exam alignment
        ↓
[8] Person alignment
        ↓
[9] Biography alignment
        ↓
[10] QA + confidence
```

### Ngay bước tiếp theo

Cần lấy context cho:

**Nôm**

- `第一甲`
- `第二甲`
- `第三甲`
- `狀元`
- `榜眼`
- `探花`

**Việt**

- `Đệ nhị giáp`
- `Đệ tam giáp`
- `Trạng-nguyên`
- `Bảng-nhẫn`
- `Thám-hoa`

Khoảng 3–5 context cho mỗi pattern là đủ để bắt đầu thiết kế parser.

---

## 20. Cấu trúc project đề xuất

```text
src/nomviet/
├── normalize.py
├── inspect.py
├── parse_viet.py
├── parse_nom.py
├── align_exam.py
├── align_person.py
├── align_bio.py
├── models.py
├── report.py
└── cli.py
```

Intermediate output:

```text
normalized/
    ↓
structured/
    ↓
aligned/
    ↓
final/
```

Mỗi bước nên độc lập để debug và reproducibility.

---

## 21. Trạng thái hiện tại

| Thành phần                 | Trạng thái      |
| -------------------------- | --------------- |
| Raw data                   | Có              |
| Normalization              | Đã thực hiện    |
| Inspection tool            | Đã có           |
| Nôm structural statistics  | Đã thu được     |
| Việt structural inspection | Đã bắt đầu      |
| Nôm parser                 | Chưa hoàn thiện |
| Việt parser                | Chưa hoàn thiện |
| Exam alignment             | Chưa làm        |
| Person alignment           | Chưa làm        |
| Biography alignment        | Chưa làm        |
| Confidence scoring         | Chưa làm        |
| Human review               | Chưa làm        |
| Final parallel corpus      | Chưa làm        |

---

## 22. Kết luận

Phát hiện quan trọng nhất hiện tại:

> **Không thể dùng một regex đơn giản để xác định section/person boundary.**

Ví dụ `Đệ nhất giáp` có thể là:

```text
SECTION HEADER
```

hoặc:

```text
MENTION INSIDE BIOGRAPHY
```

Do đó parser cần:

1. Structural markers.
2. Context.
3. State machine.
4. Person detection dựa trên state và vị trí.
5. Provenance (`start_line`, `end_line`).
6. Expected-count checking.
7. Confidence score.

Chiến lược tổng thể:

```text
Normalize
    ↓
Inspect
    ↓
Parse structure
    ↓
Exam alignment
    ↓
Person alignment
    ↓
Biography alignment
    ↓
Quality control
    ↓
Parallel corpus
    ↓
Machine Translation
```

**Chưa nên train MT model ở thời điểm hiện tại.** Chất lượng alignment cần được giải quyết trước.

---

## 23. Nhật ký thực hiện gần nhất

### Mục tiêu

Làm cho file Việt cấu trúc có các dòng tiểu sử của cùng một người được gom thành một chunk liên tục, gần với cấu trúc Nôm hơn, để chuẩn bị cho alignment.

### Việc đã làm

1. Kiểm tra lại file đầu vào thô và file output hiện có.
2. Xác định lỗi chính nằm ở `build_viet_structured_text()` trong [`src/nomviet/cluster_people.py`](/D:/workspace/nom_viet_alignment_project/src/nomviet/cluster_people.py).
3. Sửa logic để dòng trống không còn bị dùng làm ranh giới cắt chunk.
4. Thêm bước ghép hậu xử lý để nối các mảnh câu bị OCR tách giữa dòng.
5. Biên dịch kiểm tra cú pháp bằng `python -m py_compile`.
6. Chạy lại lệnh tạo file cấu trúc Việt.
7. Kiểm tra thủ công đúng case `Ngô-Điễn` để xác nhận dòng `Nhiều đời đăng khoa.` đã nằm chung một chunk.

### Đầu ra đã tạo

- File cấu trúc Việt mới: [`data/structured_txt/HVB_005_vie_structured.txt`](/D:/workspace/nom_viet_alignment_project/data/structured_txt/HVB_005_vie_structured.txt)
- Code đã chỉnh: [`src/nomviet/cluster_people.py`](/D:/workspace/nom_viet_alignment_project/src/nomviet/cluster_people.py)

### Kết quả kiểm tra

Case mẫu sau khi dựng lại file:

```text
Ngô-Điễn Người làng Tam-son, hạt Đông-ngan, làm đến Thượng- thư, con ông Miền-thiện, châu ông Thâm, anh ông Dịch. Nhiều đời đăng khoa.
```

### Lệnh đã chạy

- `python -m py_compile src/nomviet/cluster_people.py src/nomviet/cli.py`
- `$env:PYTHONPATH='src'; python -m nomviet.cli structure-vie`

### Ghi chú

- Output hiện tại được ghi đè vào [`data/structured_txt/HVB_005_vie_structured.txt`](/D:/workspace/nom_viet_alignment_project/data/structured_txt/HVB_005_vie_structured.txt).
- Nếu cần, có thể tiếp tục chạy full pipeline từ trạng thái này để tạo các file alignment sạch hơn cho bước dịch máy.
