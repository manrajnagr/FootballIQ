"""Clickable fixtures and a self-contained match detail workspace."""

from collections import Counter
from html import escape

import pandas as pd
import streamlit as st

from src.crests import resolve
from src.match_data import RICH, attempt, dense, identity, index, summary
from src.pitch import formation_html, heatmap
from src.standings_zones import crest_html, safe_image_url


def select(game: dict, section: str = "Lineups") -> None:
    st.session_state.focus = game
    st.session_state.detail_section = section


def close() -> None:
    st.session_state.pop("focus", None)


def match_list(
    games: pd.DataFrame, zone: str, past: bool, kind: str = "results", prefix: str = "list"
) -> None:
    if games.empty:
        st.info("No matches for this selection.")
        return
    day = None
    for g in games.to_dict("records"):
        local = g["Date"].tz_convert("UTC" if past else zone)
        if local.date() != day:
            day = local.date()
            st.caption(
                local.strftime("%a, %d %b") if prefix != "list" else local.strftime("%A, %d %B %Y")
            )
        label = (
            f"{int(g['Home goals'])} – {int(g['Away goals'])}"
            if kind == "results"
            else local.strftime("%H:%M %Z")
        )

        def badge(k, g=g):
            url = safe_image_url(g.get(k + " crest"))
            return f"![]({url})" if url else ""

        home = escape(g["Home"])
        away = escape(g["Away"])
        left = f"{home} {badge('Home')}".strip()
        right = f"{badge('Away')} {away}".strip()
        text = f"*{left}* **{label}** *{right}*"
        if prefix in ("featured", "next"):
            home_line = f"{badge('Home')} {home}".strip()
            away_line = f"{badge('Away')} {away}".strip()
            if kind == "results":
                text = f"*{home_line}* **{int(g['Home goals'])}** *{away_line}* **{int(g['Away goals'])}**"
            else:
                text = f"*{home_line}* **{local:%H:%M}** *{away_line}*"

        st.button(
            text,
            key=f"game_{prefix}_{identity(g)}",
            on_click=select,
            args=(g,),
            width="stretch",
            help="Open match details",
        )


def lineup(g: dict, detail: dict):
    st.caption("Both teams face up the pitch. Positions are approximate.")
    for side, col in zip(["home", "away"], st.columns(2), strict=True):
        with col:
            roster = detail.get("sides", {}).get(side, {})
            people = roster.get("players", [])
            shape = roster.get("shape", "")
            st.html(f'<div class="clubtitle">{escape(g[side.title()])}<b>{escape(shape)}</b></div>')
            if not people or not any(p["starter"] for p in people):
                st.info("Starting lineup unavailable for this fixture.")
                continue
            pitch = formation_html(roster, side == "home")
            if pitch:
                st.html(pitch)

            def sheet(players):
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "#": p["num"],
                                "Player": p["name"],
                                "Role": p["role"],
                                "Status": "Starter"
                                if p["starter"]
                                else "Came on"
                                if p["used"]
                                else "Bench",
                            }
                            for p in players
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )

            if not pitch:
                sheet([p for p in people if p["starter"]])
            bench = [p for p in people if not p["starter"]]
            if bench:
                st.markdown("#### Substitutes")
                sheet(bench)


def stats(g: dict, detail: dict):
    values = detail.get("stats", {})
    home, away = values.get("home", {}), values.get("away", {})
    if home and away:
        for metric, v in home.items():
            if metric not in away:
                continue
            try:
                a, b = float(v), float(away[metric])
            except (TypeError, ValueError):
                continue
            if not 0 <= a <= 10000 or not 0 <= b <= 10000:
                continue
            pct = a / (a + b) * 100 if a + b else 0
            st.html(
                f'<div class="metricrow"><b>{a:g}</b>{escape(metric)}<b>{b:g}</b></div><div class="track" style="background:{"#87aaff" if a + b else "#223649"}"><div style="width:{pct}%"></div></div>'
            )
    else:
        st.info("No team totals reported.")
    rows = []
    for k, r in detail.get("sides", {}).items():
        for p in r["players"]:
            if not p["stats"] or not (p["used"] or p["starter"]):
                continue
            s = p["stats"]
            rows.append(
                [
                    g[k.title()],
                    p["name"],
                    s.get("totalGoals"),
                    s.get("goalAssists"),
                    s.get("totalShots"),
                    s.get("shotsOnTarget"),
                    s.get("foulsCommitted"),
                    s.get("yellowCards"),
                ]
            )
    if rows:
        st.subheader("Player stats")
        st.dataframe(
            pd.DataFrame(
                rows,
                columns=[
                    "Club",
                    "Player",
                    "Goals",
                    "Assists",
                    "Shots",
                    "On target",
                    "Fouls",
                    "Yellows",
                ],
            ),
            hide_index=True,
            width="stretch",
        )


