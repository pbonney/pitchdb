"""Tests for the live feed parser."""

from datetime import date

from pitchdb.ingest.parser import parse_game, parse_pitches, parse_players


class TestParseGame:
    def test_parse_schedule_entry(self, sample_schedule):
        entry = sample_schedule["dates"][0]["games"][0]
        result = parse_game(entry, date(2024, 10, 1))

        assert result["game_pk"] == 745354
        assert result["game_date"] == date(2024, 10, 1)
        assert result["game_type"] == "R"
        assert result["status"] == "Final"
        assert result["home_team_id"] == 143
        assert result["away_team_id"] == 121
        assert result["home_team_name"] == "Philadelphia Phillies"
        assert result["away_team_name"] == "New York Mets"
        assert result["home_score"] == 2
        assert result["away_score"] == 3
        assert result["venue_id"] == 2681
        assert result["venue_name"] == "Citizens Bank Park"


class TestParsePlayers:
    def test_parse_players(self, sample_live_feed):
        players = parse_players(sample_live_feed)

        assert len(players) == 2

        ohtani = next(p for p in players if p["player_id"] == 660271)
        assert ohtani["full_name"] == "Shohei Ohtani"
        assert ohtani["bat_side"] == "L"
        assert ohtani["pitch_hand"] == "R"
        assert ohtani["primary_position"] == "DH"
        assert ohtani["active"] is True

        cole = next(p for p in players if p["player_id"] == 543037)
        assert cole["full_name"] == "Gerrit Cole"
        assert cole["pitch_hand"] == "R"
        assert cole["primary_position"] == "P"


class TestParsePitches:
    def test_parse_pitches_count(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)
        # 4 pitches in first AB + 1 in second AB = 5
        assert len(pitches) == 5

    def test_parse_pitch_fields(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)
        first = pitches[0]

        assert first["game_pk"] == 745354
        assert first["at_bat_index"] == 0
        assert first["pitch_number"] == 1
        assert first["inning"] == 1
        assert first["half_inning"] == "top"
        assert first["pitcher_id"] == 543037
        assert first["batter_id"] == 660271
        assert first["pitch_type"] == "FF"
        assert first["pitch_name"] == "Four-Seam Fastball"
        assert first["start_speed"] == 97.2
        assert first["spin_rate"] == 2450
        assert first["call_type"] == "C"
        assert first["call_description"] == "Called Strike"
        assert first["is_strike"] is True
        assert first["is_ball"] is False
        assert first["is_in_play"] is False

    def test_parse_swing_whiff_detection(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)

        # Pitch 1: Called Strike -> no swing
        assert pitches[0]["is_swing"] is False
        assert pitches[0]["is_whiff"] is False

        # Pitch 2: Ball -> no swing
        assert pitches[1]["is_swing"] is False
        assert pitches[1]["is_whiff"] is False

        # Pitch 3: Swinging Strike -> swing + whiff
        assert pitches[2]["is_swing"] is True
        assert pitches[2]["is_whiff"] is True

    def test_parse_in_play_pitch(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)
        in_play = pitches[4]  # Last pitch, the single

        assert in_play["is_in_play"] is True
        assert in_play["launch_speed"] == 102.5
        assert in_play["launch_angle"] == 12.0
        assert in_play["hit_distance"] == 215
        assert in_play["batted_ball_type"] == "line_drive"

    def test_event_only_on_last_pitch(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)

        # First AB: pitches 0-3, only pitch 3 (index 3) should have event
        assert pitches[0]["event"] is None
        assert pitches[1]["event"] is None
        assert pitches[2]["event"] is None
        assert pitches[3]["event"] == "Strikeout"
        assert pitches[3]["event_type"] == "strikeout"

        # Second AB: pitch 4 should have event
        assert pitches[4]["event"] == "Single"
        assert pitches[4]["event_type"] == "single"

    def test_all_pitches_have_game_pk(self, sample_live_feed):
        pitches = parse_pitches(sample_live_feed, 745354)
        for p in pitches:
            assert p["game_pk"] == 745354
