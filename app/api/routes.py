"""Các endpoint FastAPI: giao diện web, convert, trạng thái job, tải kết quả."""

import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app import __version__
from app.api.schemas import ConvertResponse, HealthResponse, JobStatusResponse
from app.config import get_settings
from app.core import security
from app.core.exceptions import AppError, InvalidFileError, JobNotFoundError
from app.services.document_service import ConvertOptions, DocumentService
from app.services.job_service import JobStatus, JobStore

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

# Singleton ở mức module — đủ cho bản đầu; thay bằng Redis/Celery qua cùng interface.
job_store = JobStore(retention_hours=get_settings().job_retention_hours)


def get_document_service() -> DocumentService:
    return DocumentService(get_settings(), job_store)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html")


@router.get("/health", response_model=HealthResponse)
async def health():
    settings = get_settings()
    return HealthResponse(
        status="ok",
        version=__version__,
        gemini_configured=bool(settings.gemini_api_key),
    )


@router.post("/api/convert", response_model=ConvertResponse)
async def convert(
    background_tasks: BackgroundTasks,
    files: list[UploadFile],
    keep_page_breaks: bool = Form(True),
    preserve_images: bool = Form(True),
    debug_json: bool = Form(False),
    use_pdf_text_layer: bool = Form(True),
    compact: bool = Form(False),
    gemini_model: str = Form(""),
):
    settings = get_settings()
    job_store.cleanup_expired()

    if not files:
        raise InvalidFileError("Chưa chọn file nào.")

    # PDF chỉ được gửi một mình; ảnh có thể gửi nhiều.
    extensions = [security.validate_extension(f.filename) for f in files]
    if ".pdf" in extensions and len(files) > 1:
        raise InvalidFileError("Chỉ được tải lên MỘT file PDF, hoặc nhiều file ảnh.")

    saved: list[tuple[str, Path]] = []
    total_size = 0
    try:
        for upload, ext in zip(files, extensions):
            data = await upload.read()
            total_size += len(data)
            if total_size > settings.max_file_size_bytes:
                raise InvalidFileError(
                    f"Tổng dung lượng vượt quá {settings.max_file_size_mb} MB."
                )
            security.validate_content(data, ext, settings.max_file_size_bytes)
            name = security.safe_filename(upload.filename, fallback_ext=ext)
            target = security.resolve_inside(settings.upload_path, name)
            target.write_bytes(data)
            saved.append((ext, target))
    except Exception:
        for _, path in saved:
            path.unlink(missing_ok=True)
        raise

    options = ConvertOptions(
        keep_page_breaks=keep_page_breaks,
        preserve_images=preserve_images,
        debug_json=debug_json,
        use_pdf_text_layer=use_pdf_text_layer,
        compact=compact,
        gemini_model=gemini_model.strip() or None,
    )
    output_basename = security.sanitize_display_name(files[0].filename)

    job = job_store.create()
    service = get_document_service()
    background_tasks.add_task(
        service.process_job, job.job_id, saved, options, output_basename
    )
    return ConvertResponse(job_id=job.job_id, status=JobStatus.queued)


@router.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def job_status(job_id: str):
    job = job_store.get(job_id)
    return JobStatusResponse.from_job(job)


@router.get("/api/jobs/{job_id}/download")
async def download(job_id: str):
    job = job_store.get(job_id)
    if job.status != JobStatus.completed or job.output_file is None:
        return JSONResponse(
            status_code=409,
            content={"error": "Công việc chưa hoàn thành, chưa có file để tải."},
        )
    if not job.output_file.is_file():
        return JSONResponse(
            status_code=410,
            content={"error": "File kết quả đã bị xóa (quá thời gian lưu trữ)."},
        )
    return FileResponse(
        path=job.output_file,
        filename=job.output_name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def register_exception_handlers(app) -> None:
    """Chuyển exception nghiệp vụ thành JSON lỗi tiếng Việt, không lộ stack trace."""

    @app.exception_handler(JobNotFoundError)
    async def _job_not_found(request: Request, exc: JobNotFoundError):
        return JSONResponse(status_code=404, content={"error": exc.user_message})

    @app.exception_handler(InvalidFileError)
    async def _invalid_file(request: Request, exc: InvalidFileError):
        return JSONResponse(status_code=400, content={"error": exc.user_message})

    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(status_code=500, content={"error": exc.user_message})

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        logger.exception("Lỗi không xác định: %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={"error": "Đã xảy ra lỗi không xác định. Vui lòng thử lại."},
        )
