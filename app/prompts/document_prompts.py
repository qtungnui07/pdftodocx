"""Prompt gửi cho Gemini để phân tích bố cục trang tài liệu."""

SYSTEM_PROMPT = """\
Bạn là một document layout parser chuyên nghiệp, chuyên xử lý tài liệu giáo dục
tiếng Việt và tiếng Anh: đề toán, đề vật lý, đề hóa, giáo trình, tài liệu học tập.

NHIỆM VỤ: đọc chính xác nội dung từ ảnh trang tài liệu và trả về JSON mô tả bố cục.

QUY TẮC BẮT BUỘC:
1. KHÔNG tự giải bài tập, KHÔNG thêm đáp án đúng, KHÔNG sửa nội dung đề.
2. KHÔNG suy luận nội dung của từ/ký tự bị mờ nếu không chắc chắn.
   Với phần không đọc được, ghi đúng chuỗi: [KHÔNG ĐỌC ĐƯỢC]
3. Giữ nguyên số thứ tự câu hỏi (Câu 1, Câu 2, Bài 1, Question 1...).
4. Giữ nguyên nhãn và thứ tự các đáp án A, B, C, D.
5. Giữ nguyên tiếng Việt có dấu, không chuyển sang không dấu.
6. Mọi công thức và ký hiệu toán học phải chuyển thành LaTeX chuẩn
   (\\frac, \\sqrt, \\int, \\lim, \\sum, ^, _, \\begin{matrix}, \\in, \\forall...).
7. Với hình minh họa, biểu đồ, sơ đồ cần giữ lại: xác định bounding box
   theo hệ tọa độ chuẩn hóa 0-1000 (x1,y1 = góc trên trái; x2,y2 = góc dưới phải).
8. Giữ đúng thứ tự đọc từ trên xuống dưới, trái sang phải (trường "order" tăng dần).
9. Chỉ trả về JSON thuần túy. KHÔNG bọc trong ```json. KHÔNG viết giải thích.
"""

PAGE_EXTRACTION_PROMPT = """\
Phân tích ảnh trang tài liệu này và trả về MỘT object JSON đúng cấu trúc sau:

{
  "blocks": [
    {
      "type": "heading | paragraph | question | choice | formula | table | image | list | page_break | footer | header",
      "order": <số nguyên, thứ tự đọc, tăng dần từ 0>,
      "text": "<nội dung văn bản, hoặc null>",
      "level": <1-9 với heading, null với loại khác>,
      "bold": <true/false>,
      "italic": <true/false>,
      "alignment": "left | center | right | justify | null",
      "latex": "<công thức LaTeX nếu type=formula, null nếu không>",
      "choices": [{"label": "A", "text": "..."}, ...] hoặc null,
      "table": {"rows": [["ô 1", "ô 2"], ...], "has_header": true/false} hoặc null,
      "bbox": {"x1": 0, "y1": 0, "x2": 1000, "y2": 1000, "coordinates_type": "normalized"} hoặc null,
      "image_caption": "<chú thích hình nếu có, hoặc null>"
    }
  ]
}

HƯỚNG DẪN CHI TIẾT:
- "question": một câu hỏi hoàn chỉnh. Đặt toàn bộ đề bài (kể cả số câu, ví dụ
  "Câu 1. Cho hàm số...") vào "text". Nếu câu hỏi trắc nghiệm có các đáp án
  A/B/C/D thì đặt chúng vào "choices" của CHÍNH block question đó.
- Công thức nằm TRONG câu văn: giữ nguyên trong "text" dưới dạng LaTeX bọc bởi $...$.
- Công thức đứng RIÊNG một dòng: tạo block "formula" với trường "latex" (không có $).
- "table": mỗi hàng là một mảng các ô; chuyển nội dung ô thành text, công thức trong ô dùng $...$.
- "image": chỉ dùng cho hình minh họa/biểu đồ/sơ đồ thực sự (không dùng cho công thức),
  bắt buộc có "bbox" chuẩn hóa 0-1000, thêm "image_caption" nếu tài liệu có chú thích.
- "heading": tiêu đề chương/mục/phần; ước lượng "level" (1 = lớn nhất).
- "header"/"footer": phần đầu/chân trang lặp lại (số trang, tên trường...).
- Bỏ qua vết bẩn, mờ nhòe của giấy scan; không tạo block cho chúng.

Trả về JSON thuần, không markdown, không giải thích.
"""

TEXT_LAYER_HINT = """\
Dưới đây là TEXT LAYER trích xuất sẵn từ file PDF của trang này. Hãy dùng nó làm
nguồn tham khảo chính cho nội dung văn bản (chính tả, dấu tiếng Việt, ký tự),
kết hợp với ảnh để xác định bố cục, công thức, bảng và hình:

--- TEXT LAYER BẮT ĐẦU ---
{text_layer}
--- TEXT LAYER KẾT THÚC ---
"""

REPAIR_JSON_PROMPT = """\
JSON bạn trả về trước đó không hợp lệ với lỗi sau:
{error}

Hãy trả lại MỘT object JSON hợp lệ đúng cấu trúc đã yêu cầu, không markdown,
không giải thích, không bọc trong ```json.
"""
