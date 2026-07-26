"""Đọc PDF bằng PyMuPDF: kiểm tra, đánh giá text layer, render trang thành ảnh."""

import logging
from dataclasses import dataclass, field

import fitz  # PyMuPDF

from app.core.exceptions import CorruptPdfError, EncryptedPdfError, TooManyPagesError

logger = logging.getLogger(__name__)

# Ngưỡng điểm chất lượng để tin tưởng text layer của PDF.
TEXT_QUALITY_THRESHOLD = 0.7


@dataclass
class PdfPage:
    page_number: int
    image_png: bytes
    text_layer: str | None
    width_px: int
    height_px: int


@dataclass
class TextQuality:
    score: float
    length: int
    word_count: int
    printable_ratio: float
    replacement_ratio: float
    reasons: list[str] = field(default_factory=list)

    @property
    def is_good(self) -> bool:
        return self.score >= TEXT_QUALITY_THRESHOLD


def open_pdf(data: bytes, max_pages: int) -> fitz.Document:
    """Mở PDF từ bytes, kiểm tra mã hóa và số trang."""
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise CorruptPdfError(detail=str(exc)) from exc

    if doc.needs_pass:
        doc.close()
        raise EncryptedPdfError()

    if doc.page_count == 0:
        doc.close()
        raise CorruptPdfError("File PDF không có trang nào.")

    if doc.page_count > max_pages:
        count = doc.page_count
        doc.close()
        raise TooManyPagesError(
            f"PDF có {count} trang, vượt quá giới hạn {max_pages} trang."
        )
    return doc


def assess_text_quality(text: str) -> TextQuality:
    """Đánh giá chất lượng text layer: độ dài, ký tự đọc được, ký tự thay thế, số từ."""
    reasons: list[str] = []
    stripped = text.strip()
    length = len(stripped)
    words = stripped.split()
    word_count = len(words)

    if length == 0:
        return TextQuality(0.0, 0, 0, 0.0, 0.0, ["Trang không có text layer."])

    printable = sum(1 for c in stripped if c.isprintable() or c.isspace())
    printable_ratio = printable / length
    replacement = stripped.count("�") + stripped.count("\x00")
    replacement_ratio = replacement / length

    score = 1.0
    if length < 30:
        score -= 0.5
        reasons.append("Text layer quá ngắn.")
    if word_count < 5:
        score -= 0.3
        reasons.append("Quá ít từ.")
    if printable_ratio < 0.95:
        score -= 0.4
        reasons.append("Nhiều ký tự không đọc được.")
    if replacement_ratio > 0.01:
        score -= 0.5
        reasons.append("Nhiều ký tự thay thế (lỗi font/encoding).")

    # Từ quá dài bất thường thường là dấu hiệu lỗi trích xuất font.
    if words:
        avg_word_len = sum(len(w) for w in words) / word_count
        if avg_word_len > 20:
            score -= 0.3
            reasons.append("Độ dài từ trung bình bất thường.")

    return TextQuality(
        score=max(0.0, score),
        length=length,
        word_count=word_count,
        printable_ratio=printable_ratio,
        replacement_ratio=replacement_ratio,
        reasons=reasons,
    )


def render_page(page: fitz.Page, dpi: int) -> tuple[bytes, int, int]:
    """Render một trang PDF thành PNG ở DPI cho trước."""
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return pix.tobytes("png"), pix.width, pix.height


def extract_pages(
    data: bytes,
    *,
    max_pages: int,
    dpi: int = 220,
    use_text_layer: bool = True,
) -> list[PdfPage]:
    """Trích xuất toàn bộ trang PDF: ảnh render + text layer (nếu chất lượng tốt)."""
    doc = open_pdf(data, max_pages)
    pages: list[PdfPage] = []
    try:
        for index, page in enumerate(doc):
            image_png, width, height = render_page(page, dpi)
            text_layer: str | None = None
            if use_text_layer:
                raw_text = page.get_text("text")
                quality = assess_text_quality(raw_text)
                if quality.is_good:
                    text_layer = raw_text.strip()
                elif quality.length > 0:
                    logger.info(
                        "Trang %d: bỏ qua text layer (điểm %.2f): %s",
                        index + 1,
                        quality.score,
                        "; ".join(quality.reasons),
                    )
            pages.append(
                PdfPage(
                    page_number=index + 1,
                    image_png=image_png,
                    text_layer=text_layer,
                    width_px=width,
                    height_px=height,
                )
            )
    finally:
        doc.close()
    return pages
