"""Test đọc PDF: text layer, PDF scan, đánh giá chất lượng, giới hạn trang."""

import pytest

from app.core.exceptions import CorruptPdfError, TooManyPagesError
from app.services import pdf_service


def test_pdf_with_text_layer(text_pdf_bytes):
    pages = pdf_service.extract_pages(text_pdf_bytes, max_pages=10, dpi=100)
    assert len(pages) == 1
    page = pages[0]
    assert page.text_layer is not None
    assert "Câu 1" in page.text_layer
    assert page.image_png.startswith(b"\x89PNG")
    assert page.width_px > 0 and page.height_px > 0


def test_scanned_pdf_has_no_text_layer(scanned_pdf_bytes):
    pages = pdf_service.extract_pages(scanned_pdf_bytes, max_pages=10, dpi=100)
    assert len(pages) == 1
    assert pages[0].text_layer is None
    assert pages[0].image_png.startswith(b"\x89PNG")


def test_disable_text_layer_option(text_pdf_bytes):
    pages = pdf_service.extract_pages(
        text_pdf_bytes, max_pages=10, dpi=100, use_text_layer=False
    )
    assert pages[0].text_layer is None


def test_too_many_pages(multi_page_pdf_bytes):
    with pytest.raises(TooManyPagesError):
        pdf_service.extract_pages(multi_page_pdf_bytes, max_pages=2, dpi=72)


def test_corrupt_pdf():
    with pytest.raises(CorruptPdfError):
        pdf_service.open_pdf(b"day khong phai PDF", max_pages=10)


def test_text_quality_good():
    text = (
        "Đây là một đoạn văn tiếng Việt bình thường với đầy đủ nội dung, "
        "nhiều từ và không có ký tự lỗi nào cả."
    )
    quality = pdf_service.assess_text_quality(text)
    assert quality.is_good
    assert quality.word_count > 10


def test_text_quality_empty():
    quality = pdf_service.assess_text_quality("")
    assert quality.score == 0.0
    assert not quality.is_good


def test_text_quality_replacement_chars():
    quality = pdf_service.assess_text_quality("v�n b�n l�i font n�ng n� abc def ghi jkl")
    assert not quality.is_good


def test_text_quality_too_short():
    quality = pdf_service.assess_text_quality("ngắn")
    assert not quality.is_good
