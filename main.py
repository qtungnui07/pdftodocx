import re
import json
ocr_text = """
Câu 1. Ứng dụng nào sau đây là minh chứng rõ ràng nhất cho việc sử dụng AI trong lĩnh vực y tế?

A. Dự đoán nhu cầu sử dụng thuốc trong bệnh viện.

B. Hỗ trợ bác sĩ chẩn đoán hình ảnh như X-quang và MRI.

C. Gợi ý phim dựa trên sở thích người dùng.

D. Tự động hoá sắp xếp lịch làm việc cho bác sĩ.

Câu 2: Người làm nghề quản trị và bảo trì hệ thống cần có kiến thức và kỹ năng nào sau đây?

A. Kỹ năng dựng video, xử lý hình ảnh và âm thanh

B. Kỹ năng thuyết trình, tổ chức sự kiện và tiếp thị sản phẩm

C. Kiến thức về phần mềm thiết kế đồ họa

D. Hiểu biết về hệ điều hành, phần cứng, phần mềm và kỹ năng xử lý sự cố hệ thống

Câu 3. Công việc nào sau đây thuộc nhóm công việc liên quan đến phần mềm của người làm nghề sửa chữa, bảo trì máy tính?

A. Thay thế màn hình bị hỏng.

B. Nâng cấp ổ cứng hoặc RAM.

C. Cài đặt, cập nhật driver thiết bị ngoại vi.

D. Hướng dẫn người dùng sử dụng máy tính.

Câu 4. Hệ thống AI trong các ứng dụng thương mại điện tử như Amazon đề xuất sản phẩm dựa trên lịch sử mua hàng và tìm kiếm của người dùng. Ví dụ trên thể hiện rõ nhất đặc trưng nào của AI?

A. Khả năng nhận thức được môi trường xung quanh.

B. Khả năng học.

C. Khả năng hiểu ngôn ngữ.

D. Khả năng giải quyết vấn đề.

Câu 5. Thiết bị nào có chức năng chuyển tiếp dữ liệu giữa các mạng khác nhau?

A. Router. B. Modem

C. Switch. D. Access point.

Câu 6. Một máy in mạng đã được chia sẻ thành công từ một máy tính hệ điều hành Windows 10. Tuy nhiên, một số người dùng trên mạng phàn nàn rằng đôi khi họ không thể in được và máy in hiển thị trạng thái “Offline”. Nguyên nhân nào sau đây có khả năng gây ra vấn đề trên?

A. Các máy trạm chưa cài đặt đúng driver máy in.

B. Máy tính chủ có thể bị tắt, khởi động lại hoặc gặp sự cố về mạng.

C. Máy in đã hết mực hoặc giấy.

D. Giao thức TCP/IP trên các máy trạm bị cấu hình sai.

Câu 7. Đoạn lệnh HTML nào sau đây là đúng để hiển thị kết quả sau trên trình duyệt?

Hợp kim titan cứng nhất thế giới tạo bằng công nghệ in 3D.A. Hợp kim <em> titan </em> cứng nhất thế giới tạo bằng <strong> công nghệ in 3D </strong>.B. Hợp kim <em> titan </em> cứng nhất thế giới tạo bằng <h1> công nghệ in 3D <h1>.C. Hợp kim <p> <em> titan </em <p> cứng nhất thế giới tạo bằng <b> công nghệ in 3D <b>.D. Hợp kim <i> titan </i> cứng nhất thế giới tạo bằng <p> công nghệ in 3D </p>
"""

def parse_quiz(text):
    questions = []
    current_q = None
    
    # --- BƯỚC MỚI: Xử lý dính dòng trước khi tách ---
    # Tìm những chỗ có dạng: "dấu chấm" hoặc "khoảng trắng" + "A/B/C/D" + "dấu chấm/ngoặc"
    # Ví dụ: "...3D <b>.D. Hợp kim" -> Tách chữ D. ra
    # Regex này tìm: (ký tự bất kỳ hoặc dấu chấm) + (A-D) + (dấu chấm hoặc ngoặc đóng)
    
    # 1. Thay thế các pha "dính chùm" kiểu ".D." hoặc " D." thành xuống dòng "\nD."
    # Pattern: (?<=[\.\s]) nghĩa là "đứng trước nó là dấu chấm hoặc khoảng trắng"
    # [A-D][\.\)] nghĩa là A., B., C., D. hoặc A), B)...
    text = re.sub(r'([\.\s])([A-D][\.\)])', r'\1\n\2', text)
    lines = text.split('\n')
    
    # (Giữ nguyên logic cũ ở dưới)
    q_pattern = re.compile(r'^(Câu\s\d+[:.]|\d+\.)\s*(.*)', re.IGNORECASE)
    opt_pattern = re.compile(r'^([A-D])[\.\)]\s*(.*)', re.IGNORECASE)

    for line in lines:
        line = line.strip()
        if not line: continue

        # 1. Kiểm tra xem có phải bắt đầu câu hỏi mới không
        q_match = q_pattern.match(line)
        if q_match:
            # Nếu đang có câu hỏi cũ thì lưu lại trước khi qua câu mới
            if current_q:
                questions.append(current_q)
            
            # Tạo câu hỏi mới
            current_q = {
                "question_text": q_match.group(2), # Lấy nội dung sau chữ "Câu 1:"
                "options": {},
                "full_string": line # Lưu lại để debug
            }
            continue

        # 2. Nếu không phải câu hỏi, kiểm tra xem có phải đáp án không
        if current_q:
            opt_match = opt_pattern.match(line)
            if opt_match:
                key = opt_match.group(1).upper() # A, B, C...
                val = opt_match.group(2)         # Nội dung đáp án
                current_q["options"][key] = val
            else:
                # Nếu không phải A,B,C,D thì có thể là dòng tiếp theo của câu hỏi dài
                # Cộng dồn vào nội dung câu hỏi
                current_q["question_text"] += " " + line

    if current_q:
        questions.append(current_q)
        
    return questions
result = parse_quiz(ocr_text)

print(json.dumps(result, ensure_ascii=False, indent=2))