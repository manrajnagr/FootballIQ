"""Only reviewed artwork may leave the provider layer for the public UI."""

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

from src.match_data import club
from src.standings_zones import safe_image_url

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def catalog() -> dict:
    records = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf8"))
    result = {}
    for league, teams in records.items():
        for name, entry in teams.items():
            key = (league, club(name))
            if key in result:
                raise ValueError("Ambiguous crest alias")
            result[key] = entry
    return result


def resolve(league: str, name: str, *candidates: object) -> str:
    """Match within the league. Never derive CDN URLs from another provider's IDs."""
    if not isinstance(name, str):
        return ""
    entry = catalog().get((league, club(name)), {})
    filename = entry.get("file", "")
    if (
        re.fullmatch(r"[0-9a-f]{14}\.png", filename)
        and (ROOT / "static" / "crests" / filename).is_file()
    ):
        return "app/static/crests/" + filename
    # Exact URL approval is required even after match identity checks.
    for url in candidates:
        if isinstance(url, str) and url in entry.get("approved_urls", []) and safe_image_url(url):
            return url
    return ""


def attach(league: str, table: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Apply the same club and licensing rules to both live and archived frames."""
    logos = {}
    for frame, side, column in [
        (table, "Team", "Crest"),
        (games, "Home", "Home crest"),
        (games, "Away", "Away crest"),
    ]:
        if frame.empty:
            continue
        if column in frame:
            for name, url in (
                frame[[side, column]].drop_duplicates().itertuples(index=False, name=None)
            ):
                if not logos.get(name):
                    logos[name] = resolve(league, name, url)
        for name in frame[side].unique():
            if name not in logos:
                logos[name] = resolve(league, name)
    if not table.empty:
        table["Crest"] = table.Team.map(logos)
    if not games.empty:
        for side in ("Home", "Away"):
            games[side + " crest"] = games[side].map(logos)
    return table
