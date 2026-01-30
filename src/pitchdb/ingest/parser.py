"""Parse MLB live feed JSON into database rows."""

import logging
from datetime import date

logger = logging.getLogger(__name__)


def parse_game(schedule_entry: dict, game_date: date) -> dict:
    """Parse a schedule entry into a games row dict."""
    game_data = schedule_entry.get("gameData", schedule_entry)

    # Handle both schedule and live feed formats
    if "gamePk" in schedule_entry:
        game_pk = schedule_entry["gamePk"]
    else:
        game_pk = game_data.get("game", {}).get("pk")

    status_obj = schedule_entry.get("status", game_data.get("status", {}))
    status = status_obj.get("detailedState", status_obj.get("abstractGameState"))

    teams = schedule_entry.get("teams", game_data.get("teams", {}))
    home = teams.get("home", {})
    away = teams.get("away", {})

    home_team = home.get("team", home)
    away_team = away.get("team", away)

    venue = schedule_entry.get("venue", game_data.get("venue", {}))

    return {
        "game_pk": game_pk,
        "game_date": game_date,
        "game_type": schedule_entry.get(
            "gameType", game_data.get("game", {}).get("type")
        ),
        "status": status,
        "home_team_id": home_team.get("id"),
        "away_team_id": away_team.get("id"),
        "home_team_name": home_team.get("name"),
        "away_team_name": away_team.get("name"),
        "home_score": home.get("score"),
        "away_score": away.get("score"),
        "venue_id": venue.get("id"),
        "venue_name": venue.get("name"),
    }


def parse_players(live_feed: dict) -> list[dict]:
    """Extract player info from a live feed."""
    players = []
    game_data = live_feed.get("gameData", {})
    player_map = game_data.get("players", {})

    for key, p in player_map.items():
        players.append(
            {
                "player_id": p.get("id"),
                "full_name": p.get("fullName"),
                "first_name": p.get("firstName"),
                "last_name": p.get("lastName"),
                "primary_position": p.get("primaryPosition", {}).get("abbreviation"),
                "bat_side": p.get("batSide", {}).get("code"),
                "pitch_hand": p.get("pitchHand", {}).get("code"),
                "active": p.get("active"),
            }
        )

    return players


def _is_swing(call_code: str | None, description: str | None) -> bool:
    """Determine if a pitch was swung at."""
    swing_codes = {"S", "W", "F", "T", "X", "D", "E"}
    if call_code in swing_codes:
        return True
    if description and any(
        kw in description.lower()
        for kw in ["swinging", "foul", "in play", "missed bunt"]
    ):
        return True
    return False


def _is_whiff(call_code: str | None, description: str | None) -> bool:
    """Determine if a pitch was a swinging strike (whiff)."""
    whiff_codes = {"S", "W", "T"}
    if call_code in whiff_codes:
        return True
    if (
        description
        and "swinging" in description.lower()
        and "foul" not in description.lower()
    ):
        return True
    return False


def parse_pitches(live_feed: dict, game_pk: int) -> list[dict]:
    """Extract all pitches from a live feed."""
    pitches = []
    live_data = live_feed.get("liveData", {})
    all_plays = live_data.get("plays", {}).get("allPlays", [])

    for ab_idx, play in enumerate(all_plays):
        about = play.get("about", {})
        inning = about.get("inning")
        half_inning = about.get("halfInning")

        matchup = play.get("matchup", {})
        pitcher_id = matchup.get("pitcher", {}).get("id")
        batter_id = matchup.get("batter", {}).get("id")

        result = play.get("result", {})
        play_events = play.get("playEvents", [])

        for event in play_events:
            if not event.get("isPitch", False):
                continue

            pitch_data = event.get("pitchData", {})
            details = event.get("details", {})
            call = details.get("call", {})
            call_code = call.get("code")
            call_desc = call.get("description")
            pitch_type_obj = details.get("type", {})

            hit_data = event.get("hitData", {})
            count = event.get("count", {})
            pitch_num = event.get("pitchNumber", event.get("index", 0))

            coordinates = pitch_data.get("coordinates", {})
            breaks = pitch_data.get("breaks", {})

            is_in_play = details.get("isInPlay", False)
            is_strike = details.get("isStrike", False)
            is_ball = details.get("isBall", False)

            # Only set event/event_type on the last pitch of the at-bat
            is_last_pitch = event == play_events[-1] if play_events else False

            pitch = {
                "game_pk": game_pk,
                "at_bat_index": about.get("atBatIndex", ab_idx),
                "pitch_number": pitch_num,
                "inning": inning,
                "half_inning": half_inning,
                "pitcher_id": pitcher_id,
                "batter_id": batter_id,
                "pitch_type": pitch_type_obj.get("code"),
                "pitch_name": pitch_type_obj.get("description"),
                "start_speed": pitch_data.get("startSpeed"),
                "end_speed": pitch_data.get("endSpeed"),
                "spin_rate": pitch_data.get("breaks", {}).get("spinRate"),
                "spin_direction": pitch_data.get("breaks", {}).get("spinDirection"),
                "break_x": breaks.get("breakHorizontal"),
                "break_z": breaks.get("breakVertical"),
                "plate_x": coordinates.get("x")
                if "strikeZoneTop" not in coordinates
                else pitch_data.get("coordinates", {}).get("pX"),
                "plate_z": coordinates.get("y")
                if "strikeZoneTop" not in coordinates
                else pitch_data.get("coordinates", {}).get("pZ"),
                "zone": pitch_data.get("zone"),
                "sz_top": pitch_data.get("strikeZoneTop"),
                "sz_bottom": pitch_data.get("strikeZoneBottom"),
                "release_pos_x": pitch_data.get("coordinates", {}).get("x0"),
                "release_pos_y": pitch_data.get("coordinates", {}).get("y0"),
                "release_pos_z": pitch_data.get("coordinates", {}).get("z0"),
                "extension": pitch_data.get("extension"),
                "vx0": pitch_data.get("coordinates", {}).get("vX0"),
                "vy0": pitch_data.get("coordinates", {}).get("vY0"),
                "vz0": pitch_data.get("coordinates", {}).get("vZ0"),
                "ax": pitch_data.get("coordinates", {}).get("aX"),
                "ay": pitch_data.get("coordinates", {}).get("aY"),
                "az": pitch_data.get("coordinates", {}).get("aZ"),
                "call_type": call_code,
                "call_description": call_desc,
                "is_strike": is_strike,
                "is_ball": is_ball,
                "is_in_play": is_in_play,
                "is_swing": _is_swing(call_code, call_desc),
                "is_whiff": _is_whiff(call_code, call_desc),
                "balls": count.get("balls"),
                "strikes": count.get("strikes"),
                "outs": count.get("outs"),
                "launch_speed": hit_data.get("launchSpeed") if is_in_play else None,
                "launch_angle": hit_data.get("launchAngle") if is_in_play else None,
                "hit_distance": hit_data.get("totalDistance") if is_in_play else None,
                "batted_ball_type": hit_data.get("trajectory") if is_in_play else None,
                "event": result.get("event") if is_last_pitch else None,
                "event_type": result.get("eventType") if is_last_pitch else None,
                "description": details.get("description"),
                "runners_on_1b": None,
                "runners_on_2b": None,
                "runners_on_3b": None,
            }

            pitches.append(pitch)

    return pitches
