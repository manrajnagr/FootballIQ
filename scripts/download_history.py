"""Fetch fixed OpenFootball sources. Never publish a partial refresh."""

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import EUROPEAN_CODES  # noqa: E402

REV = "254520874b77d916d77ce64888e7889963b4efc6"
BASE = f"https://raw.githubusercontent.com/openfootball/football.json/{REV}"


def fetch(spec: tuple) -> tuple:
    year, league, code = spec
    url = f"{BASE}/{year}-{str(year + 1)[2:]}/{code}.json"
    with requests.Session() as client:
        client.mount(
            "https://",
            HTTPAdapter(
                max_retries=Retry(
                    total=2, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503]
                )
            ),
        )
        response = client.get(url, timeout=25)
        response.raise_for_status()
        games = response.json()["matches"]
    rows = []
    for m in games:
        raw = m.get("score")
        score = raw.get("ft") if isinstance(raw, dict) else raw
        if not (
            isinstance(score, list)
            and len(score) == 2
            and all(type(g) is int and g >= 0 for g in score)
            and all(m.get(k) for k in ("team1", "team2", "date"))
        ):
            continue
        rows.append([league, year, m["date"], m["team1"], m["team2"], *score])
    if not rows:
        raise ValueError(url)
    print(league, year, len(rows), flush=True)
    return rows, dict(
        url=url,
        sha256=hashlib.sha256(response.content).hexdigest(),
        records=len(games),
        used=len(rows),
    )


def main() -> None:
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    jobs = [(y, k, v) for y in range(2021, 2026) for k, v in EUROPEAN_CODES.items()]
    with ThreadPoolExecutor(4) as pool:
        groups, manifest = zip(*pool.map(fetch, jobs), strict=False)
    df = pd.DataFrame(
        [r for group in groups for r in group],
        columns="league season date home away home_goals away_goals".split(),
    ).drop_duplicates()
    if df.duplicated(["league", "date", "home", "away"]).any():
        raise ValueError("Conflicting scores")
    pd.to_datetime(df.date, errors="raise")
    tmp = data / "history.tmp"
    df.sort_values(["date", "league", "home", "away"]).to_csv(tmp, index=False, lineterminator="\n")
    tmp.replace(data / "history.csv")
    (data / "sources.json").write_text(json.dumps(manifest, indent=2))
    print(len(df))


if __name__ == "__main__":
    main()
