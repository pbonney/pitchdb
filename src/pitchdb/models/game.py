from datetime import date, datetime

from sqlalchemy import Boolean, Date, Index, Integer, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from pitchdb.models.base import Base


class Game(Base):
    __tablename__ = "games"

    game_pk: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_date: Mapped[date] = mapped_column(Date, nullable=False)
    game_type: Mapped[str | None] = mapped_column(String(1))
    status: Mapped[str | None] = mapped_column(String(20))
    home_team_id: Mapped[int | None] = mapped_column(Integer)
    away_team_id: Mapped[int | None] = mapped_column(Integer)
    home_team_name: Mapped[str | None] = mapped_column(String(100))
    away_team_name: Mapped[str | None] = mapped_column(String(100))
    home_score: Mapped[int | None] = mapped_column(SmallInteger)
    away_score: Mapped[int | None] = mapped_column(SmallInteger)
    venue_id: Mapped[int | None] = mapped_column(Integer)
    venue_name: Mapped[str | None] = mapped_column(String(100))
    pitches_ingested: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(insert_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        insert_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("ix_games_game_date", "game_date"),
        Index(
            "ix_games_not_ingested",
            "game_date",
            postgresql_where=text("pitches_ingested = FALSE"),
        ),
    )
