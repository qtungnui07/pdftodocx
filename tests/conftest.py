import io

import fitz
import pytest
from PIL import Image

SAMPLE_TEXT = (
    "Câu 1. Cho hàm số y = x^2 + 2x + 1. Tính đạo hàm của hàm số tại điểm x = 1. "
    "A. 2   B. 4   C. 6   D. 8"
)


@pytest.fixture
def text_pdf_bytes() -> bytes:
    """PDF có text layer chất lượng tốt."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), SAMPLE_TEXT, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def scanned_pdf_bytes() -> bytes:
    """PDF 'scan': chỉ có hình vẽ, không có text layer."""
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(100, 100, 300, 200), color=(0, 0, 0), width=2)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def multi_page_pdf_bytes() -> bytes:
    doc = fitz.open()
    for _ in range(3):
        doc.new_page()
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def sample_image_bytes() -> bytes:
    """Ảnh PNG trắng 500x500 có một khối đen ở giữa."""
    img = Image.new("RGB", (500, 500), "white")
    for x in range(100, 400):
        for y in range(100, 400):
            img.putpixel((x, y), (0, 0, 0))
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()
