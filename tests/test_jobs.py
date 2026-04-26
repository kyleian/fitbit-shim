"""
Tests for upload job endpoints and the uploader service retry logic.
"""
import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from app.models.upload_job import UploadJob, JobStatus
from app.models.nutrition import FoodLog


async def _create_log_and_job(client, db_session, test_user):
    """Helper: create a food log (which auto-creates a pending job)."""
    resp = await client.post(
        f"/users/{test_user.id}/food-logs",
        json={"log_date": "2026-04-26", "food_name": "Test food", "calories": 100.0},
    )
    return resp.json()["food_log_id"], resp.json()["upload_job_id"]


@pytest.mark.asyncio
async def test_list_jobs(client, test_user, db_session):
    await _create_log_and_job(client, db_session, test_user)
    resp = await client.get(f"/users/{test_user.id}/upload-jobs")
    assert resp.status_code == 200
    jobs = resp.json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "pending"


@pytest.mark.asyncio
async def test_get_job(client, test_user, db_session):
    _, job_id = await _create_log_and_job(client, db_session, test_user)
    resp = await client.get(f"/users/{test_user.id}/upload-jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == job_id


@pytest.mark.asyncio
async def test_list_dead_jobs_empty(client, test_user, db_session):
    await _create_log_and_job(client, db_session, test_user)
    resp = await client.get(f"/users/{test_user.id}/upload-jobs/dead")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_retry_already_succeeded_job(client, test_user, db_session):
    """Retrying a successful job should return 400."""
    _, job_id = await _create_log_and_job(client, db_session, test_user)

    # Force job to success
    result = await db_session.execute(select(UploadJob).where(UploadJob.id == job_id))
    job = result.scalar_one()
    job.status = JobStatus.success
    db_session.add(job)
    await db_session.commit()

    resp = await client.post(f"/users/{test_user.id}/upload-jobs/{job_id}/retry")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_retry_dead_job_resets_and_enqueues(client, test_user, db_session):
    """Retrying a dead job resets retry_count and sets status to pending."""
    _, job_id = await _create_log_and_job(client, db_session, test_user)

    result = await db_session.execute(select(UploadJob).where(UploadJob.id == job_id))
    job = result.scalar_one()
    job.status = JobStatus.dead
    job.retry_count = 5
    db_session.add(job)
    await db_session.commit()

    resp = await client.post(f"/users/{test_user.id}/upload-jobs/{job_id}/retry")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"
    assert resp.json()["retry_count"] == 0


# ── Uploader service unit tests ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_uploader_success(db_session, test_user):
    """A successful Fitbit response marks the job as success."""
    from app.services.uploader import attempt_upload

    log = FoodLog(
        user_id=test_user.id,
        log_date=datetime.utcnow().date(),
        food_name="Test burger",
        calories=500.0,
        meal_type="lunch",
    )
    db_session.add(log)
    await db_session.flush()

    job = UploadJob(food_log_id=log.id, user_id=test_user.id)
    db_session.add(job)
    await db_session.commit()

    mock_response = {"foodLog": {"logId": 99999}}
    with patch("app.services.uploader.fitbit_client.upload_food_log", new_callable=AsyncMock) as mock_upload:
        mock_upload.return_value = mock_response
        updated = await attempt_upload(job.id, db_session)

    assert updated.status == JobStatus.success
    assert updated.fitbit_log_id == "99999"
    assert updated.retry_count == 0


@pytest.mark.asyncio
async def test_uploader_http_error_marks_failed(db_session, test_user):
    """A Fitbit HTTP error increments retry count and marks job failed."""
    import httpx
    from app.services.uploader import attempt_upload

    log = FoodLog(
        user_id=test_user.id,
        log_date=datetime.utcnow().date(),
        food_name="Bad food",
        calories=100.0,
    )
    db_session.add(log)
    await db_session.flush()

    job = UploadJob(food_log_id=log.id, user_id=test_user.id)
    db_session.add(job)
    await db_session.commit()

    mock_request = httpx.Request("POST", "https://api.fitbit.com")
    mock_resp = httpx.Response(429, request=mock_request, text="Rate limited")

    with patch("app.services.uploader.fitbit_client.upload_food_log", new_callable=AsyncMock) as mock_upload:
        mock_upload.side_effect = httpx.HTTPStatusError("Rate limited", request=mock_request, response=mock_resp)
        updated = await attempt_upload(job.id, db_session)

    assert updated.status == JobStatus.failed
    assert updated.retry_count == 1
    assert "429" in updated.last_error


@pytest.mark.asyncio
async def test_uploader_exhausted_retries_marks_dead(db_session, test_user):
    """After max retries the job becomes dead."""
    from app.services.uploader import attempt_upload
    from app.config import get_settings
    import httpx

    settings = get_settings()

    log = FoodLog(
        user_id=test_user.id,
        log_date=datetime.utcnow().date(),
        food_name="Cursed pizza",
        calories=800.0,
    )
    db_session.add(log)
    await db_session.flush()

    # Start at one retry before the limit
    job = UploadJob(
        food_log_id=log.id,
        user_id=test_user.id,
        retry_count=settings.upload_max_retries - 1,
    )
    db_session.add(job)
    await db_session.commit()

    mock_request = httpx.Request("POST", "https://api.fitbit.com")
    mock_resp = httpx.Response(500, request=mock_request, text="Server error")

    with patch("app.services.uploader.fitbit_client.upload_food_log", new_callable=AsyncMock) as mock_upload:
        mock_upload.side_effect = httpx.HTTPStatusError("Server error", request=mock_request, response=mock_resp)
        updated = await attempt_upload(job.id, db_session)

    assert updated.status == JobStatus.dead


@pytest.mark.asyncio
async def test_exponential_backoff_increases(db_session, test_user):
    """next_attempt_at should increase with each retry."""
    from app.services.uploader import attempt_upload
    import httpx

    log = FoodLog(
        user_id=test_user.id,
        log_date=datetime.utcnow().date(),
        food_name="Flaky food",
        calories=200.0,
    )
    db_session.add(log)
    await db_session.flush()

    job = UploadJob(food_log_id=log.id, user_id=test_user.id, retry_count=0)
    db_session.add(job)
    await db_session.commit()

    mock_request = httpx.Request("POST", "https://api.fitbit.com")
    mock_resp = httpx.Response(503, request=mock_request, text="Unavailable")

    previous_delta = timedelta(seconds=0)
    for _ in range(3):
        with patch("app.services.uploader.fitbit_client.upload_food_log", new_callable=AsyncMock) as m:
            m.side_effect = httpx.HTTPStatusError("err", request=mock_request, response=mock_resp)
            updated = await attempt_upload(job.id, db_session)

        assert updated.next_attempt_at is not None
        delta = updated.next_attempt_at - datetime.now(tz=timezone.utc)
        assert delta > previous_delta
        previous_delta = delta

        # reset to failed for next iteration
        await db_session.refresh(job)
