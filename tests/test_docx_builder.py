"""Test sinh DOCX: paragraph, heading, câu hỏi, đáp án, bảng, hình, file hợp lệ."""

import zipfile

from docx import Document

from app.docx.builder import DocxBuilder
from app.models.document import (
    BlockType,
    BoundingBox,
    Choice,
    DocumentBlock,
    DocumentResult,
    PageResult,
    TableData,
)


def build_sample_document() -> DocumentResult:
    blocks = [
        DocumentBlock(type=BlockType.heading, order=0, text="ĐỀ KIỂM TRA GIỮA KỲ", level=1),
        DocumentBlock(
            type=BlockType.paragraph,
            order=1,
            text="Thời gian làm bài: 90 phút, không kể thời gian phát đề.",
            italic=True,
        ),
        DocumentBlock(
            type=BlockType.question,
            order=2,
            text="Câu 1. Cho hàm số $y = x^2$. Tính đạo hàm tại x = 1.",
            choices=[
                Choice(label="A", text="1"),
                Choice(label="B", text="2"),
                Choice(label="C", text="3"),
                Choice(label="D", text="4"),
            ],
        ),
        DocumentBlock(type=BlockType.formula, order=3, latex=r"\int_0^1 x^2\,dx = \frac{1}{3}"),
        DocumentBlock(
            type=BlockType.table,
            order=4,
            table=TableData(rows=[["x", "0", "1"], ["y", "1", "2"]], has_header=True),
        ),
        DocumentBlock(
            type=BlockType.image,
            order=5,
            bbox=BoundingBox(x1=200, y1=200, x2=800, y2=800, coordinates_type="normalized"),
            image_caption="Hình 1. Đồ thị minh họa",
        ),
    ]
    return DocumentResult(
        title="ĐỀ THI THỬ",
        language="vi",
        pages=[PageResult(page_number=1, blocks=blocks)],
    )


def _all_text(doc: Document) -> str:
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def test_build_docx_full_document(tmp_path, sample_image_bytes):
    builder = DocxBuilder(keep_page_breaks=True, preserve_images=True)
    result = build_sample_document()
    doc = builder.build(result, page_images={1: sample_image_bytes})

    out = tmp_path / "out.docx"
    builder.save(doc, out)
    assert out.is_file() and out.stat().st_size > 0

    # DOCX là file zip hợp lệ chứa document.xml.
    with zipfile.ZipFile(out) as zf:
        assert "word/document.xml" in zf.namelist()

    reopened = Document(str(out))
    text = _all_text(reopened)

    # Text thật, chỉnh sửa được: tiêu đề, đoạn văn, câu hỏi, đáp án đúng thứ tự.
    assert "ĐỀ KIỂM TRA GIỮA KỲ" in text
    assert "Thời gian làm bài" in text
    assert "Câu 1." in text
    pos = [text.find(f"{label}. ") for label in ("A", "B", "C", "D")]
    assert all(p != -1 for p in pos)
    assert pos == sorted(pos), "Đáp án A/B/C/D phải đúng thứ tự"

    # Bảng là table thật trong Word.
    assert len(reopened.tables) == 1
    assert reopened.tables[0].cell(0, 0).text == "x"

    # Hình được crop và chèn thật.
    assert len(reopened.inline_shapes) == 1

    # Heading dùng đúng Word heading style.
    styles = [p.style.name for p in reopened.paragraphs]
    assert any("Heading" in s for s in styles)


def test_question_keeps_number_and_choices_order(tmp_path):
    builder = DocxBuilder()
    result = DocumentResult(
        pages=[
            PageResult(
                page_number=1,
                blocks=[
                    DocumentBlock(
                        type=BlockType.question,
                        order=0,
                        text="Câu 15. Nội dung câu hỏi tự luận không có đáp án.",
                    )
                ],
            )
        ]
    )
    doc = builder.build(result)
    assert any("Câu 15." in p.text for p in doc.paragraphs)


def test_uneven_table_does_not_crash():
    builder = DocxBuilder()
    result = DocumentResult(
        pages=[
            PageResult(
                page_number=1,
                blocks=[
                    DocumentBlock(
                        type=BlockType.table,
                        order=0,
                        table=TableData(rows=[["a", "b", "c"], ["d"]], has_header=False),
                    )
                ],
            )
        ]
    )
    doc = builder.build(result)
    table = doc.tables[0]
    assert len(table.columns) == 3
    assert table.cell(1, 2).text == ""


def test_page_break_between_pages():
    builder = DocxBuilder(keep_page_breaks=True)
    result = DocumentResult(
        pages=[
            PageResult(page_number=1, blocks=[
                DocumentBlock(type=BlockType.paragraph, order=0, text="Trang một")
            ]),
            PageResult(page_number=2, blocks=[
                DocumentBlock(type=BlockType.paragraph, order=0, text="Trang hai")
            ]),
        ]
    )
    doc = builder.build(result)
    xml = doc.element.xml
    assert 'w:type="page"' in xml


def test_compact_mode_removes_page_breaks():
    builder = DocxBuilder(keep_page_breaks=True, compact=True)
    result = DocumentResult(
        pages=[
            PageResult(page_number=1, blocks=[
                DocumentBlock(type=BlockType.paragraph, order=0, text="Trang một")
            ]),
            PageResult(page_number=2, blocks=[
                DocumentBlock(type=BlockType.paragraph, order=0, text="Trang hai")
            ]),
        ]
    )
    doc = builder.build(result)
    # Bố cục gọn: không chèn ngắt trang cứng dù keep_page_breaks=True.
    assert 'w:type="page"' not in doc.element.xml
    assert any("Trang hai" in p.text for p in doc.paragraphs)


def test_invalid_bbox_image_skipped_with_warning(sample_image_bytes):
    builder = DocxBuilder()
    result = DocumentResult(
        pages=[
            PageResult(
                page_number=1,
                blocks=[
                    DocumentBlock(
                        type=BlockType.image,
                        order=0,
                        bbox=BoundingBox(
                            x1=999, y1=999, x2=1000, y2=1000,
                            coordinates_type="normalized",
                        ),
                    )
                ],
            )
        ]
    )
    doc = builder.build(result, page_images={1: sample_image_bytes})
    assert len(doc.inline_shapes) == 0
    assert builder.warnings
