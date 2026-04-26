"""
Tests for food log CRUD endpoints.
"""
import pytest
from datetime import date


@pytest.mark.asyncio
async def test_create_food_log(client, test_user):
    resp = await client.post(
        f"/users/{test_user.id}/food-logs",
        json={
            "log_date": "2026-04-26",
            "meal_type": "lunch",
            "food_name": "Grilled chicken breast",
            "serving_amount": 1.0,
            "serving_unit": "serving",
            "calories": 320.0,
            "protein_g": 42.0,
            "carbs_g": 0.0,
            "fat_g": 8.0,
            "source": "gemini",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "food_log_id" in data
    assert "upload_job_id" in data


@pytest.mark.asyncio
async def test_list_food_logs_empty(client, test_user):
    resp = await client.get(f"/users/{test_user.id}/food-logs")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_food_logs_returns_created(client, test_user):
    await client.post(
        f"/users/{test_user.id}/food-logs",
        json={
            "log_date": "2026-04-26",
            "food_name": "Oatmeal",
            "calories": 150.0,
            "meal_type": "breakfast",
        },
    )
    resp = await client.get(f"/users/{test_user.id}/food-logs")
    assert resp.status_code == 200
    logs = resp.json()
    assert len(logs) == 1
    assert logs[0]["food_name"] == "Oatmeal"


@pytest.mark.asyncio
async def test_get_food_log_by_id(client, test_user):
    create = await client.post(
        f"/users/{test_user.id}/food-logs",
        json={"log_date": "2026-04-26", "food_name": "Banana", "calories": 90.0},
    )
    log_id = create.json()["food_log_id"]

    resp = await client.get(f"/users/{test_user.id}/food-logs/{log_id}")
    assert resp.status_code == 200
    assert resp.json()["food_name"] == "Banana"


@pytest.mark.asyncio
async def test_delete_food_log(client, test_user):
    create = await client.post(
        f"/users/{test_user.id}/food-logs",
        json={"log_date": "2026-04-26", "food_name": "Toast", "calories": 80.0},
    )
    log_id = create.json()["food_log_id"]

    del_resp = await client.delete(f"/users/{test_user.id}/food-logs/{log_id}")
    assert del_resp.status_code == 204

    get_resp = await client.get(f"/users/{test_user.id}/food-logs/{log_id}")
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_food_log_unknown_user(client):
    resp = await client.get("/users/nonexistent-id/food-logs")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_food_log_creates_pending_job(client, test_user, db_session):
    from sqlalchemy import select
    from app.models.upload_job import UploadJob, JobStatus

    await client.post(
        f"/users/{test_user.id}/food-logs",
        json={"log_date": "2026-04-26", "food_name": "Apple", "calories": 70.0},
    )

    result = await db_session.execute(
        select(UploadJob).where(UploadJob.user_id == test_user.id)
    )
    jobs = result.scalars().all()
    assert len(jobs) == 1
    assert jobs[0].status == JobStatus.pending
