# pdf2docx — Chuyển PDF/Ảnh thành DOCX chỉnh sửa được

Ứng dụng web chuyển **file PDF hoặc ảnh tài liệu** (đề thi, giáo trình, tài liệu học tập tiếng Việt/tiếng Anh) thành **file Word DOCX có thể chỉnh sửa**, sử dụng **Google Gemini API** để đọc và phân tích bố cục.

## Tính năng

- Nhận **1 file PDF** hoặc **nhiều ảnh** (PNG, JPG, JPEG, WEBP) — mỗi ảnh một trang.
- Hỗ trợ PDF có text sẵn, PDF scan toàn ảnh, và PDF hỗn hợp.
- Giữ lại: tiêu đề, đoạn văn, danh sách, **câu hỏi trắc nghiệm/tự luận**, số thứ tự câu, đáp án A/B/C/D, bảng biểu, hình minh họa, cấu trúc chương mục.
- **Công thức toán được chuyển thành Word Equation** (OMML) — không phải ảnh, không phải LaTeX thô (có fallback an toàn khi không chuyển được).
- Văn bản trong DOCX là **text thật**: sửa, copy, tìm kiếm được.
- Bảng là table thật của Word; hình minh họa được **crop từ trang gốc** theo bounding box và chèn đúng vị trí.
- Hai kiểu trình bày: **giống bản gốc** (giữ ngắt trang) hoặc **gọn gàng liền mạch** (không để trống trang, tiết kiệm giấy in).
- Giao diện web kéo-thả thiết kế cho giáo viên: quy trình 2 bước, tiến trình theo từng trang, lịch sử file đã chuyển, thông báo lỗi tiếng Việt.
- REST API với job bất đồng bộ.

## Kiến trúc pipeline

```
PDF/Ảnh ──> [1] Đọc & render trang (PyMuPDF / Pillow + OpenCV)
        ──> [2] Đánh giá text layer PDF (nếu tốt: gửi kèm làm tham khảo)
        ──> [3] Gemini phân tích bố cục từng trang → JSON có cấu trúc (Pydantic validate, tự sửa JSON tối đa 2 lần)
        ──> [4] Sinh DOCX (python-docx): heading, câu hỏi, bảng, hình crop, Equation (LaTeX → MathML → OMML)
        ──> [5] Lưu outputs/, trả link tải; JSON debug vào outputs/debug/ khi bật DEBUG
```

## Cấu trúc project

```
pdftodocx/
├── main.py                  # Điểm vào FastAPI
├── app/
│   ├── config.py            # Cấu hình từ .env (pydantic-settings)
│   ├── api/                 # Routes + schemas REST
│   ├── core/                # Exceptions, logging, bảo mật file
│   ├── models/              # Pydantic models (DocumentResult, blocks...)
│   ├── services/            # PDF, ảnh, Gemini, job, điều phối pipeline
│   ├── docx/                # Builder DOCX, math converter, crop hình, styles
│   ├── prompts/             # Prompt cho Gemini
│   ├── templates/           # Giao diện web (Jinja2)
│   └── static/              # CSS + JS thuần
├── tests/                   # pytest (mock Gemini, không gọi API thật)
├── uploads/ outputs/ temp/  # Thư mục dữ liệu runtime
├── run.bat                  # Nháy đúp để chạy trên Windows (cho thầy cô)
├── .env.example
├── requirements.txt
├── Dockerfile / docker-compose.yml
└── README.md
```

## Dành cho thầy cô: chạy nhanh trên Windows

