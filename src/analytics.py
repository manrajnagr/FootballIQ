"""Team perspectives derived only from scored full-time fixtures."""

import numpy as np
import pandas as pd


def archive(df: pd.DataFrame, league: str, season: int) -> pd.DataFrame:
    games = (
        df[(df.league == league) & (df.season == season)]
        .rename(
            columns={
                "date": "Date",
                "home": "Home",
                "away": "Away",
                "home_goals": "Home goals",
                "away_goals": "Away goals",
            }
        )
        .copy()
    )
    games["Date"] = pd.to_datetime(games.Date, utc=True)
    return games.assign(Status="FT").sort_values("Date")


def perspectives(fixtures: pd.DataFrame) -> pd.DataFrame:
    cols = ["Date", "Team", "Opponent", "Venue", "GF", "GA", "Result", "Pts"]
    if fixtures.empty:
        return pd.DataFrame(columns=cols)
    done = fixtures[fixtures.Status == "FT"].dropna(
        subset=["Date", "Home", "Away", "Home goals", "Away goals"]
    )
    frames = []
    for side, opp in [("Home", "Away"), ("Away", "Home")]:
        frame = done[["Date", side, opp, side + " goals", opp + " goals"]].copy()
        frame.columns = ["Date", "Team", "Opponent", "GF", "GA"]
        frames.append(frame.assign(Venue=side))
    both = pd.concat(frames, ignore_index=True).sort_values("Date", kind="stable")
    both["Result"] = np.select([both.GF > both.GA, both.GF < both.GA], ["W", "L"], default="D")
    both["Pts"] = both.Result.map({"W": 3, "D": 1, "L": 0})
    return both[cols]


def summarize(rows: pd.DataFrame) -> pd.DataFrame:
    if rows.empty:
        return pd.DataFrame()
    df = rows.assign(Won=rows.Result == "W", Drawn=rows.Result == "D", Lost=rows.Result == "L")
    group = df.groupby("Team")
    table = group[["Won", "Drawn", "Lost", "GF", "GA", "Pts"]].sum().astype(int)
    table["Played"] = group.size()
    table["Last five"] = group.Result.agg(lambda s: " ".join(s.tail(5)))
    table["Goal difference"] = table.GF - table.GA
    table["GF / match"] = table.GF / table.Played
    table["GA / match"] = table.GA / table.Played
    table = table.sort_values(
        ["Pts", "Goal difference", "GF"], ascending=False, kind="stable"
    ).reset_index()
    table["Position"] = np.arange(1, len(table) + 1)
    return table.rename(columns={"GF": "Goals for", "GA": "Goals against", "Pts": "Points"})


def comparison(rows: pd.DataFrame, teams: list[str]) -> pd.DataFrame:
    frames = []
    for label in ["Overall", "Home", "Away"]:
        cut = rows[rows.Team.isin(teams)]
        t = summarize(cut if label == "Overall" else cut[cut.Venue == label])
        if not t.empty:
            frames.append(t.assign(Venue=label))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames)[
        [
            "Team",
            "Venue",
            "Played",
            "Won",
            "Drawn",
            "Lost",
            "Points",
            "GF / match",
            "GA / match",
            "Last five",
        ]
    ].round(2)
