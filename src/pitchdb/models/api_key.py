"""API key model."""

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from pitchdb.models.base import Base


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    label: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(insert_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column()
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True, index=True
    )

    user: Mapped["User | None"] = relationship("User", back_populates="api_keys")
    usage_records: Mapped[list["ApiUsage"]] = relationship(
        "ApiUsage", back_populates="api_key", cascade="all, delete-orphan"
    )
