"""Test chuyển bounding box chuẩn hóa sang pixel và crop ảnh."""

import io

from PIL import Image

from app.docx.image_cropper import bbox_to_pixels, crop_region
from app.models.document import BoundingBox


def test_normalized_bbox_to_pixels():
    bbox = BoundingBox(x1=100, y1=200, x2=500, y2=800, coordinates_type="normalized")
    box = bbox_to_pixels(bbox, image_width=1000, image_height=1000)
    assert box is not None
    left, top, right, bottom = box
    # 0-1000 chuẩn hóa trên ảnh 1000px: xấp xỉ tọa độ gốc (± padding 6px).
    assert abs(left - 100) <= 6 and abs(top - 200) <= 6
    assert abs(right - 500) <= 6 and abs(bottom - 800) <= 6


def test_normalized_bbox_zero_to_one_scale():
    bbox = BoundingBox(x1=0.1, y1=0.2, x2=0.5, y2=0.8, coordinates_type="normalized")
    box = bbox_to_pixels(bbox, image_width=200, image_height=100)
    assert box is not None
    left, top, right, bottom = box
    assert left <= 20 and right >= 100


def test_pixel_bbox_clamped_inside_image():
    bbox = BoundingBox(x1=-50, y1=-50, x2=5000, y2=5000, coordinates_type="pixel")
    box = bbox_to_pixels(bbox, image_width=300, image_height=200)
    assert box == (0, 0, 300, 200)


def test_swapped_coordinates_fixed():
    bbox = BoundingBox(x1=250, y1=180, x2=50, y2=20, coordinates_type="pixel")
    box = bbox_to_pixels(bbox, image_width=300, image_height=200)
    assert box is not None
    left, top, right, bottom = box
    assert left < right and top < bottom


def test_degenerate_bbox_rejected():
    bbox = BoundingBox(x1=10, y1=10, x2=10, y2=10, coordinates_type="pixel")
    assert bbox_to_pixels(bbox, 100, 100) is None


def test_crop_region(sample_image_bytes):
    # Vùng đen nằm ở pixel 100-400 của ảnh 500x500 → chuẩn hóa 200-800.
    bbox = BoundingBox(x1=200, y1=200, x2=800, y2=800, coordinates_type="normalized")
    cropped = crop_region(sample_image_bytes, bbox)
    assert cropped is not None
    with Image.open(io.BytesIO(cropped)) as img:
        assert 280 <= img.width <= 320
        # Tâm vùng crop phải là màu đen của khối gốc.
        center = img.getpixel((img.width // 2, img.height // 2))
        assert center == (0, 0, 0)


def test_crop_region_invalid_bbox_returns_none(sample_image_bytes):
    bbox = BoundingBox(x1=999, y1=999, x2=1000, y2=1000, coordinates_type="normalized")
    result = crop_region(sample_image_bytes, bbox)
    assert result is None
