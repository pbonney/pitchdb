"""User model for OAuth authentication."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from pitchdb.models.base import Base

if TYPE_CHECKING:
    from pitchdb.models.api_key import ApiKey


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("oauth_provider", "oauth_sub", name="uq_users_oauth"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    name: Mapped[str | None] = mapped_column(String(100))
    picture_url: Mapped[str | None] = mapped_column(String(500))
    oauth_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    oauth_sub: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(insert_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column()

    api_keys: Mapped[list["ApiKey"]] = relationship("ApiKey", back_populates="user")
