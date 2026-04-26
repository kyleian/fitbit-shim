"""
Nutrition endpoints.

POST /users/{user_id}/food-logs          — save a food log + enqueue upload
GET  /users/{user_id}/food-logs          — list all saved logs
GET  /users/{user_id}/food-logs/{log_id} — get single log
DELETE /users/{user_id}/food-logs/{log_id}

The POST body follows an Open mHealth-inspired schema.  Fields map directly to
the FoodLog model columns.  Extra fields are stored in raw_payload.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.nutrition import FoodLog
from app.models.upload_job import UploadJob, JobStatus
from app.models.user import User

router = APIRouter(prefix="/users/{user_id}/food-logs", tags=["nutrition"])


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class FoodLogCreate(BaseModel):
    log_date: date
    meal_type: str | None = Field(None, examples=["breakfast", "lunch", "dinner", "snack", "anytime"])
    food_name: str
    serving_amount: float | None = None
    serving_unit: str | None = None
    calories: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    protein_g: float | None = None
    fiber_g: float | None = None
    sodium_mg: float | None = None
    source: str | None = "gemini"
    extra: dict[str, Any] | None = Field(None, description="Any additional Gemini fields")


class FoodLogOut(BaseModel):
    id: str
    log_date: date
    meal_type: str | None
    food_name: str
    calories: float | None
    carbs_g: float | None
    fat_g: float | None
    protein_g: float | None
    source: str | None
    upload_status: str | None = None   # latest job status

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _require_user(user_id: str, db: AsyncSession) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_food_log(
    user_id: str,
    body: FoodLogCreate,
    db: AsyncSession = Depends(get_db),
):
    """Save a food log and immediately enqueue a Fitbit upload job."""
    user = await _require_user(user_id, db)

    log = FoodLog(
        user_id=user.id,
        log_date=body.log_date,
        meal_type=body.meal_type,
        food_name=body.food_name,
        serving_amount=body.serving_amount,
        serving_unit=body.serving_unit,
        calories=body.calories,
        carbs_g=body.carbs_g,
        fat_g=body.fat_g,
        protein_g=body.protein_g,
        fiber_g=body.fiber_g,
        sodium_mg=body.sodium_mg,
        source=body.source,
        raw_payload=body.extra,
    )
    db.add(log)
    await db.flush()   # get log.id without committing

    job = UploadJob(food_log_id=log.id, user_id=user.id, status=JobStatus.pending)
    db.add(job)
    await db.commit()

    return {"food_log_id": log.id, "upload_job_id": job.id}


@router.get("", response_model=list[FoodLogOut])
async def list_food_logs(
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    await _require_user(user_id, db)
    result = await db.execute(
        select(FoodLog).where(FoodLog.user_id == user_id).order_by(FoodLog.log_date.desc())
    )
    logs = result.scalars().all()
    return logs


@router.get("/{log_id}", response_model=FoodLogOut)
async def get_food_log(
    user_id: str,
    log_id: str,
    db: AsyncSession = Depends(get_db),
):
    await _require_user(user_id, db)
    result = await db.execute(
        select(FoodLog).where(FoodLog.id == log_id, FoodLog.user_id == user_id)
    )
    log = result.scalar_one_or_none()
    if log is None:
        raise HTTPException(status_code=404, detail="Food log not found")
    return log


@router.delete("/{log_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_food_log(
    user_id: str,
    log_id: str,
    db: AsyncSession = Depends(get_db),
):
    await _require_user(user_id, db)
    result = await db.execute(
        select(FoodLog).where(FoodLog.id == log_id, FoodLog.user_id == user_id)
    )
    log = result.scalar_one_or_none()
    if log is None:
        raise HTTPException(status_code=404, detail="Food log not found")
    await db.delete(log)
    await db.commit()
