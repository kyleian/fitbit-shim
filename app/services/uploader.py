"""
Uploader service — single-job upload logic used by both the API (on-demand)
and the background retry worker.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import httpx

from app.config import get_settings
from app.models.upload_job import UploadJob, JobStatus
from app.models.user import User
from app.services import fitbit as fitbit_client

settings = get_settings()


def _next_attempt_delta(retry_count: int) -> timedelta:
    """Exponential backoff: 2^n seconds, capped at 1 hour."""
    seconds = min(settings.upload_retry_backoff_base ** retry_count, 3600)
    return timedelta(seconds=seconds)


async def attempt_upload(job_id: str, db: AsyncSession) -> UploadJob:
    """
    Try to upload the food log associated with *job_id*.
    Updates job status in-place and returns the updated job.
    """
    result = await db.execute(
        select(UploadJob).where(UploadJob.id == job_id)
    )
    job = result.scalar_one()

    # Load related objects
    user_result = await db.execute(select(User).where(User.id == job.user_id))
    user = user_result.scalar_one()

    job.status = JobStatus.running
    job.updated_at = datetime.utcnow()
    db.add(job)
    await db.commit()

    try:
        response = await fitbit_client.upload_food_log(job.food_log, user, db)
        job.fitbit_log_id = str(response.get("foodLog", {}).get("logId", ""))
        job.status = JobStatus.success
        job.last_error = None

    except httpx.HTTPStatusError as exc:
        job.last_error = f"HTTP {exc.response.status_code}: {exc.response.text[:512]}"
        _mark_failed_or_dead(job)

    except Exception as exc:
        job.last_error = str(exc)[:512]
        _mark_failed_or_dead(job)

    job.updated_at = datetime.utcnow()
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


def _mark_failed_or_dead(job: UploadJob) -> None:
    job.retry_count += 1
    if job.retry_count >= settings.upload_max_retries:
        job.status = JobStatus.dead
    else:
        job.status = JobStatus.failed
        job.next_attempt_at = datetime.now(tz=timezone.utc) + _next_attempt_delta(job.retry_count)
