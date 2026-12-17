"""FootballIQ providers. Translate disparate APIs into the app's common format.

European competitions: documented, authenticated football-data.org API v4.
MLS: optional unofficial ESPN feed, best effort and not guaranteed to work.
No credentials are logged or placed into URLs.
"""

import requests

FOOTBALL_DATA_BASE = "https://api.football-data.org/v4"
ESPN_API_VERSION = 2
ESPN_STANDINGS = f"https://site.api.espn.com/apis/v{ESPN_API_VERSION}/sports/soccer/usa.1/standings"
ESPN_SOCCER = f"https://site.api.espn.com/apis/site/v{ESPN_API_VERSION}/sports/soccer"
ESPN_SCOREBOARD = f"{ESPN_SOCCER}/usa.1/scoreboard"


class FootballAPIError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def fetch_json(url, *, params=None, headers=None):
    try:
        response = requests.get(
            url, params=params, headers=headers, timeout=15, allow_redirects=False
        )
        if response.is_redirect:
            raise FootballAPIError("Unexpected redirect")
        if response.status_code == 429:
            wait = response.headers.get("X-RequestCounter-Reset", "60")
            raise FootballAPIError(
                f"API rate limit reached; wait about {wait} seconds before retrying", 429
            )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise FootballAPIError("Unexpected API response: expected JSON object")
    except requests.HTTPError as exc:
        code = exc.response.status_code if exc.response is not None else "unknown"
        # Never put the request headers, tokens or the full response in the UI.
        raise FootballAPIError(
            f"Provider returned HTTP {code}. Check API access and league coverage", code
        ) from exc
    except (requests.RequestException, ValueError) as exc:
        raise FootballAPIError(f"Provider request failed: {type(exc).__name__}") from exc
    if payload.get("error") or payload.get("errors"):
        raise FootballAPIError("Provider reported an API error. Check your plan and request")
    return payload


def _common_table(rows):
    """Convert simple standings rows to the API-Football-like shape used by data.py."""
    converted = []
    for entry in rows:
        converted.append(
            {
                "rank": entry.get("position"),
                "team": {"name": entry.get("team"), "logo": entry.get("crest")},
                "points": entry.get("points"),
                "goalsDiff": entry.get("goal_difference"),
                "all": {
                    "played": entry.get("played"),
                    "win": entry.get("won"),
                    "draw": entry.get("draw"),
                    "lose": entry.get("lost"),
                    "goals": {"for": entry.get("gf"), "against": entry.get("ga")},
                },
            }
        )
    return [{"league": {"standings": [converted]}}] if converted else []


def _common_match(
    date, home, away, home_score, away_score, status, home_crest=None, away_crest=None
):
    return {
        "fixture": {"date": date, "status": {"short": status}},
        "teams": {
            "home": {"name": home, "logo": home_crest},
            "away": {"name": away, "logo": away_crest},
        },
        "goals": {"home": home_score, "away": away_score},
    }


def normalize_football_data_standings(payload):
    tables = payload.get("standings") or []
    total = next((s for s in tables if s.get("type") == "TOTAL"), None)
    if total is None:
        total = tables[0] if tables else {}
    rows = []
    for e in total.get("table", []):
        rows.append(
            {
                "position": e.get("position"),
                "team": (e.get("team") or {}).get("name"),
                "crest": (e.get("team") or {}).get("crest"),
                "played": e.get("playedGames"),
                "won": e.get("won"),
                "draw": e.get("draw"),
                "lost": e.get("lost"),
                "gf": e.get("goalsFor"),
                "ga": e.get("goalsAgainst"),
                "goal_difference": e.get("goalDifference"),
                "points": e.get("points"),
            }
        )
    return _common_table(rows)


def normalize_football_data_matches(payload):
    matches = []
    for e in payload.get("matches") or []:
        home = (e.get("homeTeam") or {}).get("name")
        away = (e.get("awayTeam") or {}).get("name")
        if not (home and away and e.get("utcDate")):
            continue
        status = e.get("status")
        common_status = (
            "FT" if status == "FINISHED" else "NS" if status in {"TIMED", "SCHEDULED"} else status
        )
        score = (e.get("score") or {}).get("fullTime") or {}
        matches.append(
            _common_match(
                e["utcDate"],
                home,
                away,
                score.get("home"),
                score.get("away"),
                common_status,
                (e.get("homeTeam") or {}).get("crest"),
                (e.get("awayTeam") or {}).get("crest"),
            )
        )
    return matches


