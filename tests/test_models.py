"""Test parse JSON của Gemini và chuẩn hóa models."""

import pytest

from app.core.exceptions import GeminiAuthError
from app.models.document import BlockType, DocumentBlock, PageResult, TableData
from app.services.gemini_service import GeminiService, clean_json_text, parse_page_analysis

VALID_JSON = """
{
  "blocks": [
    {"type": "heading", "order": 0, "text": "ĐỀ KIỂM TRA TOÁN", "level": 1},
    {
      "type": "question", "order": 1,
      "text": "Câu 1. Tính $\\\\int_0^1 x^2 dx$",
      "choices": [
        {"label": "A", "text": "1/3"},
        {"label": "B", "text": "1/2"},
        {"label": "C", "text": "1"},
        {"label": "D", "text": "2"}
      ]
    }
  ]
}
"""


def test_parse_valid_gemini_json():
    analysis = parse_page_analysis(VALID_JSON)
    assert len(analysis.blocks) == 2
    question = analysis.blocks[1]
    assert question.type == BlockType.question
    assert question.text.startswith("Câu 1.")
    assert [c.label for c in question.choices] == ["A", "B", "C", "D"]


def test_parse_json_wrapped_in_markdown_fence():
    fenced = f"```json\n{VALID_JSON}\n```"
    analysis = parse_page_analysis(fenced)
    assert len(analysis.blocks) == 2


def test_parse_bare_block_list():
    analysis = parse_page_analysis('[{"type": "paragraph", "order": 0, "text": "xin chào"}]')
    assert analysis.blocks[0].text == "xin chào"


def test_parse_invalid_json_raises():
    with pytest.raises(Exception):
        parse_page_analysis("đây không phải JSON")


def test_clean_json_text_extracts_outer_object():
    raw = 'Kết quả:\n```json\n{"blocks": []}\n```\nHết.'
    assert clean_json_text(raw) == '{"blocks": []}'


def test_table_rows_padded_to_equal_width():
    table = TableData(rows=[["a", "b", "c"], ["d"], ["e", "f"]])
    assert all(len(row) == 3 for row in table.rows)


def test_page_blocks_sorted_by_order():
    page = PageResult(
        page_number=1,
        blocks=[
            DocumentBlock(type=BlockType.paragraph, order=2, text="hai"),
            DocumentBlock(type=BlockType.paragraph, order=0, text="không"),
            DocumentBlock(type=BlockType.paragraph, order=1, text="một"),
        ],
    )
    assert [b.text for b in page.blocks] == ["không", "một", "hai"]


def test_gemini_service_requires_api_key():
    with pytest.raises(GeminiAuthError):
        GeminiService(api_key="", model="gemini-2.5-flash")
