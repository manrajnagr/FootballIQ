"""Clean API-Football responses into simple Pandas dataframes."""

import pandas as pd


def standings_frame(response):
    if not response:
        return pd.DataFrame()
    rows = []
    for group in response[0].get("league", {}).get("standings", []):
        for item in group:
            rows.append(
                {
                    "Position": item.get("rank"),
                    "Team": item.get("team", {}).get("name"),
                    "Crest": item.get("team", {}).get("logo"),
                    "Played": item.get("all", {}).get("played"),
                    "Won": item.get("all", {}).get("win"),
                    "Drawn": item.get("all", {}).get("draw"),
                    "Lost": item.get("all", {}).get("lose"),
                    "Goals for": item.get("all", {}).get("goals", {}).get("for"),
                    "Goals against": item.get("all", {}).get("goals", {}).get("against"),
                    "Goal difference": item.get("goalsDiff"),
                    "Points": item.get("points"),
                }
            )
    return pd.DataFrame(rows)


def fixtures_frame(response):
    rows = []
    for item in response:
        fixture = item.get("fixture", {})
        home = item.get("teams", {}).get("home", {})
        away = item.get("teams", {}).get("away", {})
        goals = item.get("goals", {})
        status = fixture.get("status", {}).get("short")
        rows.append(
            {
                "Date": fixture.get("date"),
                "Home": home.get("name"),
                "Home crest": home.get("logo"),
                "Away": away.get("name"),
                "Away crest": away.get("logo"),
                "Home goals": goals.get("home"),
                "Away goals": goals.get("away"),
                "Status": status,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["Date"] = pd.to_datetime(df["Date"], utc=True, errors="coerce")
    df = df.dropna(subset=["Date", "Home", "Away"])
    for col in ["Home goals", "Away goals"]:
        value = pd.to_numeric(df[col], errors="coerce")
        df[col] = value.where((value >= 0) & (value % 1 == 0))
    valid = df["Home"].ne(df["Away"]) & (
        df.Status.ne("FT") | df[["Home goals", "Away goals"]].notna().all(axis=1)
    )
    return (
        df[valid]
        .drop_duplicates(["Date", "Home", "Away", "Status", "Home goals", "Away goals"])
        .drop_duplicates(["Date", "Home", "Away"], keep=False)
        .sort_values("Date")
    )


def fill_missing_crests(standings, fixtures):
    """Use the fixture feed as a fallback for teams missing standings crests."""
    if standings is None or standings.empty or "Crest" not in standings.columns:
        return standings
    if fixtures is None or fixtures.empty:
        return standings
    found = {}
    for _, game in fixtures.iterrows():
        for team_key, logo_key in (("Home", "Home crest"), ("Away", "Away crest")):
            team = game.get(team_key)
            logo = game.get(logo_key)
            if isinstance(team, str) and isinstance(logo, str) and logo:
                found.setdefault(team, logo)
    fixed = standings.copy()
    fixed["Crest"] = fixed.apply(
        lambda row: (
            row["Crest"]
            if isinstance(row["Crest"], str) and row["Crest"]
            else found.get(row["Team"])
        ),
        axis=1,
    )
    return fixed