def european_snapshot(league, token):
    if not token or token.startswith("PUT_"):
        raise FootballAPIError("Add a new FOOTBALL_DATA_TOKEN to .streamlit/secrets.toml")
    base = f"{FOOTBALL_DATA_BASE}/competitions/{league['id']}"
    headers = {"X-Auth-Token": token}
    params = {"season": league["season"]}
    table = fetch_json(f"{base}/standings", headers=headers, params=params)
    games = fetch_json(f"{base}/matches", headers=headers, params=params)
    return {
        "standings": normalize_football_data_standings(table),
        "fixtures": normalize_football_data_matches(games),
        "data_source": "football-data.org",
        "season": league["season"],
    }


def _espn_stat(stats, *names):
    wanted = {n.lower() for n in names}
    for stat in stats or []:
        if (
            str(stat.get("name", "")).lower() in wanted
            or str(stat.get("abbreviation", "")).lower() in wanted
        ):
            val = stat.get("value", stat.get("displayValue"))
            try:
                return float(val) if val is not None else None
            except (TypeError, ValueError):
                return None
    return None


def _espn_logo(team):
    logos = team.get("logos") or []
    return (logos[0].get("href") if logos else None) or team.get("logo")


def normalize_espn_standings(payload):
    """Best-effort because ESPN's feed is undocumented and may change."""
    groups = payload.get("children") or [payload]
    entries = []
    for group in groups:
        entries.extend((group.get("standings") or {}).get("entries") or [])
    rows = []
    for rank, item in enumerate(entries, start=1):
        stats = item.get("stats", [])
        team = item.get("team") or {}
        name = team.get("displayName") or team.get("name")
        if not name:
            continue
        rows.append(
            {
                "position": _espn_stat(stats, "rank") or rank,
                "team": name,
                "crest": _espn_logo(team),
                "played": _espn_stat(stats, "gamesPlayed", "GP"),
                "won": _espn_stat(stats, "wins", "W"),
                "draw": _espn_stat(stats, "ties", "draws", "D"),
                "lost": _espn_stat(stats, "losses", "L"),
                "gf": _espn_stat(stats, "pointsFor", "goalsFor", "GF"),
                "ga": _espn_stat(stats, "pointsAgainst", "goalsAgainst", "GA"),
                "goal_difference": _espn_stat(stats, "pointDifferential", "goalDifference", "GD"),
                "points": _espn_stat(stats, "points", "PTS"),
            }
        )
    return _common_table(rows)


def normalize_espn_matches(payload):
    results = []
    for event in payload.get("events") or []:
        event_competitions = event.get("competitions") or []
        if not event_competitions:
            continue
        competitors = event_competitions[0].get("competitors") or []
        home = next((c for c in competitors if c.get("homeAway") == "home"), {})
        away = next((c for c in competitors if c.get("homeAway") == "away"), {})
        name_home = (home.get("team") or {}).get("displayName")
        name_away = (away.get("team") or {}).get("displayName")
        date = event.get("date")
        if not (name_home and name_away and date):
            continue
        s = (event.get("status") or {}).get("type") or {}
        code = "FT" if s.get("completed") else "NS" if s.get("state") == "pre" else "LIVE"

        def score_int(c):
            try:
                return int(c.get("score"))
            except (TypeError, ValueError):
                return None

        results.append(
            _common_match(
                date,
                name_home,
                name_away,
                score_int(home),
                score_int(away),
                code,
                _espn_logo(home.get("team") or {}),
                _espn_logo(away.get("team") or {}),
            )
        )
    return results


def mls_snapshot(league):
    """MLS is experimental. ESPN has no published stable API contract for this feed."""
    standing_payload = fetch_json(ESPN_STANDINGS, params={"season": league["season"]})
    # ESPN date filter support may differ over time. These data must be checked in the UI.
    matches_payload = fetch_json(
        ESPN_SCOREBOARD, params={"dates": str(league["season"]), "limit": 1000}
    )
    return {
        "standings": normalize_espn_standings(standing_payload),
        "fixtures": normalize_espn_matches(matches_payload),
        "data_source": "ESPN unofficial feed (experimental)",
        "season": league["season"],
    }


def get_league_snapshot(league, api_key):
    if league["provider"] == "football-data.org":
        return european_snapshot(league, api_key)
    if league["provider"] == "espn-experimental":
        return mls_snapshot(league)
    raise FootballAPIError("Unsupported data provider")
