"""Test vòng đời job."""

import pytest

from app.core.exceptions import JobNotFoundError
from app.services.job_service import JobStatus, JobStore


def test_job_lifecycle():
    store = JobStore()
    job = store.create()
    assert job.status == JobStatus.queued
    assert job.progress == 0

    store.update(job.job_id, status=JobStatus.processing, progress=40,
                 current_step="Đang phân tích trang 2/5")
    fetched = store.get(job.job_id)
    assert fetched.status == JobStatus.processing
    assert fetched.progress == 40
    assert "2/5" in fetched.current_step

    store.update(job.job_id, status=JobStatus.completed, progress=100)
    assert store.get(job.job_id).status == JobStatus.completed


def test_progress_clamped():
    store = JobStore()
    job = store.create()
    store.update(job.job_id, progress=250)
    assert store.get(job.job_id).progress == 100
    store.update(job.job_id, progress=-5)
    assert store.get(job.job_id).progress == 0


def test_missing_job_raises():
    store = JobStore()
    with pytest.raises(JobNotFoundError):
        store.get("khong-ton-tai")


def test_failed_job_keeps_error():
    store = JobStore()
    job = store.create()
    store.update(job.job_id, status=JobStatus.failed, error="File PDF bị lỗi.")
    fetched = store.get(job.job_id)
    assert fetched.status == JobStatus.failed
    assert fetched.error == "File PDF bị lỗi."


def test_cleanup_expired(tmp_path):
    store = JobStore(retention_hours=0)
    job = store.create()
    output = tmp_path / "result.docx"
    output.write_bytes(b"PK fake")
    store.update(job.job_id, output_file=output)

    removed = store.cleanup_expired()
    assert removed == 1
    assert not output.exists()
    with pytest.raises(JobNotFoundError):
        store.get(job.job_id)
