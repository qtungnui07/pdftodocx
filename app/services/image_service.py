"""Tiền xử lý ảnh đầu vào: xoay đúng chiều, chuẩn hóa, tăng tương phản, khử nhiễu nhẹ.

Xử lý thận trọng để không làm mất ký hiệu toán học nhỏ (chỉ số, dấu căn, mũ...).
"""

import io
import logging

from PIL import Image, ImageEnhance, ImageOps

logger = logging.getLogger(__name__)

try:  # OpenCV là tùy chọn; thiếu nó ảnh vẫn xử lý được bằng Pillow.
    import cv2
    import numpy as np

    _HAS_CV2 = True
except ImportError:  # pragma: no cover
    _HAS_CV2 = False

MAX_DIMENSION = 3000  # Giới hạn cạnh dài nhất để tránh ảnh quá lớn gửi lên Gemini.


def preprocess_image(data: bytes) -> tuple[bytes, int, int]:
    """Chuẩn hóa ảnh và trả về (PNG bytes, width, height).

    Nếu ảnh không đọc được sẽ ném ``UnidentifiedImageError``/``OSError``
    (caller chuyển thành InvalidFileError).
    """
    with Image.open(io.BytesIO(data)) as img:
        img.load()
        # Tự xoay đúng chiều theo EXIF orientation.
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")

        # Thu nhỏ ảnh quá lớn, giữ tỷ lệ.
        if max(img.size) > MAX_DIMENSION:
            img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.LANCZOS)

        # Tăng tương phản nhẹ — đủ để chữ rõ hơn, không phá ký hiệu mảnh.
        img = ImageEnhance.Contrast(img).enhance(1.15)

        img = _denoise(img)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return buffer.getvalue(), img.width, img.height


def _denoise(img: Image.Image) -> Image.Image:
    """Khử nhiễu vừa phải bằng OpenCV nếu có; giữ nguyên nét mảnh của công thức."""
    if not _HAS_CV2:
        return img
    try:
        arr = np.array(img.convert("RGB"))
        # h nhỏ (5) để khử nhiễu nhẹ, không xóa chi tiết toán học.
        denoised = cv2.fastNlMeansDenoisingColored(arr, None, 5, 5, 7, 15)
        return Image.fromarray(denoised)
    except Exception:  # pragma: no cover - lỗi OpenCV không được làm hỏng pipeline
        logger.warning("Khử nhiễu OpenCV thất bại, dùng ảnh gốc.", exc_info=True)
        return img
