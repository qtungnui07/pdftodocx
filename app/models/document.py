"""Pydantic models mô tả cấu trúc tài liệu do Gemini trả về."""

import uuid
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class BlockType(str, Enum):
    heading = "heading"
    paragraph = "paragraph"
    question = "question"
    choice = "choice"
    formula = "formula"
    table = "table"
    image = "image"
    list = "list"
    page_break = "page_break"
    footer = "footer"
    header = "header"


class Alignment(str, Enum):
    left = "left"
    center = "center"
    right = "right"
    justify = "justify"


class Choice(BaseModel):
    label: str = Field(description="Nhãn đáp án: A, B, C, D...")
    text: str = Field(default="", description="Nội dung đáp án")


class TableData(BaseModel):
    rows: list[list[str]] = Field(default_factory=list)
    has_header: bool = False

    @field_validator("rows")
    @classmethod
    def _normalize_rows(cls, rows: list[list[str]]) -> list[list[str]]:
        """Bảng có số cột không đều: pad các hàng ngắn cho bằng hàng dài nhất."""
        if not rows:
            return rows
        width = max(len(r) for r in rows)
        return [list(r) + [""] * (width - len(r)) for r in rows]


class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    coordinates_type: str = Field(
        default="normalized", description="'normalized' (0-1000) hoặc 'pixel'"
    )


class DocumentBlock(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    type: BlockType
    order: int = 0
    text: str | None = None
    level: int | None = Field(default=None, ge=1, le=9)
    bold: bool = False
    italic: bool = False
    alignment: Alignment | None = None
    latex: str | None = None
    choices: list[Choice] | None = None
    table: TableData | None = None
    bbox: BoundingBox | None = None
    image_caption: str | None = None


class PageResult(BaseModel):
    page_number: int = 1
    width: float | None = None
    height: float | None = None
    blocks: list[DocumentBlock] = Field(default_factory=list)

    @field_validator("blocks")
    @classmethod
    def _sort_blocks(cls, blocks: list[DocumentBlock]) -> list[DocumentBlock]:
        return sorted(blocks, key=lambda b: b.order)


class DocumentResult(BaseModel):
    title: str | None = None
    language: str = "vi"
    pages: list[PageResult] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
