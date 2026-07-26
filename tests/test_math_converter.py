"""Test chuyển LaTeX sang Word Equation (OMML) và fallback."""

import pytest
from docx import Document

from app.docx.math_converter import OMML_NS, MathToWordConverter

LATEX_SAMPLES = {
    "phân số": r"\frac{a+b}{c}",
    "căn": r"\sqrt{x^2+1}",
    "tích phân": r"\int_{0}^{1} x^2 dx",
    "giới hạn": r"\lim_{x \to 0} \frac{\sin x}{x}",
    "tổng sigma": r"\sum_{i=1}^{n} i^2",
    "chỉ số trên dưới": r"x_1^2 + y_{n+1}",
    "ma trận": r"\begin{matrix} 1 & 2 \\ 3 & 4 \end{matrix}",
}


@pytest.fixture(scope="module")
def converter() -> MathToWordConverter:
    return MathToWordConverter()


def test_converter_available(converter):
    # latex2mathml + mathml2omml có trong requirements nên phải sẵn sàng.
    assert converter.is_available()


@pytest.mark.parametrize("name,latex", LATEX_SAMPLES.items(), ids=LATEX_SAMPLES.keys())
def test_latex_to_omml(converter, name, latex):
    omml = converter.latex_to_omml(latex)
    assert omml is not None, f"Không chuyển được: {name}"
    assert omml.tag == f"{{{OMML_NS}}}oMath"


def test_append_equation_inserts_omml(converter):
    doc = Document()
    paragraph = doc.add_paragraph()
    ok = converter.append_equation(paragraph, r"\frac{1}{2}")
    assert ok is True
    assert paragraph._p.find(f"{{{OMML_NS}}}oMath") is not None


def test_empty_latex_returns_none(converter):
    assert converter.latex_to_omml("") is None
    assert converter.latex_to_omml("   ") is None


def test_fallback_when_converter_unavailable():
    broken = MathToWordConverter()
    broken._latex2mathml = None  # Giả lập thiếu thư viện.
    assert not broken.is_available()
    assert broken.latex_to_omml(r"\frac{1}{2}") is None

    doc = Document()
    paragraph = doc.add_paragraph()
    ok = broken.append_equation(paragraph, r"\frac{1}{2}")
    assert ok is False
    # Fallback: LaTeX được ghi thành text thật, vẫn đọc và sửa được.
    assert r"\frac{1}{2}" in paragraph.text


def test_invalid_latex_falls_back_without_crash(converter):
    doc = Document()
    paragraph = doc.add_paragraph()
    # Chuỗi kỳ dị: không được ném exception, tệ nhất là fallback text.
    converter.append_equation(paragraph, "\\undefinedcmd{{{")
