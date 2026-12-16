import json
import logging
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from src.analytics import archive, perspectives, summarize
from src.api import get_league_snapshot
from src.config import LEAGUES
from src.data import fill_missing_crests, fixtures_frame, standings_frame
from src.storage import read_s3_snapshot

ROOT = Path(__file__).resolve().parents[1]


def setting(key: str, default: str = "") -> str:
    if key in os.environ:
        return os.environ[key]
    try:
        return st.secrets.get(key, default)
    except (FileNotFoundError, RuntimeError):
        return default


@st.cache_data(show_spinner=False)
def history(version: int) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data/history.csv")


@st.cache_data(ttl=1800, show_spinner=False, max_entries=36)
def live(league: str, year: int, bucket: str, region: str, _token: str) -> dict:
    spec = dict(LEAGUES[league], season=year)
    if bucket and league != "MLS":
        return read_s3_snapshot(bucket, spec["id"], region, year)
    return get_league_snapshot(spec, _token)


def load(league: str, year: int, current: int, token: str, bucket: str) -> tuple:
    if year != current and league != "MLS":
        f = ROOT / "data/history.csv"
        games = archive(history(f.stat().st_mtime_ns), league, year)
        return summarize(perspectives(games)), games, "OpenFootball"
    try:
        raw = live(league, year, bucket, setting("AWS_REGION", "us-east-1"), token)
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
        return fill_missing_crests(table, games), games, label
    except Exception as exc:
        logging.warning(
            json.dumps(dict(event="feed_error", league=league, year=year, error=type(exc).__name__))
        )
        raise RuntimeError("Feed unavailable. Check access, coverage or rate limits.") from None
