from datetime import datetime
from typing import Any
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONBType, utc_now


class GeneratedExercise(Base):
    """Persisted AI-generated exercises across Listening, Speaking, Reading, and Writing."""

    __tablename__ = "generated_exercises"
    __table_args__ = (
        Index(
            "ix_generated_exercises_user_skill_lang",
            "user_id",
            "skill_type",
            "language_code",
        ),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    language_code: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    skill_type: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    level_code: Mapped[str] = mapped_column(String(60), nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(40), nullable=False, default="gemini")
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
