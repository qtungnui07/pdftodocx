"""Test validate file upload và chống path traversal."""

import pytest

from app.core import security
from app.core.exceptions import FileTooLargeError, InvalidFileError

PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"0" * 100


def test_validate_extension_accepts_supported():
    for name in ["a.pdf", "b.PNG", "c.jpg", "d.JPEG", "e.webp"]:
        assert security.validate_extension(name) in security.ALLOWED_EXTENSIONS


def test_validate_extension_rejects_unsupported():
    for name in ["script.exe", "doc.docx", "archive.zip", "noext", None]:
        with pytest.raises(InvalidFileError):
            security.validate_extension(name)


def test_validate_content_rejects_empty():
    with pytest.raises(InvalidFileError):
        security.validate_content(b"", ".png", 1024)


def test_validate_content_rejects_too_large():
    with pytest.raises(FileTooLargeError):
        security.validate_content(PNG_MAGIC, ".png", max_size_bytes=10)


def test_validate_content_rejects_wrong_magic():
    with pytest.raises(InvalidFileError):
        security.validate_content(b"MZ\x90\x00 not an image", ".png", 1024)


def test_validate_content_accepts_valid_png():
    security.validate_content(PNG_MAGIC, ".png", 1024)


def test_safe_filename_strips_path_traversal():
    name = security.safe_filename("../../../etc/passwd.png")
    assert "/" not in name and "\\" not in name and ".." not in name
    assert name.endswith(".png")


def test_safe_filename_unique():
    assert security.safe_filename("a.pdf") != security.safe_filename("a.pdf")


def test_sanitize_display_name():
    assert security.sanitize_display_name("đề thi/../toán 2024.pdf") != ""
    assert "/" not in security.sanitize_display_name("a/b/c.pdf")
    assert security.sanitize_display_name(None) == "document"


def test_resolve_inside_blocks_escape(tmp_path):
    with pytest.raises(InvalidFileError):
        security.resolve_inside(tmp_path, "..\\evil.docx")
    target = security.resolve_inside(tmp_path, "ok.docx")
    assert target.parent == tmp_path
