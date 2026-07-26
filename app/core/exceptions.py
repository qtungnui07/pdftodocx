"""Các exception nghiệp vụ của ứng dụng.

Mỗi exception mang thông báo tiếng Việt an toàn để hiển thị cho người dùng;
chi tiết kỹ thuật chỉ được ghi vào log.
"""


class AppError(Exception):
    """Lỗi gốc của ứng dụng, message an toàn để hiển thị."""

    user_message = "Đã xảy ra lỗi không xác định."
    retryable = False

    def __init__(self, user_message: str | None = None, *, detail: str | None = None):
        self.detail = detail
        if user_message:
            self.user_message = user_message
        super().__init__(self.user_message)


class InvalidFileError(AppError):
    """File đầu vào không hợp lệ (định dạng, dung lượng, rỗng, hỏng...)."""

    user_message = "File tải lên không hợp lệ."
    retryable = False


class FileTooLargeError(InvalidFileError):
    user_message = "File vượt quá dung lượng cho phép."


class TooManyPagesError(InvalidFileError):
    user_message = "Tài liệu có quá nhiều trang."


class EncryptedPdfError(InvalidFileError):
    user_message = "File PDF được mã hóa/đặt mật khẩu, không thể xử lý."


class CorruptPdfError(InvalidFileError):
    user_message = "File PDF bị lỗi hoặc không đọc được."


class GeminiError(AppError):
    """Lỗi khi gọi Gemini API."""

    user_message = "Lỗi khi gọi Gemini API. Vui lòng thử lại sau."
    retryable = True


class GeminiAuthError(GeminiError):
    user_message = "API key Gemini không hợp lệ. Vui lòng kiểm tra cấu hình GEMINI_API_KEY."
    retryable = False


class GeminiModelError(GeminiError):
    user_message = (
        "Model Gemini không tồn tại hoặc tài khoản không được hỗ trợ. "
        "Hãy đổi GEMINI_MODEL trong file .env."
    )
    retryable = False


class GeminiRateLimitError(GeminiError):
    user_message = "Gemini API đang bị giới hạn tốc độ. Vui lòng thử lại sau ít phút."
    retryable = True


class GeminiResponseError(GeminiError):
    user_message = "Gemini trả về dữ liệu không hợp lệ sau nhiều lần thử."
    retryable = False


class JobNotFoundError(AppError):
    user_message = "Không tìm thấy công việc với mã đã cung cấp."
    retryable = False
