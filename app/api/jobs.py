"""
Upload job management endpoints.

GET  /users/{user_id}/upload-jobs                   — list all jobs for a user
GET  /users/{user_id}/upload-jobs/{job_id}          — single job detail
POST /users/{user_id}/upload-jobs/{job_id}/retry    — manually trigger a retry
GET  /users/{user_id}/upload-jobs/dead              — list dead (exhausted) jobs
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.upload_job import UploadJob, JobStatus
from app.models.user import User
from app.services.uploader import attempt_upload

router = APIRouter(prefix="/users/{user_id}/upload-jobs", tags=["jobs"])


class JobOut(BaseModel):
    id: str
    food_log_id: str
    status: str
    retry_count: int
    fitbit_log_id: str | None
    last_error: str | None

    class Config:
        from_attributes = True


async def _require_user(user_id: str, db: AsyncSession) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("", response_model=list[JobOut])
async def list_jobs(user_id: str, db: AsyncSession = Depends(get_db)):
    await _require_user(user_id, db)
    result = await db.execute(
        select(UploadJob).where(UploadJob.user_id == user_id).order_by(UploadJob.created_at.desc())
    )
    return result.scalars().all()


@router.get("/dead", response_model=list[JobOut])
async def list_dead_jobs(user_id: str, db: AsyncSession = Depends(get_db)):
    await _require_user(user_id, db)
    result = await db.execute(
        select(UploadJob).where(
            UploadJob.user_id == user_id,
            UploadJob.status == JobStatus.dead,
        )
    )
    return result.scalars().all()


@router.get("/{job_id}", response_model=JobOut)
async def get_job(user_id: str, job_id: str, db: AsyncSession = Depends(get_db)):
    await _require_user(user_id, db)
    result = await db.execute(
        select(UploadJob).where(UploadJob.id == job_id, UploadJob.user_id == user_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/retry", response_model=JobOut)
async def retry_job(
    user_id: str,
    job_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Manually reset and retry a failed or dead upload job.
    The retry runs in the background; the response reflects the job at dispatch time.
    """
    await _require_user(user_id, db)
    result = await db.execute(
        select(UploadJob).where(UploadJob.id == job_id, UploadJob.user_id == user_id)
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status == JobStatus.success:
        raise HTTPException(status_code=400, detail="Job already succeeded")

    # Reset for retry
    job.status = JobStatus.pending
    job.retry_count = 0
    job.next_attempt_at = None
    db.add(job)
    await db.commit()

    background_tasks.add_task(attempt_upload, job_id, db)
    return job
