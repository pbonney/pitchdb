"""Pydantic response and query models."""

from datetime import date, datetime

from pydantic import BaseModel, Field


# --- Response Models ---


class PitchResponse(BaseModel):
    game_pk: int
    at_bat_index: int
    pitch_number: int
    inning: int | None = None
    half_inning: str | None = None
    pitcher_id: int | None = None
    batter_id: int | None = None
    pitch_type: str | None = None
    pitch_name: str | None = None
    start_speed: float | None = None
    end_speed: float | None = None
    spin_rate: float | None = None
    spin_direction: float | None = None
    break_x: float | None = None
    break_z: float | None = None
    plate_x: float | None = None
    plate_z: float | None = None
    zone: int | None = None
    sz_top: float | None = None
    sz_bottom: float | None = None
    release_pos_x: float | None = None
    release_pos_y: float | None = None
    release_pos_z: float | None = None
    extension: float | None = None
    vx0: float | None = None
    vy0: float | None = None
    vz0: float | None = None
    ax: float | None = None
    ay: float | None = None
    az: float | None = None
    call_type: str | None = None
    call_description: str | None = None
    is_strike: bool | None = None
    is_ball: bool | None = None
    is_in_play: bool | None = None
    is_swing: bool | None = None
    is_whiff: bool | None = None
    balls: int | None = None
    strikes: int | None = None
    outs: int | None = None
    launch_speed: float | None = None
    launch_angle: float | None = None
    hit_distance: float | None = None
    batted_ball_type: str | None = None
    event: str | None = None
    event_type: str | None = None
    description: str | None = None
    runners_on_1b: bool | None = None
    runners_on_2b: bool | None = None
    runners_on_3b: bool | None = None

    model_config = {"from_attributes": True}


class PaginatedPitches(BaseModel):
    total: int
    limit: int
    offset: int
    data: list[PitchResponse]


class GameResponse(BaseModel):
    game_pk: int
    game_date: date
    game_type: str | None = None
    status: str | None = None
    home_team_id: int | None = None
    away_team_id: int | None = None
    home_team_name: str | None = None
    away_team_name: str | None = None
    home_score: int | None = None
    away_score: int | None = None
    venue_id: int | None = None
    venue_name: str | None = None
    pitches_ingested: bool

    model_config = {"from_attributes": True}


class PaginatedGames(BaseModel):
    total: int
    limit: int
    offset: int
    data: list[GameResponse]


class PlayerResponse(BaseModel):
    player_id: int
    full_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    primary_position: str | None = None
    bat_side: str | None = None
    pitch_hand: str | None = None
    active: bool | None = None

    model_config = {"from_attributes": True}


class PaginatedPlayers(BaseModel):
    total: int
    limit: int
    offset: int
    data: list[PlayerResponse]


class StatusResponse(BaseModel):
    total_games: int
    total_pitches: int
    games_ingested: int
    games_not_ingested: int
    latest_game_date: date | None
    oldest_game_date: date | None


class HealthResponse(BaseModel):
    status: str = "ok"
