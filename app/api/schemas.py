"""Schema request/response của REST API."""

from pydantic import BaseModel

from app.services.job_service import Job, JobStatus


class ConvertResponse(BaseModel):
    job_id: str
    status: JobStatus


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int
    current_step: str
    download_url: str | None = None
    error: str | None = None

    @classmethod
    def from_job(cls, job: Job) -> "JobStatusResponse":
        download_url = (
            f"/api/jobs/{job.job_id}/download"
            if job.status == JobStatus.completed
            else None
        )
        return cls(
            job_id=job.job_id,
            status=job.status,
            progress=job.progress,
            current_step=job.current_step,
            download_url=download_url,
            error=job.error,
        )


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    gemini_configured: bool
