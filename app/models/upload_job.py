"""
UploadJob — tracks every attempt to push a FoodLog to Fitbit.

States:
  pending   → queued, not yet attempted
  running   → currently being attempted
  success   → Fitbit accepted it (fitbit_log_id populated)
  failed    → last attempt failed, retry_count < max_retries → will be retried
  dead      → exhausted retries, manual intervention needed
"""
import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import String, DateTime, ForeignKey, Integer, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class JobStatus(str, PyEnum):
    pending = "pending"
    running = "running"
    success = "success"
    failed = "failed"
    dead = "dead"


class UploadJob(Base):
    __tablename__ = "upload_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    food_log_id: Mapped[str] = mapped_column(String(36), ForeignKey("food_logs.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), index=True)

    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, native_enum=False), default=JobStatus.pending, index=True
    )

    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Fitbit response
    fitbit_log_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    food_log: Mapped["FoodLog"] = relationship("FoodLog", back_populates="upload_jobs")
    user: Mapped["User"] = relationship("User")
