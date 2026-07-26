Bạn là Senior Python Engineer + AI Document Processing Engineer.

Hãy xây dựng hoàn chỉnh từ A-Z một project Python tên `pdf2docx`, có khả năng:

1. Nhận file PDF.
2. Nhận ảnh đề bài hoặc tài liệu: PNG, JPG, JPEG, WEBP.
3. Đọc nội dung bằng Google Gemini API.
4. Nhận diện và giữ lại:
   - Văn bản tiếng Việt và tiếng Anh.
   - Tiêu đề, đoạn văn, danh sách.
   - Câu hỏi trắc nghiệm.
   - Câu hỏi tự luận.
   - Công thức toán học.
   - Ký hiệu toán học.
   - Bảng biểu.
   - Hình minh họa.
   - Số thứ tự câu hỏi.
   - Các đáp án A, B, C, D.
   - Cấu trúc chương, mục, phần.
5. Xuất kết quả thành file DOCX có thể chỉnh sửa bằng Microsoft Word.
6. Cố gắng giữ bố cục gần giống tài liệu gốc.
7. Không chỉ chèn toàn bộ trang PDF dưới dạng ảnh vào Word.
8. Nội dung văn bản phải là text thật có thể sửa, copy và tìm kiếm.
9. Công thức toán phải được chuyển thành Equation của Word nếu có thể, không chỉ chèn dưới dạng ảnh hoặc LaTeX thô.

Project hiện tại gần như trống, chỉ có file `main.py`. Hãy tự tạo đầy đủ cấu trúc thư mục, source code, file cấu hình, tài liệu hướng dẫn và các file cần thiết.

==================================================
I. YÊU CẦU CÔNG NGHỆ
==================================================

Sử dụng:

- Python 3.11 trở lên.
- Google Gemini API thông qua package chính thức `google-genai`.
- PyMuPDF để đọc PDF và render PDF thành ảnh.
- Pillow để xử lý ảnh.
- OpenCV nếu cần tiền xử lý ảnh.
- python-docx để tạo DOCX.
- lxml để thao tác XML/OMML cho công thức Word.
- FastAPI để cung cấp API.
- Uvicorn để chạy server.
- Jinja2 cho giao diện web đơn giản.
- python-multipart để upload file.
- pydantic-settings hoặc python-dotenv để đọc biến môi trường.
- pytest để viết test.
- Log bằng module logging chuẩn của Python.

Không sử dụng package cũ `google-generativeai`.
Phải dùng package `google-genai`.

==================================================
II. CHỨC NĂNG ĐẦU VÀO
==================================================

Ứng dụng phải nhận:

- Một file PDF.
- Một ảnh PNG/JPG/JPEG/WEBP.
- Nhiều ảnh cùng lúc, mỗi ảnh tương ứng một trang.
- PDF có text sẵn.
- PDF scan toàn bộ bằng ảnh.
- PDF kết hợp cả text và ảnh.

Giới hạn mặc định:

- Dung lượng tối đa 50 MB.
- Tối đa 100 trang.
- Có thể thay đổi trong file `.env`.

Phải kiểm tra:

- Định dạng file.
- MIME type.
- Dung lượng.
- Số trang.
- File rỗng.
- File PDF lỗi hoặc bị mã hóa.

Tên file đầu ra cần an toàn, tránh path traversal.

==================================================
III. PIPELINE XỬ LÝ
==================================================

Thiết kế pipeline như sau:

Bước 1: Đọc tài liệu
- Với PDF:
  - Kiểm tra xem từng trang có text layer hay không.
  - Trích xuất text gốc bằng PyMuPDF nếu chất lượng tốt.
  - Render từng trang thành PNG độ phân giải khoảng 200–300 DPI.
- Với ảnh:
  - Chuẩn hóa ảnh.
  - Tự xoay đúng chiều nếu có thể.
  - Tăng độ tương phản nhẹ.
  - Loại bỏ nhiễu vừa phải.
  - Không làm mất ký hiệu toán học.

