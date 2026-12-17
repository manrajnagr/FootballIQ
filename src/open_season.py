"""Keyless, partial results from the same CC0 project as the archive."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import streamlit as st

from src.api import _common_match, fetch_json
from src.config import EUROPEAN_CODES

ZONES = {"en.1": "London", "fr.1": "Paris", "es.1": "Madrid", "it.1": "Rome", "de.1": "Berlin"}


@st.cache_data(ttl=1800, max_entries=12, show_spinner=False)
def open_season(league: str, year: int) -> list[dict]:
    code = EUROPEAN_CODES[league]
    season = f"{year}-{(year + 1) % 100:02}"
    payload = fetch_json(
        f"https://raw.githubusercontent.com/openfootball/football.json/master/{season}/{code}.json"
    )
    zone = ZoneInfo("Europe/" + ZONES[code])
    now = datetime.now(UTC)
    games = []
    for game in payload["matches"]:
        if not game.get("time"):
            continue
        dt = (
            datetime.strptime(f"{game['date']} {game['time']}", "%Y-%m-%d %H:%M")
            .replace(tzinfo=zone)
            .astimezone(UTC)
        )
        if not (year, 7) <= (dt.year, dt.month) < (year + 1, 7):
            raise ValueError("Unexpected season")
        result = game.get("score")
        score = result.get("ft") if isinstance(result, dict) else result
        if score is None:
            if dt <= now:
                continue
            home, away, status = None, None, "NS"
        elif len(score) == 2 and all(type(n) is int and n >= 0 for n in score) and dt <= now:
            home, away = score
            status = "FT"
        else:
            continue
        games.append(
            _common_match(dt.isoformat(), game["team1"], game["team2"], home, away, status)
        )
    return games
