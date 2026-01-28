from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from pitchdb.models.base import Base


class Pitch(Base):
    __tablename__ = "pitches"

    game_pk: Mapped[int] = mapped_column(
        Integer, ForeignKey("games.game_pk"), primary_key=True
    )
    at_bat_index: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    pitch_number: Mapped[int] = mapped_column(SmallInteger, primary_key=True)

    inning: Mapped[int | None] = mapped_column(SmallInteger)
    half_inning: Mapped[str | None] = mapped_column(String(6))
    pitcher_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("players.player_id")
    )
    batter_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("players.player_id")
    )

    # Pitch classification
    pitch_type: Mapped[str | None] = mapped_column(String(5))
    pitch_name: Mapped[str | None] = mapped_column(String(30))

    # Velocity
    start_speed: Mapped[float | None] = mapped_column(Float)
    end_speed: Mapped[float | None] = mapped_column(Float)

    # Spin
    spin_rate: Mapped[float | None] = mapped_column(Float)
    spin_direction: Mapped[float | None] = mapped_column(Float)

    # Movement
    break_x: Mapped[float | None] = mapped_column(Float)
    break_z: Mapped[float | None] = mapped_column(Float)

    # Location at plate
    plate_x: Mapped[float | None] = mapped_column(Float)
    plate_z: Mapped[float | None] = mapped_column(Float)
    zone: Mapped[int | None] = mapped_column(SmallInteger)
    sz_top: Mapped[float | None] = mapped_column(Float)
    sz_bottom: Mapped[float | None] = mapped_column(Float)

    # Release point
    release_pos_x: Mapped[float | None] = mapped_column(Float)
    release_pos_y: Mapped[float | None] = mapped_column(Float)
    release_pos_z: Mapped[float | None] = mapped_column(Float)
    extension: Mapped[float | None] = mapped_column(Float)

    # Initial velocity components
    vx0: Mapped[float | None] = mapped_column(Float)
    vy0: Mapped[float | None] = mapped_column(Float)
    vz0: Mapped[float | None] = mapped_column(Float)

    # Acceleration components
    ax: Mapped[float | None] = mapped_column(Float)
    ay: Mapped[float | None] = mapped_column(Float)
    az: Mapped[float | None] = mapped_column(Float)

    # Call / result
    call_type: Mapped[str | None] = mapped_column(String(2))
    call_description: Mapped[str | None] = mapped_column(String(50))
    is_strike: Mapped[bool | None] = mapped_column(Boolean)
    is_ball: Mapped[bool | None] = mapped_column(Boolean)
    is_in_play: Mapped[bool | None] = mapped_column(Boolean)
    is_swing: Mapped[bool | None] = mapped_column(Boolean)
    is_whiff: Mapped[bool | None] = mapped_column(Boolean)

    # Count / situation
    balls: Mapped[int | None] = mapped_column(SmallInteger)
    strikes: Mapped[int | None] = mapped_column(SmallInteger)
    outs: Mapped[int | None] = mapped_column(SmallInteger)

    # Batted ball data (NULL if not in play)
    launch_speed: Mapped[float | None] = mapped_column(Float)
    launch_angle: Mapped[float | None] = mapped_column(Float)
    hit_distance: Mapped[float | None] = mapped_column(Float)
    batted_ball_type: Mapped[str | None] = mapped_column(String(15))

    # At-bat outcome (only on last pitch of AB)
    event: Mapped[str | None] = mapped_column(String(30))
    event_type: Mapped[str | None] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(Text)

    # Runners
    runners_on_1b: Mapped[bool | None] = mapped_column(Boolean)
    runners_on_2b: Mapped[bool | None] = mapped_column(Boolean)
    runners_on_3b: Mapped[bool | None] = mapped_column(Boolean)

    __table_args__ = (
        Index("ix_pitches_pitcher_game", "pitcher_id", "game_pk"),
        Index("ix_pitches_batter_game", "batter_id", "game_pk"),
        Index("ix_pitches_game_pk", "game_pk"),
        Index("ix_pitches_pitch_type", "pitch_type"),
    )