Bước 2: Phân tích trang bằng Gemini
- Gửi ảnh trang cho Gemini.
- Yêu cầu Gemini phân tích bố cục và trả về JSON có cấu trúc.
- Không để Gemini trả về Markdown tự do.
- Phải yêu cầu response MIME type là JSON nếu SDK hỗ trợ.
- Dùng schema Pydantic rõ ràng để kiểm tra dữ liệu đầu ra.
- Nếu JSON không hợp lệ, thử sửa hoặc gọi lại tối đa 2 lần.

Bước 3: Chuẩn hóa dữ liệu
- Chuẩn hóa từng trang thành danh sách block.
- Giữ đúng thứ tự đọc.
- Các block hỗ trợ:
  - heading
  - paragraph
  - question
  - choice
  - formula
  - table
  - image
  - list
  - page_break
  - footer
  - header

Bước 4: Sinh DOCX
- Tạo text thật bằng python-docx.
- Heading phải dùng Word heading styles.
- Câu hỏi phải giữ số câu.
- Đáp án A/B/C/D phải xuống dòng đúng.
- Table phải tạo thành table thật trong Word.
- Hình minh họa phải được crop từ ảnh trang gốc và chèn vào DOCX.
- Công thức phải chuyển LaTeX sang OMML hoặc MathML rồi chèn thành Equation của Word.
- Nếu công thức không thể chuyển thành Equation:
  - Ghi công thức LaTeX có định dạng rõ ràng.
  - Log cảnh báo.
  - Không làm hỏng cả quá trình.
- Mỗi trang có thể thêm page break tùy cấu hình.
- Cố gắng giữ căn lề, in đậm, in nghiêng và căn giữa.

Bước 5: Lưu kết quả
- Lưu file DOCX vào thư mục `outputs/`.
- Trả về đường dẫn tải file.
- Lưu file JSON trung gian vào `outputs/debug/` khi bật DEBUG.
- Xóa file tạm sau khi xử lý.

==================================================
IV. JSON SCHEMA
==================================================

Thiết kế Pydantic models gần giống cấu trúc sau, nhưng có thể điều chỉnh cho hợp lý:

DocumentResult:
- title: str | None
- language: str
- pages: list[PageResult]
- warnings: list[str]

PageResult:
- page_number: int
- width: float | None
- height: float | None
- blocks: list[DocumentBlock]

DocumentBlock:
- id: str
- type: enum
- order: int
- text: str | None
- level: int | None
- bold: bool
- italic: bool
- alignment: left | center | right | justify | None
- latex: str | None
- choices: list[Choice] | None
- table: TableData | None
- bbox: BoundingBox | None
- image_caption: str | None

Choice:
- label: str
- text: str

TableData:
- rows: list[list[str]]
- has_header: bool

BoundingBox:
- x1: float
- y1: float
- x2: float
- y2: float
- coordinates_type: normalized hoặc pixel

Phải đảm bảo schema hỗ trợ đề toán như:

Câu 1. Cho hàm số...
A. ...
B. ...
C. ...
D. ...

và công thức như:

∫₀¹ x² dx
lim x→0
ma trận
phân số
căn bậc hai
hệ phương trình
ký hiệu tập hợp
ký hiệu logic

==================================================
V. PROMPT CHO GEMINI
==================================================

Tạo riêng module chứa system prompt và page extraction prompt.

Prompt phải yêu cầu Gemini:

