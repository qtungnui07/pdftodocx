"""Cấu hình ứng dụng đọc từ biến môi trường / file .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    max_file_size_mb: int = 50
    max_pages: int = 100
    pdf_render_dpi: int = 220

    upload_dir: str = "uploads"
    output_dir: str = "outputs"
    temp_dir: str = "temp"

    debug: bool = True
    keep_page_breaks: bool = True
    preserve_images: bool = True
    use_pdf_text_layer: bool = True

    mml2omml_xsl_path: str = ""
    job_retention_hours: int = 24

    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        return self._resolve(self.upload_dir)

    @property
    def output_path(self) -> Path:
        return self._resolve(self.output_dir)

    @property
    def temp_path(self) -> Path:
        return self._resolve(self.temp_dir)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def _resolve(self, value: str) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
