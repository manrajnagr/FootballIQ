"""Offline tests for football-data.org response conversion; no real keys needed."""

from src.api import (
    normalize_espn_standings,
    normalize_football_data_matches,
    normalize_football_data_standings,
)
from src.data import fixtures_frame, standings_frame


def test_total_standings():
    sample = {
        "standings": [
            {"type": "HOME", "table": []},
            {
                "type": "TOTAL",
                "table": [
                    {
                        "position": 1,
                        "team": {"name": "Example FC"},
                        "playedGames": 8,
                        "won": 6,
                        "draw": 1,
                        "lost": 1,
                        "goalsFor": 18,
                        "goalsAgainst": 5,
                        "goalDifference": 13,
                        "points": 19,
                    }
                ],
            },
        ]
    }
    df = standings_frame(normalize_football_data_standings(sample))
    assert df.iloc[0]["Team"] == "Example FC"
    assert df.iloc[0]["Points"] == 19
    assert df.iloc[0]["Goal difference"] == 13


def test_finished_and_upcoming_games():
    sample = {
        "matches": [
            {
                "utcDate": "2026-10-10T14:00:00Z",
                "status": "FINISHED",
                "homeTeam": {"name": "A"},
                "awayTeam": {"name": "B"},
                "score": {"fullTime": {"home": 2, "away": 1}},
            },
            {
                "utcDate": "2026-10-24T14:00:00Z",
                "status": "TIMED",
                "homeTeam": {"name": "C"},
                "awayTeam": {"name": "D"},
                "score": {"fullTime": {"home": None, "away": None}},
            },
        ]
    }
    df = fixtures_frame(normalize_football_data_matches(sample))
    assert set(df["Status"]) == {"FT", "NS"}
    assert df.iloc[0]["Home goals"] == 2
    assert df.iloc[1]["Home"] == "C"


def test_espn_missing_fields_gracefully():
    assert normalize_espn_standings({"children": []}) == []
