"""Leakage-resistant pre-match features for an educational soccer forecasting model."""

import re
import unicodedata
from collections import defaultdict, deque

import numpy as np
import pandas as pd

FEATURES = [
    "home_pts5",
    "away_pts5",
    "home_gf5",
    "away_gf5",
    "home_ga5",
    "away_ga5",
    "home_sample",
    "away_sample",
]
LABELS = {"H": "Home win", "D": "Draw", "A": "Away win"}


def normalize_team(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name.lower())
    ascii_only = "".join(c for c in folded if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", ascii_only)


def last_five_stats(history):
    if not history:
        return 0.0, 0.0, 0.0, 0
    values = list(history)[-5:]
    return (
        float(np.mean([v[0] for v in values])),
        float(np.mean([v[1] for v in values])),
        float(np.mean([v[2] for v in values])),
        len(values),
    )


def pair_features(home_history, away_history):
    hp, hgf, hga, hn = last_five_stats(home_history)
    ap, agf, aga, an = last_five_stats(away_history)
    return dict(zip(FEATURES, [hp, ap, hgf, agf, hga, aga, hn, an], strict=True))


def create_training_rows(matches: pd.DataFrame) -> pd.DataFrame:
    """Commit results only after the entire calendar day has been scored."""
    required = ["league", "date", "home", "away", "home_goals", "away_goals"]
    if not set(required) <= set(matches):
        raise ValueError("Incomplete match schema")
    df = matches.copy()
    df["date"] = pd.to_datetime(df.date, utc=True, errors="coerce").dt.normalize()
    for col in ["home_goals", "away_goals"]:
        g = pd.to_numeric(df[col], errors="coerce")
        df[col] = g.where((g >= 0) & (g % 1 == 0))
    df = df.dropna(subset=required).drop_duplicates(subset=required)
    if df.duplicated(required[:4]).any():
        raise ValueError("Conflicting results")
    if "season" not in df:
        df["season"] = df.date.dt.year - (df.date.dt.month < 7).astype(int)
    histories = defaultdict(lambda: deque(maxlen=5))
    output = []
    for date, block in df.sort_values(required[:4]).groupby("date"):
        pending = []
        for m in block.itertuples(index=False):
            hg, ag = int(m.home_goals), int(m.away_goals)
            h, a = [histories[m.league, m.season, normalize_team(c)] for c in (m.home, m.away)]
            if min(len(h), len(a)) >= 3:
                output.append(
                    dict(
                        pair_features(h, a),
                        league=m.league,
                        season=m.season,
                        date=date,
                        home=m.home,
                        away=m.away,
                        actual="H" if hg > ag else "A" if ag > hg else "D",
                    )
                )
            pending.extend(
                [
                    (h, (3 if hg > ag else int(hg == ag), hg, ag)),
                    (a, (3 if ag > hg else int(ag == hg), ag, hg)),
                ]
            )
        for history, record in pending:
            history.append(record)
    return pd.DataFrame(output)


def percentages(probs: dict) -> list[float]:
    v = np.array([probs[k] for k in "HDA"])
    if not np.isfinite(v).all() or (v < 0).any() or not np.isclose(v.sum(), 1):
        raise ValueError("Invalid distribution")
    scaled = 1000 * v / v.sum()
    units = np.floor(scaled).astype(int)
    units[np.argsort(units - scaled)[: 1000 - units.sum()]] += 1
    return (units / 10).tolist()


def predict_upcoming(fixtures: pd.DataFrame, league: str, model, now=None):
    """Upcoming match forecasts using only this season's already-completed games.

    This is deliberately unavailable for MLS: model was not trained on MLS.
    Do not interpret these estimates as guaranteed outcomes.
    """
    if league == "MLS" or fixtures.empty:
        return pd.DataFrame()
    required = {"Date", "Home", "Away", "Home goals", "Away goals", "Status"}
    if not required.issubset(fixtures.columns):
        return pd.DataFrame()
    current = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    if current.tzinfo is None:
        current = current.tz_localize("UTC")
    histories = defaultdict(lambda: deque(maxlen=5))
    results = []
    for _, row in fixtures.sort_values("Date").iterrows():
        if pd.isna(row["Date"]):
            continue
        hk, ak = normalize_team(row["Home"]), normalize_team(row["Away"])
        if row["Status"] == "FT" and row["Date"] < current:
            if pd.isna(row["Home goals"]) or pd.isna(row["Away goals"]):
                continue
            hg, ag = int(row["Home goals"]), int(row["Away goals"])
            histories[hk].append((3 if hg > ag else (1 if hg == ag else 0), hg, ag))
            histories[ak].append((3 if ag > hg else (1 if hg == ag else 0), ag, hg))
        elif row["Status"] == "NS" and row["Date"] >= current:
            if len(histories[hk]) < 3 or len(histories[ak]) < 3:
                continue
            features = pair_features(histories[hk], histories[ak])
            vector = pd.DataFrame([features], columns=FEATURES)
            probabilities = dict(zip(model.classes_, model.predict_proba(vector)[0], strict=True))
            hp, dp, ap = percentages(probabilities)
            results.append(
                {
                    "Date": row["Date"],
                    "Home": row["Home"],
                    "Away": row["Away"],
                    "Home win %": hp,
                    "Draw %": dp,
                    "Away win %": ap,
                }
            )
    return pd.DataFrame(results)
