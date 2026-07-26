"""Gọi Google Gemini API (package google-genai) để phân tích bố cục trang."""

import json
import logging
import re
import time

from pydantic import BaseModel, Field

from app.core.exceptions import (
    GeminiAuthError,
    GeminiError,
    GeminiModelError,
    GeminiRateLimitError,
    GeminiResponseError,
)
from app.models.document import DocumentBlock, PageResult
from app.prompts.document_prompts import (
    PAGE_EXTRACTION_PROMPT,
    REPAIR_JSON_PROMPT,
    SYSTEM_PROMPT,
    TEXT_LAYER_HINT,
)

logger = logging.getLogger(__name__)

MAX_RETRIES = 3          # Retry lỗi tạm thời (timeout, rate limit, 5xx).
MAX_JSON_REPAIRS = 2     # Số lần yêu cầu Gemini sửa JSON không hợp lệ.
_FENCE_RE = re.compile(r"^```(?:json)?[ \t]*$", re.MULTILINE)


class PageAnalysis(BaseModel):
    """Schema JSON mà Gemini phải trả về cho một trang."""

    blocks: list[DocumentBlock] = Field(default_factory=list)


def clean_json_text(raw: str) -> str:
    """Loại bỏ code fence ```json ... ``` và cắt về object JSON ngoài cùng."""
    text = _FENCE_RE.sub("", raw).strip()
    obj_start = text.find("{")
    arr_start = text.find("[")
    # JSON ngoài cùng có thể là object hoặc mảng blocks.
    if arr_start != -1 and (obj_start == -1 or arr_start < obj_start):
        start, end = arr_start, text.rfind("]")
    else:
        start, end = obj_start, text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return text


def parse_page_analysis(raw: str) -> PageAnalysis:
    """Parse và validate JSON Gemini trả về; ném ValueError/ValidationError nếu sai."""
    cleaned = clean_json_text(raw)
    data = json.loads(cleaned)
    if isinstance(data, list):  # Model đôi khi trả thẳng mảng blocks.
        data = {"blocks": data}
    return PageAnalysis.model_validate(data)


class GeminiService:
    """Bao bọc client google-genai với retry, backoff và validate JSON."""

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise GeminiAuthError(
                "Chưa cấu hình GEMINI_API_KEY. Hãy thêm vào file .env."
            )
        self._model = model
        # Import bên trong để tests không cần google-genai client thật.
        from google import genai

        self._genai = genai
        self._client = genai.Client(api_key=api_key)

    def analyze_page(
        self,
        image_png: bytes,
        page_number: int,
        *,
        text_layer: str | None = None,
        width: float | None = None,
        height: float | None = None,
    ) -> PageResult:
        """Phân tích một trang: gửi ảnh (+ text layer nếu có), nhận PageResult."""
        prompt = PAGE_EXTRACTION_PROMPT
        if text_layer:
            prompt = TEXT_LAYER_HINT.format(text_layer=text_layer[:15000]) + "\n" + prompt

        raw = self._generate(image_png, prompt)
        analysis = self._parse_with_repair(raw, image_png, prompt)

        return PageResult(
            page_number=page_number,
            width=width,
            height=height,
            blocks=analysis.blocks,
        )

    # ------------------------------------------------------------------
    def _parse_with_repair(
        self, raw: str, image_png: bytes, prompt: str
    ) -> PageAnalysis:
        """Parse JSON; nếu hỏng, yêu cầu Gemini tự sửa tối đa MAX_JSON_REPAIRS lần."""
        last_error: Exception | None = None
        for attempt in range(MAX_JSON_REPAIRS + 1):
            try:
                return parse_page_analysis(raw)
            except ValueError as exc:  # JSONDecodeError và ValidationError đều là ValueError.
                last_error = exc
                if attempt >= MAX_JSON_REPAIRS:
                    break
                logger.warning(
                    "JSON Gemini không hợp lệ (lần %d), yêu cầu sửa: %s",
                    attempt + 1,
                    exc,
                )
                repair = REPAIR_JSON_PROMPT.format(error=str(exc)[:500])
                raw = self._generate(image_png, prompt + "\n\n" + repair)
        raise GeminiResponseError(detail=str(last_error))

    def _generate(self, image_png: bytes, prompt: str) -> str:
        """Gọi generate_content với retry + exponential backoff."""
        from google.genai import errors as genai_errors
        from google.genai import types

        contents = [
            types.Part.from_bytes(data=image_png, mime_type="image/png"),
            prompt,
        ]
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.0,
        )

        last_exc: Exception | None = None
        for attempt in range(MAX_RETRIES):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=contents, config=config
                )
                text = getattr(response, "text", None)
                if not text:
                    raise GeminiResponseError("Gemini trả về phản hồi rỗng.")
                return text
            except genai_errors.APIError as exc:
                mapped = self._map_api_error(exc)
                if not mapped.retryable:
                    raise mapped from exc
                last_exc = mapped
            except GeminiResponseError:
                raise
            except Exception as exc:  # Timeout, lỗi mạng...
                last_exc = GeminiError(detail=str(exc))

            if attempt < MAX_RETRIES - 1:
                delay = 2.0 ** attempt
                logger.warning(
                    "Gọi Gemini thất bại (lần %d/%d), thử lại sau %.0fs",
                    attempt + 1,
                    MAX_RETRIES,
                    delay,
                )
                time.sleep(delay)

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _map_api_error(exc: "Exception") -> GeminiError:
        """Chuyển lỗi google-genai thành exception nghiệp vụ (không lộ API key)."""
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        message = str(getattr(exc, "message", "") or exc)
        if code in (401, 403) or "API key" in message or "PERMISSION_DENIED" in message:
            return GeminiAuthError(detail=message)
        if code == 404 or "NOT_FOUND" in message:
            return GeminiModelError(detail=message)
        if code == 429 or "RESOURCE_EXHAUSTED" in message:
            return GeminiRateLimitError(detail=message)
        return GeminiError(detail=message)
