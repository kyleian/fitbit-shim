"""
Background retry worker — runs as an asyncio task alongside the FastAPI app.

Every WORKER_POLL_INTERVAL_SECONDS it queries for jobs that are:
  - status = 'pending'  (new, not yet attempted)
  - status = 'failed' AND next_attempt_at <= now  (due for retry)

Each eligible job is attempted via the uploader service.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select, or_, and_

from app.config import get_settings
from app.db.session import AsyncSessionLocal
from app.models.upload_job import UploadJob, JobStatus
from app.services.uploader import attempt_upload

logger = logging.getLogger(__name__)
settings = get_settings()


async def _run_cycle() -> None:
    async with AsyncSessionLocal() as db:
        now = datetime.now(tz=timezone.utc)

        result = await db.execute(
            select(UploadJob).where(
                or_(
                    UploadJob.status == JobStatus.pending,
                    and_(
                        UploadJob.status == JobStatus.failed,
                        UploadJob.next_attempt_at <= now,
                    ),
                )
            ).limit(50)   # process in batches of 50
        )
        jobs = result.scalars().all()

        if not jobs:
            return

        logger.info("Worker: processing %d job(s)", len(jobs))
        for job in jobs:
            try:
                updated = await attempt_upload(job.id, db)
                logger.info(
                    "Job %s → %s (retries=%d)", job.id, updated.status, updated.retry_count
                )
            except Exception as exc:
                logger.exception("Unexpected error processing job %s: %s", job.id, exc)


async def run_worker() -> None:
    """Infinite loop — runs until the application shuts down."""
    logger.info("Retry worker started (poll interval: %ds)", settings.worker_poll_interval_seconds)
    while True:
        try:
            await _run_cycle()
        except Exception as exc:
            logger.exception("Worker cycle error: %s", exc)
        await asyncio.sleep(settings.worker_poll_interval_seconds)
