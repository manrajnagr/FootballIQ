"""Match identity checks and explicit allowlists for event feeds."""

import json
import logging
import re
import unicodedata
from collections import Counter
from datetime import timedelta

import requests
import streamlit as st

from src.api import ESPN_SOCCER, _espn_logo, fetch_json

CODES = {
    "Premier League": "eng.1",
    "Bundesliga": "ger.1",
    "La Liga": "esp.1",
    "Serie A": "ita.1",
    "Ligue 1": "fra.1",
    "MLS": "usa.1",
}
ESP = ESPN_SOCCER
OPEN = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
RICH = {("Bundesliga", 2023): "9/281", ("Ligue 1", 2022): "7/235", ("Ligue 1", 2021): "7/108"}
ALIASES = {
    "brightonhovealbion": "brighton",
    "brightonandhovealbion": "brighton",
    "wolverhamptonwanderers": "wolves",
    "tottenhamhotspur": "tottenham",
    "manunited": "manchesterunited",
    "manutd": "manchesterunited",
    "nottmforest": "nottinghamforest",
    "parissaintgermain": "psg",
    "parissg": "psg",
    "olympiquedemarseille": "marseille",
    "olympiquemarseille": "marseille",
    "olympiquelyonnais": "lyon",
    "strasbourgalsace": "strasbourg",
    "racingclubdelens": "lens",
    "staderennais": "rennes",
    "rennais": "rennes",
    "girondinsbordeaux": "bordeaux",
    "clermontfoot": "clermont",
    "clermontfoot63": "clermont",
    "stadebrestois29": "brest",
    "stadebrestois": "brest",
    "stadedereims": "reims",
    "lilleosc": "lille",
    "angerssco": "angers",
    "montpellierhsc": "montpellier",
    "estactroyes": "troyes",
    "ognice": "nice",
    "ogcnice": "nice",
    "ajauxerre": "auxerre",
    "saintetienne": "stetienne",
    "bayer04leverkusen": "leverkusen",
    "bayerleverkusen": "leverkusen",
    "bayernmunchen": "bayernmunich",
    "bayernmunich": "bayernmunich",
    "bayernmunchenag": "bayernmunich",
    "koln": "cologne",
    "mainz05": "mainz",
    "darmstadt98": "darmstadt",
    "tsg1899hoffenheim": "hoffenheim",
    "tsghoffenheim": "hoffenheim",
    "borussiamgladbach": "borussiamonchengladbach",
    "borussiamoenchengladbach": "borussiamonchengladbach",
    "stpauli1910": "stpauli",
    "internazionalemilano": "inter",
    "internazionale": "inter",
    "intermilan": "inter",
    "milano": "milan",
    "acffiorentina": "fiorentina",
    "hellasverona": "verona",
    "atleticodemadrid": "atleticomadrid",
    "clubatleticodemadrid": "atleticomadrid",
    "athleticclub": "athleticbilbao",
    "athleticclubdebilbao": "athleticbilbao",
    "realbetisbalompie": "realbetis",
    "realsociedaddefutbol": "realsociedad",
    "rayovallecanodemadrid": "rayovallecano",
    "espanyoldebarcelona": "espanyol",
    "celtadevigo": "celtavigo",
    "deportivoalaves": "alaves",
    "1899hoffenheim": "hoffenheim",
    "athletic": "athleticbilbao",
    "realvalladolid": "valladolid",
}


def club(text: str) -> str:
    name = unicodedata.normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    name = re.sub(r"^1\.\s*", "", name)
    name = re.sub(
        r"^(?:fc|afc|ac|as|rc|rcd|cd|ca|ud|us|uc|ss|ssc|vfl|vfb|sv|sc|fsv|tsg)\s+", "", name
    )
    name = re.sub(r"\s+(?:fc|cf|afc|bc|calcio|cfc|ud|ac|sv|club)?\s*(?:18\d\d|19\d\d)?$", "", name)
    name = re.sub(r"\s+(?:fc|cf|afc|bc|calcio|cfc|ud|ac|sv)$", "", name)
    key = re.sub("[^a-z0-9]", "", name)
    return ALIASES.get(key, key)