def player_map(g: dict, league: str, year: int, detail: dict):
    path = RICH.get((league, year))
    uid = attempt(index, path).get(identity(g)) if path else None
    rich = attempt(dense, uid) if uid else {}
    points = rich.get("points") or detail.get("points", [])
    if not points:
        st.info(
            "No verified event coordinates for this game. Open the featured match in the sidebar for a detailed example."
        )
        return
    clubs = rich.get("clubs") or {
        p["name"]: g[k.title()] for k, r in detail["sides"].items() for p in r["players"]
    }
    st.subheader("Player event heatmap")
    if rich:
        st.caption(
            "Source · StatsBomb Open Data · Start locations of selected actions, including passes, carries and pressures. Coordinates are team-relative."
        )
    else:
        st.caption(
            "Source · ESPN · Limited to attributed shots and fouls. A player with no recorded locations is omitted. Foul participants share the incident location."
        )
    st.caption(
        "This shows recorded actions, not continuous movement. Colors scale to the peak for this selection."
    )
    counts = Counter(p[0] for p in points)
    names = [n for n, c in counts.most_common()]
    a, b, c = st.columns([2, 1, 1])
    name = a.selectbox("Player", names, format_func=lambda n: f"{n} · {clubs[n]} ({counts[n]})")
    selected = [p for p in points if p[0] == name]
    kind = b.selectbox("Action", ["All actions", *sorted({p[1] for p in selected})])
    half = c.selectbox("Period", ["Full match", "First half", "Second half"])
    subset = [
        p
        for p in selected
        if (kind == "All actions" or kind == p[1])
        and (half == "Full match" or p[4] == (1 if half == "First half" else 2))
    ]
    if not subset:
        st.info("No events for this combination.")
        return
    plot, counts_col = st.columns([2.4, 1])
    with counts_col:
        st.metric("Mapped events", len(subset))
        st.toggle("Show locations", value=True, key="show_points")
        st.dataframe(
            pd.DataFrame(Counter(p[1] for p in subset).most_common(), columns=["Action", "Count"]),
            hide_index=True,
            width="stretch",
        )
        if len(subset) < 10:
            st.caption("Small sample. Read individual dots before interpreting clusters.")
    with plot:
        st.plotly_chart(
            heatmap(subset, st.session_state.show_points),
            width="stretch",
            config={"displayModeBar": False},
        )
        st.html('<div class="scale">Low density <i></i> High density</div>')
    if rich:
        st.html(
            '<div style="display:flex;gap:10px;align-items:center"><img width="26" height="26" src="https://static.hudl.com/craft/productAssets/statsbomb_icon.svg" alt="StatsBomb"><small>Event data provided by StatsBomb</small></div>'
        )
        st.caption(
            "[StatsBomb Open Data](https://github.com/statsbomb/open-data) · [Attribution and media pack](https://statsbomb.com/media-pack/)"
        )


def details(g: dict, league: str, year: int, zone: str, past: bool, rows: pd.DataFrame) -> None:
    from src.views import form_chart

    st.button("Back to matches", on_click=close, icon=":material/arrow_back:")
    with st.spinner("Loading match…"):
        d = attempt(summary, league, identity(g), past)
    season = str(year) if league == "MLS" else f"{year}/{str(year + 1)[-2:]}"
    date = g["Date"].tz_convert("UTC" if past else zone)
    stamp = date.strftime("%d %b %Y" if past else "%d %b %Y · %H:%M %Z")
    score = f"{int(g['Home goals'])} – {int(g['Away goals'])}" if g["Status"] == "FT" else "vs"

    def club(k):
        url = resolve(league, g[k], g.get(k + " crest"), d.get("crests", {}).get(k.lower()))
        return f"<div>{crest_html(url, g[k], 52)}<strong>{escape(g[k])}</strong></div>"

    st.html(
        f'<div class="clash">{club("Home")}<div><small>{escape(league)} · {season}</small><b>{score}</b><small>{stamp}</small></div>{club("Away")}</div>'
    )
    section = st.radio(
        "Match detail",
        ["Lineups", "Stats", "Timeline", "Heatmaps", "Form"],
        horizontal=True,
        key="detail_section",
        label_visibility="collapsed",
    )
    if section == "Form":
        form_chart(rows, g)
        return
    if d:
        venue = [
            d.get("venue"),
            f"{d['attendance']:,} attending" if isinstance(d.get("attendance"), int) else None,
        ]
        st.caption(" · ".join([v for v in venue if v] + ["Match details via ESPN"]))
    else:
        st.caption("No verified report available. Team form still works from the season data.")
    if section == "Lineups":
        if g["Status"] != "FT":
            st.caption("Scheduled fixture. Lineups may only appear near kickoff.")
        lineup(g, d)
    elif section == "Stats":
        stats(g, d)
    elif section == "Timeline":
        if d.get("timeline"):
            st.dataframe(
                pd.DataFrame(d["timeline"], columns=["Minute", "Event", "Players", "Club"]),
                hide_index=True,
                width="stretch",
                height="content",
            )
            st.caption("Substitutions list the incoming player first.")
        else:
            st.info("No match events available.")
    else:
        player_map(g, league, year, d)
