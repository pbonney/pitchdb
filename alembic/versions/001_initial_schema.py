"""Initial schema

Revision ID: 001
Revises:
Create Date: 2026-01-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Games table
    op.create_table(
        "games",
        sa.Column("game_pk", sa.Integer(), nullable=False),
        sa.Column("game_date", sa.Date(), nullable=False),
        sa.Column("game_type", sa.String(1), nullable=True),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("home_team_id", sa.Integer(), nullable=True),
        sa.Column("away_team_id", sa.Integer(), nullable=True),
        sa.Column("home_team_name", sa.String(100), nullable=True),
        sa.Column("away_team_name", sa.String(100), nullable=True),
        sa.Column("home_score", sa.SmallInteger(), nullable=True),
        sa.Column("away_score", sa.SmallInteger(), nullable=True),
        sa.Column("venue_id", sa.Integer(), nullable=True),
        sa.Column("venue_name", sa.String(100), nullable=True),
        sa.Column(
            "pitches_ingested", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("game_pk"),
    )
    op.create_index("ix_games_game_date", "games", ["game_date"])
    op.create_index(
        "ix_games_not_ingested",
        "games",
        ["game_date"],
        postgresql_where=sa.text("pitches_ingested = FALSE"),
    )

    # Players table
    op.create_table(
        "players",
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=True),
        sa.Column("first_name", sa.String(50), nullable=True),
        sa.Column("last_name", sa.String(50), nullable=True),
        sa.Column("primary_position", sa.String(5), nullable=True),
        sa.Column("bat_side", sa.String(1), nullable=True),
        sa.Column("pitch_hand", sa.String(1), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("player_id"),
    )

    # Pitches table
    op.create_table(
        "pitches",
        sa.Column("game_pk", sa.Integer(), nullable=False),
        sa.Column("at_bat_index", sa.SmallInteger(), nullable=False),
        sa.Column("pitch_number", sa.SmallInteger(), nullable=False),
        sa.Column("inning", sa.SmallInteger(), nullable=True),
        sa.Column("half_inning", sa.String(6), nullable=True),
        sa.Column("pitcher_id", sa.Integer(), nullable=True),
        sa.Column("batter_id", sa.Integer(), nullable=True),
        sa.Column("pitch_type", sa.String(5), nullable=True),
        sa.Column("pitch_name", sa.String(30), nullable=True),
        sa.Column("start_speed", sa.Float(), nullable=True),
        sa.Column("end_speed", sa.Float(), nullable=True),
        sa.Column("spin_rate", sa.Float(), nullable=True),
        sa.Column("spin_direction", sa.Float(), nullable=True),
        sa.Column("break_x", sa.Float(), nullable=True),
        sa.Column("break_z", sa.Float(), nullable=True),
        sa.Column("plate_x", sa.Float(), nullable=True),
        sa.Column("plate_z", sa.Float(), nullable=True),
        sa.Column("zone", sa.SmallInteger(), nullable=True),
        sa.Column("sz_top", sa.Float(), nullable=True),
        sa.Column("sz_bottom", sa.Float(), nullable=True),
        sa.Column("release_pos_x", sa.Float(), nullable=True),
        sa.Column("release_pos_y", sa.Float(), nullable=True),
        sa.Column("release_pos_z", sa.Float(), nullable=True),
        sa.Column("extension", sa.Float(), nullable=True),
        sa.Column("vx0", sa.Float(), nullable=True),
        sa.Column("vy0", sa.Float(), nullable=True),
        sa.Column("vz0", sa.Float(), nullable=True),
        sa.Column("ax", sa.Float(), nullable=True),
        sa.Column("ay", sa.Float(), nullable=True),
        sa.Column("az", sa.Float(), nullable=True),
        sa.Column("call_type", sa.String(2), nullable=True),
        sa.Column("call_description", sa.String(50), nullable=True),
        sa.Column("is_strike", sa.Boolean(), nullable=True),
        sa.Column("is_ball", sa.Boolean(), nullable=True),
        sa.Column("is_in_play", sa.Boolean(), nullable=True),
        sa.Column("is_swing", sa.Boolean(), nullable=True),
        sa.Column("is_whiff", sa.Boolean(), nullable=True),
        sa.Column("balls", sa.SmallInteger(), nullable=True),
        sa.Column("strikes", sa.SmallInteger(), nullable=True),
        sa.Column("outs", sa.SmallInteger(), nullable=True),
        sa.Column("launch_speed", sa.Float(), nullable=True),
        sa.Column("launch_angle", sa.Float(), nullable=True),
        sa.Column("hit_distance", sa.Float(), nullable=True),
        sa.Column("batted_ball_type", sa.String(15), nullable=True),
        sa.Column("event", sa.String(30), nullable=True),
        sa.Column("event_type", sa.String(30), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("runners_on_1b", sa.Boolean(), nullable=True),
        sa.Column("runners_on_2b", sa.Boolean(), nullable=True),
        sa.Column("runners_on_3b", sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint("game_pk", "at_bat_index", "pitch_number"),
        sa.ForeignKeyConstraint(["game_pk"], ["games.game_pk"]),
        sa.ForeignKeyConstraint(["pitcher_id"], ["players.player_id"]),
        sa.ForeignKeyConstraint(["batter_id"], ["players.player_id"]),
    )
    op.create_index("ix_pitches_pitcher_game", "pitches", ["pitcher_id", "game_pk"])
    op.create_index("ix_pitches_batter_game", "pitches", ["batter_id", "game_pk"])
    op.create_index("ix_pitches_game_pk", "pitches", ["game_pk"])
    op.create_index("ix_pitches_pitch_type", "pitches", ["pitch_type"])

    # API keys table
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("label", sa.String(100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now()
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key_hash"),
    )


def downgrade() -> None:
    op.drop_table("pitches")
    op.drop_table("players")
    op.drop_table("games")
    op.drop_table("api_keys")