def identity(game: dict) -> tuple:
    return (
        game["Date"].date().isoformat(),
        club(game["Home"]),
        club(game["Away"]),
        int(game["Home goals"]) if game["Status"] == "FT" else None,
        int(game["Away goals"]) if game["Status"] == "FT" else None,
    )


def agrees(comp: dict, key: tuple, archive: bool) -> bool:
    date, h, a, hg, ag = key
    teams = {t["homeAway"]: t for t in comp.get("competitors", []) if "homeAway" in t}
    if not all(k in teams for k in ["home", "away"]):
        return False
    if (club(teams["home"]["team"]["displayName"]), club(teams["away"]["team"]["displayName"])) != (
        h,
        a,
    ):
        return False
    import datetime

    if abs(
        (datetime.date.fromisoformat(comp["date"][:10]) - datetime.date.fromisoformat(date)).days
    ) > int(archive):
        return False
    return hg is None or (str(teams["home"].get("score")), str(teams["away"].get("score"))) == (
        str(hg),
        str(ag),
    )


def bounded(v, maximum):
    return type(v) in (int, float) and 0 <= v <= maximum


def located_plays(comments: list, people: list) -> list:
    """Only first named shooters and foul participants, never an inferred assist location."""
    names = Counter(p["name"] for p in people)
    points = []
    seen = set()
    for c in comments:
        play = c.get("play") or {}
        uid = play.get("id")
        if not uid or uid in seen:
            continue
        x, y = play.get("fieldPositionX"), play.get("fieldPositionY")
        if not bounded(x, 100) or not bounded(y, 100):
            continue
        kind = play.get("type", {}).get("type", "")
        if kind == "foul":
            labels = ["Foul committed", "Foul won"]
        elif kind.startswith("shot-") or kind in (
            "goal",
            "penalty---scored",
            "penalty---missed",
            "penalty---saved",
            "goal---header",
        ):
            labels = ["Shot"]
        else:
            continue
        seen.add(uid)
        for part, label in zip(play.get("participants", []), labels, strict=False):
            name = part.get("athlete", {}).get("displayName")
            if names[name] == 1:
                points.append((name, label, x, y, play.get("period", {}).get("number")))
    return points


STATS = {
    "possessionPct": "Possession %",
    "totalShots": "Shots",
    "shotsOnTarget": "On target",
    "wonCorners": "Corners",
    "totalPasses": "Passes",
    "accuratePasses": "Completed passes",
    "foulsCommitted": "Fouls",
    "offsides": "Offsides",
    "saves": "Saves",
    "yellowCards": "Yellow cards",
    "redCards": "Red cards",
}


def parse_summary(data: dict) -> dict:
    sides = {}
    for r in data.get("rosters") or []:
        people = []
        for p in r.get("roster") or []:
            a = p.get("athlete") or {}
            name = a.get("displayName") or a.get("fullName")
            if not name:
                continue
            metrics = {
                s["name"]: s.get("displayValue") for s in p.get("stats") or [] if "name" in s
            }
            people.append(
                dict(
                    name=name,
                    short=a.get("shortName") or name,
                    num=p.get("jersey", ""),
                    role=(p.get("position") or {}).get("abbreviation", ""),
                    starter=bool(p.get("starter")),
                    used=bool(p.get("subbedIn")),
                    stats=metrics,
                )
            )
        sides[r["homeAway"]] = dict(shape=r.get("formation") or "", players=people)
    box = {}
    for t in (data.get("boxscore") or {}).get("teams", []):
        box[str(t["team"]["id"])] = {
            STATS[s["name"]]: s.get("displayValue")
            for s in t.get("statistics", [])
            if s.get("name") in STATS
        }
    teams = data["header"]["competitions"][0]["competitors"]
    stats = {t["homeAway"]: box.get(str(t["team"]["id"]), {}) for t in teams}
    events = []
    for e in data.get("keyEvents") or []:
        k = e.get("type", {}).get("type", "")
        if not (e.get("scoringPlay") or "card" in k or "substitution" in k or "penalty" in k):
            continue
        names = [
            t["athlete"]["displayName"]
            for t in e.get("participants", [])
            if t.get("athlete", {}).get("displayName")
        ]
        events.append(
            [
                e.get("clock", {}).get("displayValue", ""),
                e["type"].get("text"),
                " / ".join(names),
                e.get("team", {}).get("displayName", ""),
            ]
        )
    info = data.get("gameInfo") or {}
    people = [p for side in sides.values() for p in side["players"]]
    return dict(
        crests={t["homeAway"]: _espn_logo(t["team"]) for t in teams},
        sides=sides,
        stats=stats,
        timeline=events,
        venue=(info.get("venue") or {}).get("fullName"),
        attendance=info.get("attendance"),
        points=located_plays(data.get("commentary", []), people),
    )


