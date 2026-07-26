"""Kiểm tra an toàn cho file upload: extension, MIME, dung lượng, tên file."""

import re
import uuid
from pathlib import Path

from app.core.exceptions import FileTooLargeError, InvalidFileError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

# Chữ ký (magic bytes) tối thiểu để xác thực nội dung file thật sự.
_MAGIC_SIGNATURES: dict[str, list[bytes]] = {
    ".pdf": [b"%PDF-"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".webp": [b"RIFF"],
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\-]+")


def get_extension(filename: str | None) -> str:
    """Lấy extension đã chuẩn hóa (lowercase) từ tên file người dùng gửi lên."""
    if not filename:
        raise InvalidFileError("File không có tên hợp lệ.")
    return Path(filename).suffix.lower()


def validate_extension(filename: str | None) -> str:
    ext = get_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidFileError(
            f"Định dạng '{ext or '(không rõ)'}' không được hỗ trợ. "
            "Chỉ chấp nhận PDF, PNG, JPG, JPEG, WEBP."
        )
    return ext


def validate_content(data: bytes, ext: str, max_size_bytes: int) -> None:
    """Kiểm tra file rỗng, dung lượng và magic bytes khớp với extension."""
    if not data:
        raise InvalidFileError("File rỗng, không có nội dung.")
    if len(data) > max_size_bytes:
        raise FileTooLargeError(
            f"File vượt quá giới hạn {max_size_bytes // (1024 * 1024)} MB."
        )
    signatures = _MAGIC_SIGNATURES.get(ext, [])
    if signatures and not any(data.startswith(sig) for sig in signatures):
        raise InvalidFileError(
            "Nội dung file không khớp với định dạng khai báo. File có thể bị hỏng."
        )


def safe_filename(filename: str | None, fallback_ext: str = "") -> str:
    """Sinh tên file an toàn: UUID + extension đã kiểm tra, chống path traversal."""
    ext = ""
    if filename:
        candidate = Path(filename).suffix.lower()
        if candidate in ALLOWED_EXTENSIONS:
            ext = candidate
    if not ext:
        ext = fallback_ext
    return f"{uuid.uuid4().hex}{ext}"


def sanitize_display_name(filename: str | None, default: str = "document") -> str:
    """Làm sạch tên file để hiển thị/đặt tên file kết quả (không dùng làm đường dẫn)."""
    if not filename:
        return default
    stem = Path(filename).stem
    cleaned = _SAFE_NAME_RE.sub("_", stem).strip("._-")
    return cleaned[:80] or default


def resolve_inside(directory: Path, name: str) -> Path:
    """Ghép tên file vào thư mục và bảo đảm kết quả không thoát ra ngoài thư mục."""
    target = (directory / name).resolve()
    if not str(target).startswith(str(directory.resolve())):
        raise InvalidFileError("Tên file không hợp lệ.")
    return target
