"""Thiết lập style Word: A4, lề 2cm, Times New Roman 13, line spacing 1.15."""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.models.document import Alignment

ALIGNMENT_MAP = {
    Alignment.left: WD_ALIGN_PARAGRAPH.LEFT,
    Alignment.center: WD_ALIGN_PARAGRAPH.CENTER,
    Alignment.right: WD_ALIGN_PARAGRAPH.RIGHT,
    Alignment.justify: WD_ALIGN_PARAGRAPH.JUSTIFY,
}

DEFAULT_FONT = "Times New Roman"
DEFAULT_SIZE_PT = 13


def _set_run_font(style, name: str = DEFAULT_FONT, size_pt: int = DEFAULT_SIZE_PT):
    style.font.name = name
    style.font.size = Pt(size_pt)
    # Bảo đảm hiển thị đúng Unicode tiếng Việt trên mọi hệ thống.
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:cs"), name)


def setup_document(doc: Document, compact: bool = False) -> None:
    """Áp dụng khổ giấy, lề và style mặc định cho toàn tài liệu.

    ``compact``: bố cục gọn — giảm giãn cách đoạn để nội dung liền mạch,
    tránh khoảng trống lớn giữa các trang.
    """
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.left_margin = Cm(2)
        section.right_margin = Cm(2)
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)

    normal = doc.styles["Normal"]
    _set_run_font(normal)
    pf = normal.paragraph_format
    pf.line_spacing = 1.08 if compact else 1.15
    pf.space_after = Pt(2) if compact else Pt(6)
    pf.space_before = Pt(0)

    for level, size in ((1, 17), (2, 15), (3, 14), (4, 13)):
        try:
            heading = doc.styles[f"Heading {level}"]
        except KeyError:
            continue
        _set_run_font(heading, size_pt=size)
        heading.font.bold = True
        heading.font.color.rgb = None  # Bỏ màu xanh mặc định của Word.
        heading.paragraph_format.space_before = Pt(6) if compact else Pt(10)
        heading.paragraph_format.space_after = Pt(3) if compact else Pt(6)