- Đóng vai trò document layout parser.
- Đọc chính xác nội dung từ ảnh.
- Không tự giải bài.
- Không thêm đáp án.
- Không sửa nội dung đề.
- Không tự suy luận từ bị mờ nếu không chắc chắn.
- Với phần không đọc được, ghi `[KHÔNG ĐỌC ĐƯỢC]`.
- Giữ nguyên số thứ tự câu.
- Giữ nguyên đáp án A/B/C/D.
- Chuyển công thức thành LaTeX.
- Xác định bounding box của hình ảnh, biểu đồ hoặc sơ đồ cần crop.
- Trả JSON đúng schema.
- Không bọc JSON trong dấu ```json.
- Không viết giải thích ngoài JSON.

Thiết kế prompt tối ưu cho:
- Đề toán.
- Đề vật lý.
- Đề hóa.
- Tài liệu học tập.
- Giáo trình.
- Văn bản tiếng Việt có dấu.

==================================================
VI. CHUYỂN CÔNG THỨC SANG WORD EQUATION
==================================================

Đây là phần quan trọng.

Hãy triển khai module:

`app/docx/math_converter.py`

Nhiệm vụ:

- Nhận chuỗi LaTeX.
- Chuyển LaTeX sang MathML hoặc định dạng trung gian.
- Chuyển MathML sang OMML bằng XSLT phù hợp.
- Chèn OMML vào paragraph của python-docx.
- Có fallback an toàn khi chuyển thất bại.
- Viết test cho:
  - phân số
  - căn
  - tích phân
  - giới hạn
  - tổng sigma
  - chỉ số trên/dưới
  - ma trận đơn giản

Nếu cần XSLT `MML2OMML.XSL`, hãy:
- Cho phép người dùng cấu hình đường dẫn trong `.env`.
- Tìm file trong thư mục cài đặt Microsoft Office trên Windows.
- Nếu không tìm thấy, dùng fallback.
- Không được copy hoặc nhúng trái phép file độc quyền vào repo.

Có thể triển khai lớp:

`MathToWordConverter`

với phương thức:

- `latex_to_omml(latex: str)`
- `append_equation(paragraph, latex: str)`
- `is_available()`

==================================================
VII. GIAO DIỆN WEB
==================================================

Tạo giao diện web đơn giản tại `/`:

- Tiêu đề: “PDF/Image to Editable DOCX”
- Khu vực kéo thả file.
- Chọn PDF hoặc nhiều ảnh.
- Chọn model Gemini.
- Checkbox:
  - Giữ ngắt trang.
  - Chèn hình minh họa.
  - Xuất JSON debug.
  - Ưu tiên text layer của PDF.
- Nút “Chuyển sang DOCX”.
- Hiển thị tiến trình:
  - Uploading
  - Rendering pages
  - Analyzing page x/y
  - Building DOCX
  - Done
- Khi xong có nút tải DOCX.
- Hiển thị lỗi rõ ràng bằng tiếng Việt.

Không cần frontend framework phức tạp.
Sử dụng HTML, CSS, JavaScript thuần và Jinja2.
Giao diện responsive, tối giản, dễ dùng.

==================================================
VIII. API
==================================================

Tạo các endpoint:

1. `GET /`
- Trả giao diện web.

2. `POST /api/convert`
- Upload một PDF hoặc nhiều ảnh.
- Tạo job xử lý.
- Trả:
  {
    "job_id": "...",
    "status": "queued"
  }

3. `GET /api/jobs/{job_id}`
- Trả trạng thái:
  {
    "job_id": "...",
    "status": "queued|processing|completed|failed",
    "progress": 0-100,
    "current_step": "...",
    "download_url": "...",
    "error": null
  }

4. `GET /api/jobs/{job_id}/download`
- Tải DOCX.

5. `GET /health`
- Trả trạng thái server.

Có thể dùng BackgroundTasks hoặc asyncio queue cho bản đầu tiên.
Thiết kế interface để sau này dễ thay bằng Redis/Celery.

==================================================
IX. CẤU TRÚC PROJECT
==================================================

Hãy tạo cấu trúc rõ ràng tương tự:

pdf2docx/
├── main.py
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py
│   │   └── schemas.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── exceptions.py
│   │   ├── logging_config.py
│   │   └── security.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── document.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── document_service.py
│   │   ├── gemini_service.py
│   │   ├── pdf_service.py
│   │   ├── image_service.py
│   │   └── job_service.py
│   ├── docx/
│   │   ├── __init__.py
│   │   ├── builder.py
│   │   ├── math_converter.py
│   │   ├── image_cropper.py
│   │   └── styles.py
│   ├── prompts/
│   │   ├── __init__.py
│   │   └── document_prompts.py
│   ├── templates/
│   │   └── index.html
│   └── static/
│       ├── style.css
│       └── app.js
├── tests/
│   ├── test_models.py
│   ├── test_pdf_service.py
│   ├── test_docx_builder.py
│   └── test_math_converter.py
├── uploads/
│   └── .gitkeep
├── outputs/
│   └── .gitkeep
├── temp/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── Dockerfile
└── docker-compose.yml

Có thể thay đổi cấu trúc nếu có lý do kỹ thuật tốt, nhưng phải giữ code rõ ràng và module hóa.

==================================================
X. BIẾN MÔI TRƯỜNG
==================================================

Tạo `.env.example`:

GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
MAX_FILE_SIZE_MB=50
MAX_PAGES=100
PDF_RENDER_DPI=220
UPLOAD_DIR=uploads
OUTPUT_DIR=outputs
TEMP_DIR=temp
DEBUG=true
KEEP_PAGE_BREAKS=true
PRESERVE_IMAGES=true
USE_PDF_TEXT_LAYER=true
MML2OMML_XSL_PATH=
JOB_RETENTION_HOURS=24

Không ghi API key trực tiếp trong source code.

Nếu Gemini model không tồn tại hoặc không được tài khoản hỗ trợ:
- Trả lỗi rõ ràng.
- Cho phép thay model bằng `.env`.

==================================================
XI. XỬ LÝ PDF TEXT LAYER
==================================================

Tối ưu token và chi phí:

- Nếu PDF có text layer tốt:
  - Trích xuất text bằng PyMuPDF.
  - Vẫn dùng ảnh trang để Gemini phân tích bố cục.
  - Gửi cả ảnh và text trích xuất cho Gemini.
  - Yêu cầu Gemini dùng text layer như nguồn tham khảo.
- Nếu text layer bị lỗi font hoặc ký tự:
  - Bỏ qua text layer.
  - Dùng vision OCR.
- Viết hàm đánh giá chất lượng text layer dựa trên:
  - độ dài text
  - tỷ lệ ký tự đọc được
  - tỷ lệ ký tự replacement
  - số lượng từ

==================================================
XII. XỬ LÝ HÌNH ẢNH VÀ BOUNDING BOX
==================================================

Gemini có thể trả bounding box theo hệ tọa độ chuẩn hóa từ 0 đến 1000.

Phải viết hàm:
- Chuyển bounding box chuẩn hóa sang pixel.
- Validate tọa độ.
- Crop đúng vùng.
- Thêm padding nhỏ.
- Không crop ra ngoài ảnh.
- Lưu hình crop tạm.
- Chèn hình crop vào đúng vị trí tương ứng trong Word.

Không chèn lại toàn bộ ảnh trang nếu chỉ cần một hình nhỏ.

==================================================
XIII. DOCX STYLE
==================================================

Thiết lập Word document:

- Khổ giấy A4.
- Lề:
  - Trái 2 cm.
  - Phải 2 cm.
  - Trên 2 cm.
  - Dưới 2 cm.
- Font mặc định: Times New Roman.
- Cỡ chữ mặc định: 13.
- Line spacing: 1.15.
- Paragraph spacing hợp lý.
- Heading rõ ràng.
- Bảng có đường viền.
- Hình căn giữa.
- Caption hình nếu tài liệu có.
- Công thức căn giữa nếu là block formula.
- Công thức inline thì nằm trong đoạn văn nếu xác định được.

Phải hỗ trợ Unicode tiếng Việt đầy đủ.

==================================================
XIV. ĐỘ BỀN VÀ XỬ LÝ LỖI
==================================================

Phải xử lý:

- Gemini timeout.
- Gemini rate limit.
- API key sai.
- JSON không hợp lệ.
- PDF hỏng.
- PDF quá nhiều trang.
- Không đọc được ảnh.
- Công thức lỗi.
- Table có số cột không đồng đều.
- Bounding box sai.
- Người dùng đóng trình duyệt khi job vẫn đang chạy.

Thêm retry với exponential backoff:
- Tối đa 3 lần.
- Không retry lỗi API key sai.
- Không retry lỗi file đầu vào.

Mọi lỗi phải:
- Được log.
- Không lộ API key.
- Không lộ stack trace trên giao diện production.
- Trả thông báo dễ hiểu bằng tiếng Việt.

==================================================
XV. BẢO MẬT
==================================================

- Không cho phép path traversal.
- Không tin tưởng tên file upload.
- Sinh UUID cho file.
- Chỉ cho phép các extension hỗ trợ.
- Kiểm tra MIME type.
- Không chạy nội dung từ file upload.
- Không expose thư mục upload trực tiếp.
- Xóa file tạm sau xử lý.
- Không log API key.
- Có CORS cấu hình rõ ràng, không dùng `*` tùy tiện trong production.

==================================================
XVI. TEST
==================================================

Viết unit test cho:

1. Validate file.
2. PDF có text layer.
3. PDF scan.
4. Chuyển normalized bbox sang pixel.
5. Crop ảnh.
6. Parse Gemini JSON.
7. DOCX chứa:
   - paragraph
   - heading
   - câu hỏi
   - đáp án
   - table
   - image
8. Công thức fallback.
9. Tạo file DOCX hợp lệ.
10. Job status.

Mock Gemini API trong test.
Không gọi API thật khi chạy pytest.

Chạy được:

pytest -v

==================================================
XVII. README
==================================================

README bằng tiếng Việt, có:

- Giới thiệu.
- Tính năng.
- Kiến trúc pipeline.
- Cấu trúc project.
- Cách cài Python.
- Cách tạo virtual environment trên Windows.
- Cách cài requirements.
- Cách tạo Gemini API key.
- Cách cấu hình `.env`.
- Cách chạy:
  `uvicorn main:app --reload`
- Cách mở:
  `http://127.0.0.1:8000`