@st.cache_data(ttl=900, max_entries=128, show_spinner=False)
def scores(code: str, dates: str) -> list:
    return [
        e["competitions"][0]
        for e in fetch_json(f"{ESP}/{code}/scoreboard", params={"dates": dates}).get("events", [])
        if e.get("competitions")
    ]


@st.cache_data(ttl=600, max_entries=80, show_spinner=False)
def summary(league: str, key: tuple, archive: bool) -> dict:
    from datetime import date

    day = date.fromisoformat(key[0])
    code = CODES[league]
    dates = day.strftime("%Y%m%d")
    pool = [e for e in scores(code, dates) if agrees(e, key, archive or league == "MLS")]
    if not pool and league == "MLS":
        pool = [
            e
            for e in scores(code, (day - timedelta(days=1)).strftime("%Y%m%d"))
            if agrees(e, key, False)
        ]
    if len(pool) != 1:
        return {}
    uid = str(pool[0]["id"])
    if not uid.isdigit():
        return {}
    data = fetch_json(f"{ESP}/{code}/summary", params={"event": uid})
    if str(data["header"]["id"]) != uid or not agrees(
        data["header"]["competitions"][0], key, archive or league == "MLS"
    ):
        return {}
    return parse_summary(data)


def open_list(path: str) -> list:
    response = requests.get(f"{OPEN}/{path}.json", timeout=15)
    response.raise_for_status()
    records = response.json()
    if not isinstance(records, list):
        raise ValueError("Invalid event source")
    return records


@st.cache_data(ttl=86400, show_spinner=False)
def index(path: str) -> dict:
    return {
        (
            g["match_date"],
            club(g["home_team"]["home_team_name"]),
            club(g["away_team"]["away_team_name"]),
            g["home_score"],
            g["away_score"],
        ): g["match_id"]
        for g in open_list("matches/" + path)
    }


@st.cache_data(ttl=86400, max_entries=16, show_spinner=False)
def dense(uid: int) -> dict:
    if type(uid) is not int:
        raise ValueError("Invalid ID")
    points = []
    clubs = {}
    seen = set()
    for e in open_list(f"events/{uid}"):
        k = e["type"]["name"]
        name = (e.get("player") or {}).get("name")
        pos = e.get("location") or []
        if (
            not name
            or len(pos) < 2
            or e["id"] in seen
            or k
            not in {
                "Shot",
                "Pass",
                "Carry",
                "Ball Receipt*",
                "Dribble",
                "Interception",
                "Ball Recovery",
                "Clearance",
                "Pressure",
                "Duel",
            }
        ):
            continue
        if not bounded(pos[0], 120) or not bounded(pos[1], 80):
            continue
        seen.add(e["id"])
        clubs[name] = e["team"]["name"]
        points.append((name, k.rstrip("*"), pos[0] / 1.2, pos[1] / 0.8, e["period"]))
    return {"points": points, "clubs": clubs}


def attempt(fn, *args) -> dict:
    try:
        return fn(*args)
    except (
        RuntimeError,
        requests.RequestException,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
    ) as exc:
        logging.getLogger(__name__).warning(
            json.dumps({"feed": fn.__name__, "error": type(exc).__name__})
        )
        return {}
