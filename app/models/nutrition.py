"""
FoodLog — canonical nutrition entry stored in Open mHealth-inspired schema.

Field naming follows the omh:food-type / omh:nutrition-consumed descriptors:
https://www.openmhealth.org/documentation/#/schema-docs/schema-library/schemas/omh_food-type

We flatten the key macro fields into columns for easy querying / Fitbit mapping,
and keep a full JSON blob for any extra data the Gemini pipeline provides.
"""
import uuid
from datetime import datetime, date
from typing import Any

from sqlalchemy import String, DateTime, Date, Float, ForeignKey, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class FoodLog(Base):
    __tablename__ = "food_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)

    # ---- Open mHealth: effective_time_frame ----
    log_date: Mapped[date] = mapped_column(Date, index=True)
    meal_type: Mapped[str | None] = mapped_column(String(32), nullable=True)  # breakfast/lunch/dinner/snack/anytime

    # ---- Food identity ----
    food_name: Mapped[str] = mapped_column(String(256))

    # ---- Serving ----
    serving_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    serving_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)   # e.g. "grams", "oz", "serving"

    # ---- Key macros (kcal / g) ----
    calories: Mapped[float | None] = mapped_column(Float, nullable=True)
    carbs_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    fat_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    protein_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    fiber_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    sodium_mg: Mapped[float | None] = mapped_column(Float, nullable=True)

    # ---- Full payload (Gemini output or any extra nutrients) ----
    raw_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # ---- Source tracking ----
    source: Mapped[str | None] = mapped_column(String(64), nullable=True, default="gemini")  # gemini / manual / etc.

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user: Mapped["User"] = relationship("User", back_populates="food_logs")
    upload_jobs: Mapped[list["UploadJob"]] = relationship(
        "UploadJob", back_populates="food_log", cascade="all, delete-orphan"
    )
