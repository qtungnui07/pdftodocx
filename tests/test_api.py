"""Test API end-to-end với Gemini được mock (không gọi API thật)."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.models.document import BlockType, Choice, DocumentBlock, PageResult
from app.services.document_service import DocumentService


class FakeGemini:
    """Giả lập GeminiService: trả kết quả cố định, không gọi mạng."""

    def analyze_page(self, image_png, page_number, *, text_layer=None,
                     width=None, height=None):
        return PageResult(
            page_number=page_number,
            width=width,
            height=height,
            blocks=[
                DocumentBlock(type=BlockType.heading, order=0,
                              text="ĐỀ KIỂM TRA", level=1),
                DocumentBlock(
                    type=BlockType.question,
                    order=1,
                    text="Câu 1. Một cộng một bằng mấy?",
                    choices=[Choice(label="A", text="1"), Choice(label="B", text="2")],
                ),
            ],
        )


@pytest.fixture
def client(tmp_path, monkeypatch):
    import app.api.routes as routes
    import main

    settings = Settings(
        gemini_api_key="test-key-khong-goi-that",
        upload_dir=str(tmp_path / "uploads"),
        output_dir=str(tmp_path / "outputs"),
        temp_dir=str(tmp_path / "temp"),
        debug=True,
    )
    monkeypatch.setattr(routes, "get_settings", lambda: settings)
    monkeypatch.setattr(
        routes,
        "get_document_service",
        lambda: DocumentService(
            settings, routes.job_store, gemini_factory=lambda model: FakeGemini()
        ),
    )
    return TestClient(main.app)


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["gemini_configured"] is True


def test_index_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "PDF/Image to Editable DOCX" in res.text


def test_unknown_job_returns_404(client):
    res = client.get("/api/jobs/khong-ton-tai")
    assert res.status_code == 404
    assert "error" in res.json()


def test_convert_rejects_bad_extension(client):
    res = client.post(
        "/api/convert",
        files=[("files", ("virus.exe", b"MZ...", "application/octet-stream"))],
    )
    assert res.status_code == 400


def test_convert_rejects_empty_file(client):
    res = client.post(
        "/api/convert",
        files=[("files", ("blank.png", b"", "image/png"))],
    )
    assert res.status_code == 400


def test_full_convert_flow_with_mocked_gemini(client, sample_image_bytes):
    res = client.post(
        "/api/convert",
        files=[("files", ("de_thi.png", sample_image_bytes, "image/png"))],
        data={"keep_page_breaks": "true", "preserve_images": "true"},
    )
    assert res.status_code == 200, res.text
    job_id = res.json()["job_id"]

    # TestClient chạy background task đồng bộ nên job đã xong khi truy vấn.
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "completed", status
    assert status["progress"] == 100
    assert status["download_url"]

    download = client.get(status["download_url"])
    assert download.status_code == 200
    assert download.content[:2] == b"PK"  # File DOCX (zip) hợp lệ.
    assert "de_thi" in download.headers.get("content-disposition", "")


def test_convert_pdf_flow(client, text_pdf_bytes):
    res = client.post(
        "/api/convert",
        files=[("files", ("tai_lieu.pdf", text_pdf_bytes, "application/pdf"))],
    )
    assert res.status_code == 200, res.text
    job_id = res.json()["job_id"]
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "completed", status