- Cách dùng API bằng curl.
- Cách chạy Docker.
- Cách chạy test.
- Giới hạn hiện tại.
- Lưu ý về độ chính xác OCR.
- Lưu ý không nên dùng tài liệu mật vì dữ liệu được gửi đến Gemini API.
- Hướng dẫn cấu hình chuyển công thức sang Word Equation.

==================================================
XVIII. DOCKER
==================================================

Tạo Dockerfile và docker-compose.yml.

Docker phải:
- Chạy FastAPI.
- Mount uploads và outputs.
- Đọc `.env`.
- Có healthcheck.
- Không chạy bằng root nếu có thể.
- Dùng image Python slim.
- Cài các system packages tối thiểu.

==================================================
XIX. CÁCH LÀM VIỆC
==================================================

Không chỉ giải thích hoặc đưa code mẫu rời rạc.

Hãy thực hiện trực tiếp trong repository:

1. Kiểm tra toàn bộ file hiện có.
2. Lập kế hoạch ngắn gọn.
3. Tạo đầy đủ cấu trúc thư mục.
4. Viết toàn bộ source code.
5. Cài hoặc cập nhật requirements.
6. Tạo `.env.example`.
7. Tạo giao diện web.
8. Tạo test.
9. Chạy kiểm tra syntax.
10. Chạy pytest.
11. Sửa mọi lỗi phát hiện được.
12. Chạy thử server hoặc ít nhất import app thành công.
13. Báo cáo cuối cùng:
    - Đã tạo file nào.
    - Cách cài.
    - Cách chạy.
    - Tính năng nào đã hoàn thành.
    - Hạn chế còn lại.

