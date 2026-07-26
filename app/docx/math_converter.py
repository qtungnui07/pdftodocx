"""Chuyển LaTeX thành Word Equation (OMML) với fallback an toàn.

Pipeline: LaTeX --latex2mathml--> MathML --(XSLT MML2OMML.XSL hoặc mathml2omml)--> OMML.

Thứ tự ưu tiên bộ chuyển MathML -> OMML:
1. File XSLT ``MML2OMML.XSL`` do người dùng cấu hình (MML2OMML_XSL_PATH trong .env).
2. File XSLT tìm thấy trong thư mục cài đặt Microsoft Office trên Windows.
3. Package thuần Python ``mathml2omml`` (mặc định, không cần Office).

Khi mọi cách thất bại, công thức được ghi dưới dạng LaTeX có định dạng riêng
(font Consolas) kèm log cảnh báo — không làm hỏng cả quá trình sinh DOCX.
"""

import logging
import os
from pathlib import Path

from lxml import etree

logger = logging.getLogger(__name__)

OMML_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

_OFFICE_XSL_CANDIDATES = [
    r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL",
    r"C:\Program Files (x86)\Microsoft Office\root\Office16\MML2OMML.XSL",
    r"C:\Program Files\Microsoft Office\Office16\MML2OMML.XSL",
    r"C:\Program Files\Microsoft Office\root\Office15\MML2OMML.XSL",
    r"C:\Program Files (x86)\Microsoft Office\Office15\MML2OMML.XSL",
]


def find_office_xsl(configured_path: str = "") -> Path | None:
    """Tìm file MML2OMML.XSL: ưu tiên đường dẫn cấu hình, sau đó thư mục Office."""
    candidates = []
    if configured_path:
        candidates.append(configured_path)
    env_path = os.environ.get("MML2OMML_XSL_PATH", "")
    if env_path:
        candidates.append(env_path)
    candidates.extend(_OFFICE_XSL_CANDIDATES)
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return path
    return None


class MathToWordConverter:
    """Chuyển LaTeX thành OMML để chèn Equation vào python-docx."""

    def __init__(self, xsl_path: str = ""):
        self._latex2mathml = None
        self._xslt = None
        self._mathml2omml = None

        try:
            import latex2mathml.converter as latex_converter

            self._latex2mathml = latex_converter
        except ImportError:
            logger.warning("Thiếu package latex2mathml — công thức sẽ dùng fallback.")
            return

        xsl_file = find_office_xsl(xsl_path)
        if xsl_file is not None:
            try:
                self._xslt = etree.XSLT(etree.parse(str(xsl_file)))
                logger.info("Dùng XSLT chuyển MathML->OMML: %s", xsl_file)
            except Exception:
                logger.warning("Không nạp được XSLT %s", xsl_file, exc_info=True)

        if self._xslt is None:
            try:
                import mathml2omml

                self._mathml2omml = mathml2omml
                logger.info("Dùng mathml2omml (thuần Python) chuyển MathML->OMML.")
            except ImportError:
                logger.warning(
                    "Không có MML2OMML.XSL lẫn package mathml2omml — "
                    "công thức sẽ ghi dưới dạng LaTeX."
                )

    def is_available(self) -> bool:
        return self._latex2mathml is not None and (
            self._xslt is not None or self._mathml2omml is not None
        )

    def latex_to_omml(self, latex: str) -> etree._Element | None:
        """Chuyển LaTeX thành phần tử ``m:oMath``. Trả None nếu thất bại."""
        if not latex or not latex.strip() or not self.is_available():
            return None
        latex = latex.strip().strip("$").strip()
        try:
            mathml = self._latex2mathml.convert(latex)
        except Exception:
            logger.warning("latex2mathml thất bại với: %r", latex, exc_info=True)
            return None

        try:
            if self._xslt is not None:
                result = self._xslt(etree.fromstring(mathml.encode("utf-8")))
                root = result.getroot()
            else:
                omml_str = self._mathml2omml.convert(mathml)
                # mathml2omml trả chuỗi thiếu khai báo namespace m: — bọc lại để parse.
                wrapped = f'<w xmlns:m="{OMML_NS}">{omml_str}</w>'
                root = etree.fromstring(wrapped.encode("utf-8"))[0]
        except Exception:
            logger.warning("Chuyển MathML->OMML thất bại với: %r", latex, exc_info=True)
            return None

        if root is None:
            return None
        # Kết quả có thể là oMathPara bọc oMath — lấy oMath bên trong.
        if root.tag == f"{{{OMML_NS}}}oMathPara":
            inner = root.find(f"{{{OMML_NS}}}oMath")
            if inner is not None:
                root = inner
        if root.tag != f"{{{OMML_NS}}}oMath":
            return None
        return root

    def append_equation(self, paragraph, latex: str) -> bool:
        """Chèn công thức vào paragraph.

        Trả True nếu chèn được Equation thật; False nếu phải dùng fallback LaTeX.
        """
        omml = self.latex_to_omml(latex)
        if omml is not None:
            paragraph._p.append(omml)
            return True

        logger.warning("Fallback LaTeX cho công thức: %r", latex)
        run = paragraph.add_run(latex.strip())
        run.font.name = "Consolas"
        run.italic = True
        return False