1. Cài Python (một lần duy nhất): <https://www.python.org/downloads/> — khi cài nhớ tick **"Add Python to PATH"**.
2. **Nháy đúp file `run.bat`** trong thư mục này:
   - Lần đầu chạy sẽ tự cài thư viện (đợi vài phút) và mở file `.env` để điền khóa Gemini (lấy miễn phí tại <https://aistudio.google.com/apikey>).
   - Từ lần sau: nháy đúp là trình duyệt tự mở trang chuyển đổi.
3. Kéo thả đề PDF/ảnh vào, chọn kiểu trình bày, bấm **"Chuyển sang Word"** và tải file về.

## Cài đặt

### 1. Cài Python

Cần **Python 3.11 trở lên** (khuyến nghị 3.12): tải tại <https://www.python.org/downloads/>, khi cài nhớ tick **"Add Python to PATH"**.

### 2. Tải mã nguồn và tạo virtual environment (Windows)

```powershell
git clone https://github.com/qtungnui07/pdftodocx.git
cd pdftodocx
python -m venv .venv
.venv\Scripts\activate
```

### 3. Cài requirements

```powershell
pip install -r requirements.txt
```

### 4. Tạo Gemini API key

1. Vào <https://aistudio.google.com/apikey>.
2. Đăng nhập Google, bấm **Create API key**.
3. Copy key (dạng `AIza...`).

### 5. Cấu hình `.env`

```powershell
copy .env.example .env
```

Mở `.env` và điền key:

```
GEMINI_API_KEY=AIza...key-cua-ban
GEMINI_MODEL=gemini-2.5-flash
```

Nếu model không được tài khoản hỗ trợ, ứng dụng sẽ báo lỗi rõ ràng — chỉ cần đổi `GEMINI_MODEL` (ví dụ `gemini-2.5-flash-lite`).

## Chạy ứng dụng

```powershell
uvicorn main:app --reload
```

Mở trình duyệt: **<http://127.0.0.1:8000>**

Kéo thả file, chọn tùy chọn, bấm **"Chuyển sang DOCX"**, theo dõi tiến trình và tải file kết quả.

## Dùng API bằng curl

```bash
# 1. Tạo job chuyển đổi
curl -X POST http://127.0.0.1:8000/api/convert \
  -F "files=@de_thi.pdf" \
  -F "keep_page_breaks=true" -F "preserve_images=true"
# → {"job_id": "abc123...", "status": "queued"}

# 2. Kiểm tra trạng thái
curl http://127.0.0.1:8000/api/jobs/abc123
# → {"status": "processing", "progress": 45, "current_step": "Đang phân tích trang 2/4", ...}

# 3. Tải kết quả khi completed
curl -o ket_qua.docx http://127.0.0.1:8000/api/jobs/abc123/download

# Kiểm tra server
curl http://127.0.0.1:8000/health
```

## Chạy bằng Docker

```bash
cp .env.example .env   # điền GEMINI_API_KEY
docker compose up --build
```

Server chạy tại `http://localhost:8000`, thư mục `uploads/` và `outputs/` được mount ra ngoài.

## Chạy test

```powershell
pytest -v
```

Toàn bộ test **mock Gemini API** — không gọi API thật, không cần API key.

## Cấu hình chuyển công thức sang Word Equation

Pipeline: LaTeX → MathML (`latex2mathml`) → OMML. Bước MathML → OMML theo thứ tự ưu tiên:

1. **File `MML2OMML.XSL` của Microsoft Office** — nếu bạn có Office, đặt đường dẫn trong `.env`:
   ```
   MML2OMML_XSL_PATH=C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL
   ```
   (để trống thì ứng dụng tự tìm trong các thư mục Office thông dụng; file này **không** được nhúng vào repo vì là tài sản độc quyền của Microsoft).
2. **Package thuần Python `mathml2omml`** — mặc định, không cần Office.
3. **Fallback**: nếu cả hai thất bại với một công thức, công thức được ghi dưới dạng LaTeX (font riêng, in nghiêng) kèm cảnh báo trong log — quá trình chuyển đổi vẫn hoàn thành.

## Giới hạn hiện tại

- Job lưu **trong bộ nhớ** (mất khi restart server); thiết kế đã tách interface để thay bằng Redis/Celery.
- Tối đa 50 MB và 100 trang mỗi lần (đổi trong `.env`).
- Bố cục 2 cột phức tạp, chữ viết tay, ảnh quá mờ có thể nhận dạng kém.
- Vị trí hình minh họa phụ thuộc bounding box Gemini trả về, có thể lệch nhẹ.
- Công thức quá phức tạp (hệ nhiều tầng, ký hiệu hiếm) có thể rơi về fallback LaTeX.

## Lưu ý quan trọng

- **Độ chính xác OCR không tuyệt đối** — luôn rà soát lại DOCX với tài liệu quan trọng. Phần Gemini không đọc được sẽ ghi `[KHÔNG ĐỌC ĐƯỢC]`.
- **Không dùng cho tài liệu mật**: nội dung trang được gửi đến Google Gemini API để phân tích.
- API key chỉ nằm trong `.env` (đã gitignore) — không commit key vào repo.
