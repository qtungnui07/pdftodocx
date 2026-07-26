"""Quản lý job xử lý trong bộ nhớ (interface đủ đơn giản để thay bằng Redis/Celery sau)."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from app.core.exceptions import JobNotFoundError


class JobStatus(str, Enum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


@dataclass
class Job:
    job_id: str
    status: JobStatus = JobStatus.queued
    progress: int = 0
    current_step: str = "Đang chờ xử lý"
    output_file: Path | None = None
    output_name: str = "output.docx"
    error: str | None = None
    created_at: float = field(default_factory=time.time)


class JobStore:
    """Kho job in-memory, thread-safe. Có thể thay bằng backend khác cùng interface."""

    def __init__(self, retention_hours: int = 24):
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._retention_seconds = retention_hours * 3600

    def create(self) -> Job:
        job = Job(job_id=uuid.uuid4().hex)
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError()
        return job

    def update(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        progress: int | None = None,
        current_step: str | None = None,
        output_file: Path | None = None,
        output_name: str | None = None,
        error: str | None = None,
    ) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise JobNotFoundError()
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress = max(0, min(100, progress))
            if current_step is not None:
                job.current_step = current_step
            if output_file is not None:
                job.output_file = output_file
            if output_name is not None:
                job.output_name = output_name
            if error is not None:
                job.error = error
            return job

    def cleanup_expired(self) -> int:
        """Xóa job (và file kết quả) quá thời gian lưu trữ. Trả về số job đã xóa."""
        now = time.time()
        removed = 0
        with self._lock:
            expired = [
                job_id
                for job_id, job in self._jobs.items()
                if now - job.created_at >= self._retention_seconds
            ]
            for job_id in expired:
                job = self._jobs.pop(job_id)
                removed += 1
                if job.output_file is not None:
                    try:
                        job.output_file.unlink(missing_ok=True)
                    except OSError:
                        pass
        return removed
