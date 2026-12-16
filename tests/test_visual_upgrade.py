"""Offline regression tests for UI formatting and 2026 fixture data parsing."""

import pandas as pd

from src.api import (
    normalize_espn_matches,
    normalize_espn_standings,
    normalize_football_data_matches,
    normalize_football_data_standings,
)
from src.data import fixtures_frame, standings_frame
from src.fixtures_ui import display_kickoff, fixtures_html, matches_for_view, recent_form
from src.standings_zones import classify_zone, safe_image_url, standings_table_html


def test_all_european_crests_from_standings_and_matches():
    crest = "https://crests.football-data.org/64.png"
    table = {
        "standings": [
            {
                "type": "TOTAL",
                "table": [
                    {
                        "position": 1,
                        "team": {"name": "Liverpool FC", "crest": crest},
                        "playedGames": 1,
                        "won": 1,
                        "draw": 0,
                        "lost": 0,
                        "goalsFor": 3,
                        "goalsAgainst": 1,
                        "goalDifference": 2,
                        "points": 3,
                    }
                ],
            }
        ]
    }
    standings = standings_frame(normalize_football_data_standings(table))
    assert standings.iloc[0]["Crest"] == crest
    html = standings_table_html(standings, "Premier League")
    assert f'src="{crest}"' in html

    games = {
        "matches": [
            {
                "utcDate": "2026-10-17T15:00:00Z",
                "status": "SCHEDULED",
                "homeTeam": {"name": "Liverpool FC", "crest": crest},
                "awayTeam": {
                    "name": "Chelsea FC",
                    "crest": "https://crests.football-data.org/61.png",
                },
                "score": {"fullTime": {"home": None, "away": None}},
            }
        ]
    }
    frame = fixtures_frame(normalize_football_data_matches(games))
    assert frame.iloc[0]["Home crest"] == crest
    assert "Liverpool FC" in fixtures_html(frame, tz_name="America/New_York")


def test_mls_crest_when_espn_exposes_logo():
    e = {
        "children": [
            {
                "standings": {
                    "entries": [
                        {
                            "team": {
                                "displayName": "Inter Miami CF",
                                "logos": [
                                    {
                                        "href": "https://a.espncdn.com/i/teamlogos/soccer/500/20232.png"
                                    }
                                ],
                            },
                            "stats": [{"name": "points", "value": 40}],
                        }
                    ]
                }
            }
        ]
    }
    frame = standings_frame(normalize_espn_standings(e))
    assert frame.iloc[0]["Crest"].startswith("https://a.espncdn.com")
    matches = {
        "events": [
            {
                "date": "2026-10-18T22:00:00Z",
                "competitions": [
                    {
                        "competitors": [
                            {
                                "homeAway": "home",
                                "team": {
                                    "displayName": "Inter Miami CF",
                                    "logo": "https://a.espncdn.com/foo.png",
                                },
                            },
                            {
                                "homeAway": "away",
                                "team": {
                                    "displayName": "LA Galaxy",
                                    "logo": "https://a.espncdn.com/bar.png",
                                },
                            },
                        ]
                    }
                ],
            }
        ]
    }
    assert normalize_espn_matches(matches)[0]["teams"]["home"]["logo"].startswith("https://")


def test_fotmob_like_qualification_bands_not_relegation_in_mls():
    assert classify_zone("Premier League", 1, 20) == "ucl"
    assert classify_zone("Premier League", 5, 20) == "europa"
    assert classify_zone("Premier League", 7, 20) == "conference"
    assert classify_zone("Premier League", 5, 20, extra_ucl=True) == "ucl"
    assert classify_zone("Premier League", 8, 20, extra_ucl=True) == "conference"
    assert classify_zone("Ligue 1", 4, 18) == "ucl_qualifier"
    assert classify_zone("Ligue 1", 5, 18) == "europa"
    assert classify_zone("Ligue 1", 6, 18) == "conference"
    assert classify_zone("Bundesliga", 16, 18) == "playoff"
    assert classify_zone("Bundesliga", 17, 18) == "relegation"
    assert classify_zone("MLS", 1, 30) == "normal"


def test_kickoff_correct_including_dst_switch():
    assert display_kickoff("2026-10-18T19:00:00Z", "America/New_York") == "3:00 PM EDT"
    assert display_kickoff("2026-11-07T20:00:00Z", "America/New_York") == "3:00 PM EST"
    assert display_kickoff("2026-11-07T20:00:00Z", "Europe/London") == "8:00 PM GMT"


def test_only_actual_future_games_and_recent_finished():
    df = pd.DataFrame(
        [
            {
                "Date": "2026-10-14T19:00:00Z",
                "Home": "A",
                "Away": "B",
                "Home goals": 1,
                "Away goals": 0,
                "Status": "FT",
            },
            {
                "Date": "2026-10-17T18:00:00Z",
                "Home": "C",
                "Away": "D",
                "Home goals": None,
                "Away goals": None,
                "Status": "NS",
            },
            {
                "Date": "2026-10-19T19:00:00Z",
                "Home": "A",
                "Away": "D",
                "Home goals": None,
                "Away goals": None,
                "Status": "NS",
            },
        ]
    )
    df["Date"] = pd.to_datetime(df["Date"], utc=True)
    now = "2026-10-16T00:00:00Z"
    f = matches_for_view(df, "upcoming", now_utc=now)
    assert list(f["Home"]) == ["C", "A"]
    assert matches_for_view(df, "results", now_utc=now).iloc[0]["Home"] == "A"
    assert len(matches_for_view(df, "upcoming", team="C", now_utc=now)) == 1
    assert recent_form(df)["A"] == ["W"]


def test_untrusted_crest_and_club_names_escaped():
    assert safe_image_url("javascript:alert(1)") == ""
    assert safe_image_url("https://evil.example/logo.png") == ""
    assert safe_image_url("https://crests.football-data.org/1.svg")
    df = pd.DataFrame(
        [
            {
                "Position": 1,
                "Team": "<script>evil</script>",
                "Crest": "javascript:bad",
                "Played": 1,
                "Won": 1,
                "Drawn": 0,
                "Lost": 0,
                "Goals for": 1,
                "Goals against": 0,
                "Goal difference": 1,
                "Points": 3,
            }
        ]
    )
    html = standings_table_html(df, "La Liga")
    assert "&lt;script&gt;" in html
    assert "<script>evil</script>" not in html


def test_standings_crest_backfilled_from_fixtures():
    from src.data import fill_missing_crests

    table = pd.DataFrame([{"Team": "AFC Example", "Crest": None}])
    games = pd.DataFrame(
        [
            {
                "Home": "AFC Example",
                "Home crest": "https://crests.football-data.org/1.png",
                "Away": "FC Else",
                "Away crest": "https://crests.football-data.org/2.png",
            }
        ]
    )
    filled = fill_missing_crests(table, games)
    assert filled.iloc[0]["Crest"] == "https://crests.football-data.org/1.png"
