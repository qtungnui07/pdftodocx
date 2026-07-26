"""Điều phối pipeline: đọc file -> Gemini phân tích -> sinh DOCX -> lưu kết quả."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings
from app.core.exceptions import AppError, InvalidFileError
from app.docx.builder import DocxBuilder
from app.docx.math_converter import MathToWordConverter
from app.models.document import DocumentResult
from app.services import image_service, pdf_service
from app.services.gemini_service import GeminiService
from app.services.job_service import JobStatus, JobStore

logger = logging.getLogger(__name__)


@dataclass
class ConvertOptions:
    keep_page_breaks: bool = True
    preserve_images: bool = True
    debug_json: bool = False
    use_pdf_text_layer: bool = True
    compact: bool = False
    gemini_model: str | None = None


@dataclass
class PageInput:
    page_number: int
    image_png: bytes
    text_layer: str | None
    width: int
    height: int


class DocumentService:
    """Xử lý một job chuyển đổi từ đầu đến cuối."""

    def __init__(
        self,
        settings: Settings,
        job_store: JobStore,
        gemini_factory=None,
    ):
        self.settings = settings
        self.jobs = job_store
        # Cho phép inject factory trong test để mock Gemini.
        self._gemini_factory = gemini_factory or (
            lambda model: GeminiService(
                api_key=settings.gemini_api_key,
                model=model or settings.gemini_model,
            )
        )

    # ------------------------------------------------------------------
    def load_pages(
        self, files: list[tuple[str, Path]], options: ConvertOptions
    ) -> list[PageInput]:
        """Đọc các file đã lưu (ext, path) thành danh sách trang chuẩn hóa."""
        pages: list[PageInput] = []
        for ext, path in files:
            data = path.read_bytes()
            if ext == ".pdf":
                pdf_pages = pdf_service.extract_pages(
                    data,
                    max_pages=self.settings.max_pages,
                    dpi=self.settings.pdf_render_dpi,
                    use_text_layer=options.use_pdf_text_layer,
                )
                for p in pdf_pages:
                    pages.append(
                        PageInput(
                            page_number=len(pages) + 1,
                            image_png=p.image_png,
                            text_layer=p.text_layer,
                            width=p.width_px,
                            height=p.height_px,
                        )
                    )
            else:
                try:
                    png, width, height = image_service.preprocess_image(data)
                except Exception as exc:
                    raise InvalidFileError(
                        f"Không đọc được ảnh '{path.name}'.", detail=str(exc)
                    ) from exc
                pages.append(
                    PageInput(
                        page_number=len(pages) + 1,
                        image_png=png,
                        text_layer=None,
                        width=width,
                        height=height,
                    )
                )
        if not pages:
            raise InvalidFileError("Không có trang nào để xử lý.")
        if len(pages) > self.settings.max_pages:
            raise InvalidFileError(
                f"Tổng số trang ({len(pages)}) vượt quá giới hạn {self.settings.max_pages}."
            )
        return pages

    # ------------------------------------------------------------------
    def process_job(
        self,
        job_id: str,
        files: list[tuple[str, Path]],
        options: ConvertOptions,
        output_basename: str = "document",
    ) -> None:
        """Chạy toàn bộ pipeline cho một job. Được gọi trong background task."""
        try:
            self._run_pipeline(job_id, files, options, output_basename)
        except AppError as exc:
            logger.error("Job %s thất bại: %s (%s)", job_id, exc.user_message, exc.detail)
            self.jobs.update(
                job_id,
                status=JobStatus.failed,
                current_step="Thất bại",
                error=exc.user_message,
            )
        except Exception:
            logger.exception("Job %s gặp lỗi không xác định.", job_id)
            self.jobs.update(
                job_id,
                status=JobStatus.failed,
                current_step="Thất bại",
                error="Đã xảy ra lỗi không xác định khi xử lý tài liệu.",
            )
        finally:
            self._cleanup_files(files)

    def _run_pipeline(
        self,
        job_id: str,
        files: list[tuple[str, Path]],
        options: ConvertOptions,
        output_basename: str,
    ) -> None:
        update = self.jobs.update
        update(job_id, status=JobStatus.processing, progress=5,
               current_step="Đang đọc và render trang")

        pages = self.load_pages(files, options)
        total = len(pages)
        update(job_id, progress=15, current_step=f"Đã chuẩn bị {total} trang")

        gemini = self._gemini_factory(options.gemini_model)

        page_results = []
        for i, page in enumerate(pages):
            update(
                job_id,
                progress=15 + int(70 * i / total),
                current_step=f"Đang phân tích trang {i + 1}/{total}",
            )
            result = gemini.analyze_page(
                page.image_png,
                page.page_number,
                text_layer=page.text_layer,
                width=page.width,
                height=page.height,
            )
            page_results.append(result)

        document = DocumentResult(language="vi", pages=page_results)

        update(job_id, progress=88, current_step="Đang tạo file DOCX")
        builder = DocxBuilder(
            keep_page_breaks=options.keep_page_breaks,
            preserve_images=options.preserve_images,
            compact=options.compact,
            math_converter=MathToWordConverter(self.settings.mml2omml_xsl_path),
        )
        page_images = {p.page_number: p.image_png for p in pages}
        doc = builder.build(document, page_images)
        document.warnings.extend(builder.warnings)

        output_file = self.settings.output_path / f"{job_id}.docx"
        builder.save(doc, output_file)

        if options.debug_json or self.settings.debug:
            debug_dir = self.settings.output_path / "debug"
            debug_dir.mkdir(parents=True, exist_ok=True)
            debug_file = debug_dir / f"{job_id}.json"
            debug_file.write_text(
                json.dumps(document.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        update(
            job_id,
            status=JobStatus.completed,
            progress=100,
            current_step="Hoàn thành",
            output_file=output_file,
            output_name=f"{output_basename}.docx",
        )
        logger.info("Job %s hoàn thành: %s", job_id, output_file)

    @staticmethod
    def _cleanup_files(files: list[tuple[str, Path]]) -> None:
        """Xóa file upload tạm sau khi xử lý xong."""
        for _, path in files:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Không xóa được file tạm: %s", path)