Không được:
- Để hàm chỉ có `pass`.
- Để TODO cho chức năng cốt lõi.
- Viết pseudo-code thay cho implementation.
- Hard-code API key.
- Giả vờ test đã chạy nếu chưa chạy.
- Xóa file người dùng mà không cần thiết.
- Ghi đè code hiện tại mà không kiểm tra.

Nếu một chức năng khó hoàn thiện 100%, hãy:
- Làm phiên bản hoạt động được tốt nhất.
- Có fallback.
- Ghi rõ hạn chế trong README.
- Không bỏ dở toàn bộ project.

==================================================
XX. TIÊU CHÍ HOÀN THÀNH
==================================================

Project được xem là hoàn thành khi:

- Chạy được `uvicorn main:app --reload`.
- Mở được giao diện web.
- Upload được PDF hoặc ảnh.
- Gemini phân tích được từng trang.
- Có trạng thái tiến trình.
- Tạo được DOCX.
- Text trong DOCX chỉnh sửa được.
- Câu hỏi và đáp án giữ đúng thứ tự.
- Table là table thật.
- Hình được crop và chèn lại.
- Công thức có Word Equation hoặc fallback hợp lý.
- Có README.
- Có `.env.example`.
- Có test.
- Không có lỗi import.
- Không có API key trong source code.

Bắt đầu bằng việc xem repository hiện tại, sau đó triển khai trực tiếp toàn bộ project.