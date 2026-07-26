"""Chuyển bounding box của Gemini sang pixel và crop hình minh họa từ ảnh trang."""

import io
import logging

from PIL import Image

from app.models.document import BoundingBox

logger = logging.getLogger(__name__)

NORMALIZED_SCALE = 1000  # Gemini trả tọa độ chuẩn hóa 0-1000.
DEFAULT_PADDING_PX = 6
MIN_CROP_SIZE_PX = 8  # Vùng nhỏ hơn coi như bbox sai, bỏ qua.


def bbox_to_pixels(
    bbox: BoundingBox, image_width: int, image_height: int
) -> tuple[int, int, int, int] | None:
    """Chuyển BoundingBox sang (left, top, right, bottom) pixel, clamp trong ảnh.

    Trả None nếu bbox không hợp lệ (âm, đảo ngược, quá nhỏ...).
    """
    x1, y1, x2, y2 = bbox.x1, bbox.y1, bbox.x2, bbox.y2

    if bbox.coordinates_type == "normalized":
        # Chấp nhận cả hệ 0-1 lẫn 0-1000.
        scale = 1.0 if max(x1, y1, x2, y2) <= 1.0 else float(NORMALIZED_SCALE)
        x1, x2 = x1 / scale * image_width, x2 / scale * image_width
        y1, y2 = y1 / scale * image_height, y2 / scale * image_height

    # Sửa tọa độ bị đảo.
    left, right = sorted((x1, x2))
    top, bottom = sorted((y1, y2))

    # Vùng quá nhỏ trước khi padding coi như bbox sai.
    if right - left < MIN_CROP_SIZE_PX or bottom - top < MIN_CROP_SIZE_PX:
        return None

    # Thêm padding nhỏ rồi clamp vào trong ảnh.
    left = max(0, int(left) - DEFAULT_PADDING_PX)
    top = max(0, int(top) - DEFAULT_PADDING_PX)
    right = min(image_width, int(right) + DEFAULT_PADDING_PX)
    bottom = min(image_height, int(bottom) + DEFAULT_PADDING_PX)

    if right - left < MIN_CROP_SIZE_PX or bottom - top < MIN_CROP_SIZE_PX:
        return None
    return left, top, right, bottom


def crop_region(page_image_png: bytes, bbox: BoundingBox) -> bytes | None:
    """Crop vùng bbox từ ảnh trang (PNG bytes). Trả None nếu bbox không hợp lệ."""
    try:
        with Image.open(io.BytesIO(page_image_png)) as img:
            box = bbox_to_pixels(bbox, img.width, img.height)
            if box is None:
                logger.warning("Bounding box không hợp lệ, bỏ qua hình: %s", bbox)
                return None
            cropped = img.crop(box)
            buffer = io.BytesIO()
            cropped.save(buffer, format="PNG")
            return buffer.getvalue()
    except Exception:
        logger.warning("Crop hình thất bại.", exc_info=True)
        return None
