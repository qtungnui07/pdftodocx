"""Sinh file DOCX từ DocumentResult: text thật, heading, câu hỏi, bảng, hình, công thức."""

import io
import logging
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.docx.image_cropper import crop_region
from app.docx.math_converter import MathToWordConverter
from app.docx.styles import ALIGNMENT_MAP, setup_document
from app.models.document import (
    Alignment,
    BlockType,
    DocumentBlock,
    DocumentResult,
)

logger = logging.getLogger(__name__)

# Công thức inline dạng $...$ trong text.
_INLINE_MATH_RE = re.compile(r"\$([^$]+)\$")

MAX_IMAGE_WIDTH_CM = 16.0  # A4 21cm - lề 2x2cm = 17cm khả dụng.


class DocxBuilder:
    """Dựng tài liệu Word từ kết quả phân tích, kèm ảnh trang gốc để crop hình."""

    def __init__(
        self,
        *,
        keep_page_breaks: bool = True,
        preserve_images: bool = True,
        compact: bool = False,
        math_converter: MathToWordConverter | None = None,
    ):
        # Bố cục gọn: nội dung chảy liên tục, không chèn ngắt trang cứng.
        self.compact = compact
        self.keep_page_breaks = keep_page_breaks and not compact
        self.preserve_images = preserve_images
        self.math = math_converter or MathToWordConverter()
        self.warnings: list[str] = []

    def build(
        self,
        result: DocumentResult,
        page_images: dict[int, bytes] | None = None,
    ) -> Document:
        """Tạo Document. ``page_images``: ảnh PNG của từng trang theo page_number."""
        doc = Document()
        setup_document(doc, compact=self.compact)
        page_images = page_images or {}

        if result.title:
            title_par = doc.add_paragraph()
            title_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = title_par.add_run(result.title)
            run.bold = True
            run.font.size = Pt(16)

        for page_index, page in enumerate(result.pages):
            page_image = page_images.get(page.page_number)
            for block in page.blocks:
                try:
                    self._add_block(doc, block, page_image)
                except Exception:
                    logger.exception(
                        "Lỗi khi thêm block %s trang %d — bỏ qua block.",
                        block.type,
                        page.page_number,
                    )
                    self.warnings.append(
                        f"Trang {page.page_number}: bỏ qua một block lỗi ({block.type.value})."
                    )
            if self.keep_page_breaks and page_index < len(result.pages) - 1:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

        return doc

    def save(self, doc: Document, path) -> None:
        doc.save(str(path))

    # ------------------------------------------------------------------
    def _add_block(self, doc: Document, block: DocumentBlock, page_image: bytes | None):
        handler = {
            BlockType.heading: self._add_heading,
            BlockType.paragraph: self._add_paragraph,
            BlockType.question: self._add_question,
            BlockType.choice: self._add_choice,
            BlockType.formula: self._add_formula,
            BlockType.table: self._add_table,
            BlockType.list: self._add_list,
            BlockType.footer: self._add_paragraph,
            BlockType.header: self._add_paragraph,
        }.get(block.type)

        if block.type == BlockType.image:
            self._add_image(doc, block, page_image)
        elif block.type == BlockType.page_break:
            if self.keep_page_breaks:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        elif handler is not None:
            handler(doc, block)

    def _apply_alignment(self, paragraph, block: DocumentBlock):
        if block.alignment is not None:
            paragraph.alignment = ALIGNMENT_MAP.get(block.alignment)

    def _add_runs_with_math(self, paragraph, text: str, *, bold=False, italic=False):
        """Thêm text vào paragraph, chuyển các đoạn $...$ thành Equation inline."""
        pos = 0
        for match in _INLINE_MATH_RE.finditer(text):
            before = text[pos : match.start()]
            if before:
                run = paragraph.add_run(before)
                run.bold, run.italic = bold, italic
            self.math.append_equation(paragraph, match.group(1))
            pos = match.end()
        rest = text[pos:]
        if rest:
            run = paragraph.add_run(rest)
            run.bold, run.italic = bold, italic

    # ----- các loại block ------------------------------------------------
    def _add_heading(self, doc: Document, block: DocumentBlock):
        level = min(max(block.level or 1, 1), 4)
        paragraph = doc.add_heading("", level=level)
        self._apply_alignment(paragraph, block)
        self._add_runs_with_math(paragraph, block.text or "", bold=True)

    def _add_paragraph(self, doc: Document, block: DocumentBlock):
        paragraph = doc.add_paragraph()
        self._apply_alignment(paragraph, block)
        self._add_runs_with_math(
            paragraph, block.text or "", bold=block.bold, italic=block.italic
        )

    def _add_question(self, doc: Document, block: DocumentBlock):
        paragraph = doc.add_paragraph()
        self._apply_alignment(paragraph, block)
        self._add_runs_with_math(paragraph, block.text or "", bold=block.bold)
        # Mỗi đáp án A/B/C/D nằm trên một dòng riêng.
        for choice in block.choices or []:
            choice_par = doc.add_paragraph()
            choice_par.paragraph_format.left_indent = Cm(0.75)
            label_run = choice_par.add_run(f"{choice.label}. ")
            label_run.bold = True
            self._add_runs_with_math(choice_par, choice.text)

    def _add_choice(self, doc: Document, block: DocumentBlock):
        """Block choice độc lập (khi Gemini tách đáp án khỏi câu hỏi)."""
        for choice in block.choices or []:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.75)
            label_run = paragraph.add_run(f"{choice.label}. ")
            label_run.bold = True
            self._add_runs_with_math(paragraph, choice.text)
        if not block.choices and block.text:
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Cm(0.75)
            self._add_runs_with_math(paragraph, block.text)

    def _add_formula(self, doc: Document, block: DocumentBlock):
        paragraph = doc.add_paragraph()
        # Công thức block căn giữa trừ khi tài liệu chỉ định khác.
        paragraph.alignment = ALIGNMENT_MAP.get(
            block.alignment or Alignment.center, WD_ALIGN_PARAGRAPH.CENTER
        )
        latex = block.latex or block.text or ""
        if latex.strip():
            ok = self.math.append_equation(paragraph, latex)
            if not ok:
                self.warnings.append(
                    f"Không chuyển được công thức sang Equation: {latex[:60]}"
                )

    def _add_list(self, doc: Document, block: DocumentBlock):
        text = block.text or ""
        for line in [l for l in text.splitlines() if l.strip()]:
            paragraph = doc.add_paragraph(style="List Bullet")
            self._add_runs_with_math(paragraph, line.strip())

    def _add_table(self, doc: Document, block: DocumentBlock):
        data = block.table
        if data is None or not data.rows:
            return
        n_rows = len(data.rows)
        n_cols = max(len(r) for r in data.rows)
        table = doc.add_table(rows=n_rows, cols=n_cols)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(table)
        for i, row in enumerate(data.rows):
            for j in range(n_cols):
                cell = table.cell(i, j)
                cell_text = row[j] if j < len(row) else ""
                paragraph = cell.paragraphs[0]
                is_header = data.has_header and i == 0
                self._add_runs_with_math(paragraph, cell_text, bold=is_header)
        doc.add_paragraph()  # Khoảng cách sau bảng.

    def _add_image(self, doc: Document, block: DocumentBlock, page_image: bytes | None):
        if not self.preserve_images:
            return
        if page_image is None or block.bbox is None:
            if block.image_caption:
                caption = doc.add_paragraph()
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = caption.add_run(f"[Hình: {block.image_caption}]")
                run.italic = True
            return
        cropped = crop_region(page_image, block.bbox)
        if cropped is None:
            self.warnings.append("Một hình minh họa có bounding box sai, đã bỏ qua.")
            return
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run()
        width_cm = _fit_image_width(cropped)
        run.add_picture(io.BytesIO(cropped), width=Cm(width_cm))
        if block.image_caption:
            caption = doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap_run = caption.add_run(block.image_caption)
            cap_run.italic = True
            cap_run.font.size = Pt(11)


def _fit_image_width(image_png: bytes) -> float:
    """Tính bề rộng chèn ảnh (cm), không vượt quá vùng khả dụng của trang."""
    from PIL import Image

    with Image.open(io.BytesIO(image_png)) as img:
        # Giả định ảnh render ~220 DPI: 1 inch = 2.54 cm.
        width_cm = img.width / 220 * 2.54
    return min(max(width_cm, 2.0), MAX_IMAGE_WIDTH_CM)


def _set_table_borders(table) -> None:
    """Thêm đường viền đơn cho toàn bộ bảng."""
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:color"), "000000")
        borders.append(element)
    tbl_pr.append(borders)
