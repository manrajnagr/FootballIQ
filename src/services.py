import json
import logging
import os
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from src.analytics import archive, perspectives, summarize
from src.api import FootballAPIError, get_league_snapshot
from src.config import LEAGUES
from src.crests import attach
from src.data import fill_missing_crests, fixtures_frame, standings_frame
from src.open_season import open_season
from src.storage import read_s3_snapshot

ROOT = Path(__file__).resolve().parents[1]


def setting(key: str, default: str = "") -> str:
    value = os.getenv(key, "").strip()
    if not value:
        try:
            value = str(st.secrets.get(key, default)).strip()
        except (FileNotFoundError, RuntimeError):
            value = default
    if key == "FOOTBALL_DATA_TOKEN" and value.startswith(("PUT_", "<")):
        return ""
    return value or default


class FeedError(RuntimeError):
    """Messages safe for public display."""


def reason(exc: Exception) -> str:
    if isinstance(exc, FootballAPIError):
        return {
            401: "Provider rejected authentication (401).",
            403: "Provider denied access (403). Check credentials and season coverage.",
            404: "Competition or season unavailable (404).",
            429: "Provider rate limit reached (429). Try again later.",
        }.get(exc.status, "Provider request failed or returned an invalid response.")
    return "Could not process the competition feed."


@st.cache_data(show_spinner=False)
def history(version: int) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data/history.csv")


@st.cache_data(ttl=1800, show_spinner=False, max_entries=36)
def live(league: str, year: int, bucket: str, region: str, credential_id: str, _token: str) -> dict:
    spec = dict(LEAGUES[league], season=year)
    if bucket and league != "MLS":
        return read_s3_snapshot(bucket, spec["id"], region, year)
    return get_league_snapshot(spec, _token)


def load(league: str, year: int, current: int, token: str, bucket: str) -> tuple:
    if year != current and league != "MLS":
        f = ROOT / "data/history.csv"
        games = archive(history(f.stat().st_mtime_ns), league, year)
        return attach(league, summarize(perspectives(games)), games), games, "OpenFootball"
    if league != "MLS" and not token and not bucket:
        try:
            games = fixtures_frame(open_season(league, year))
            done = games[games.Status == "FT"]
            if done.empty:
                raise ValueError("No results")
            last = done.Date.max().strftime("%Y-%m-%d")
            table = summarize(perspectives(games))
            return (
                attach(league, table, games),
                games,
                f"OpenFootball · partial results through {last} · reconstructed standings",
            )
        except Exception as exc:
            raise FeedError(
                "FOOTBALL_DATA_TOKEN is missing. OpenFootball fallback unavailable. " + reason(exc)
            ) from None
    try:
        raw = live(
            league,
            year,
            bucket,
            setting("AWS_REGION", "us-east-1"),
            sha256(token.encode()).hexdigest(),
            token,
        )
        games = fixtures_frame(raw["fixtures"])
        table = standings_frame(raw["standings"])
        if not table.empty:
            table = table.dropna(subset=["Team"])
        if not games.empty:
            games = games[(games.Status != "FT") | (games.Date <= pd.Timestamp.now(tz="UTC"))]
        if league == "MLS" and not table.empty and not games.empty:
            games = games[games.Home.isin(table.Team) & games.Away.isin(table.Team)]
        if games.empty and table.empty:
            raise ValueError("Empty feed")
        label = raw["data_source"]
        if raw.get("collected_at_utc"):
            label += f" · snapshot {raw['collected_at_utc']}"
        if table.empty and not games.empty:
            table = summarize(perspectives(games))
            label += " · reconstructed"
        return attach(league, fill_missing_crests(table, games), games), games, label
    except Exception as exc:
        logging.warning(
            json.dumps(dict(event="feed_error", league=league, year=year, error=type(exc).__name__))
        )
        raise FeedError(
            "S3 snapshot unavailable." if bucket and league != "MLS" else reason(exc)
        ) from None
