"""Dashboard views. Date-only archives never invent kickoffs."""

import json
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import comparison, summarize
from src.evaluation import LinearModel
from src.fixtures_ui import fixtures_html, matches_for_view, recent_form
from src.match_view import match_list, select
from src.model import predict_upcoming
from src.services import ROOT
from src.standings_zones import crest_html, standings_table_html

PALETTE = ["#78ce94", "#84a8ff", "#f8b467"]


def chart(fig, height: int = 320) -> None:
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=12, t=12, b=4),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.22, title=""),
        font_color="#c1c6c9",
    )
    fig.update_yaxes(gridcolor="#303436")
    fig.update_layout(
        hoverlabel=dict(bgcolor="#232729", font_color="#edf6ff"), font_family="Arial, sans-serif"
    )
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


def cards(g: pd.DataFrame, zone: str, archive: bool, kind: str = "results") -> None:
    if g.empty:
        st.info("No matches for this selection.")
    elif archive:
        st.dataframe(
            g.assign(Date=g.Date.dt.date)[["Date", "Home", "Home goals", "Away goals", "Away"]],
            hide_index=True,
            width="stretch",
        )
    else:
        st.html(fixtures_html(g, tz_name=zone, kind=kind))


def overview(table, games, rows, league, team, zone, past):
    if table.empty:
        st.info("Standings unavailable.")
        return
    if team != "All clubs":
        st.subheader(team)
        splits = comparison(rows, [team])
        if not splits.empty:
            st.dataframe(splits, hide_index=True, width="stretch")
    with st.container(key="roundup"):
        standings_col, results_col = st.columns([2.2, 1], gap="medium")
        with standings_col:
            heading, options = st.columns([2, 1], vertical_alignment="center")
            heading.subheader("League standings")
            if past:
                st.caption(
                    "Reconstructed from results. Ties use goal difference then goals scored. Points deductions and league-specific rules are excluded."
                )
            extra = False
            if league != "MLS":
                with options.popover("Guide"):
                    st.caption(
                        "Zones indicate possible qualification and relegation places. Form runs from oldest to newest."
                    )
                    st.caption(
                        "P = played, GF = goals scored, GA = goals allowed, GD = goal difference."
                    )
                    if league != "Ligue 1":
                        extra = st.toggle("Explore a fifth Champions League spot")
            st.html(standings_table_html(table, league, forms=recent_form(games), extra_ucl=extra))
        with results_col:
            st.subheader("Recent matches")
            recent = matches_for_view(games, "results", team=team, limit=6)
            match_list(recent, zone, past, prefix="featured")
            upcoming = matches_for_view(games, "upcoming", team=team, limit=4)
            if not upcoming.empty:
                st.subheader("Next matches")
                match_list(upcoming, zone, past, kind="upcoming", prefix="next")
            st.button("All fixtures", on_click=go_fixtures, width="stretch")
    st.subheader("Points by club")
    chart(
        px.bar(
            table.sort_values("Points"),
            x="Points",
            y="Team",
            orientation="h",
            color_discrete_sequence=PALETTE,
        ),
        max(340, len(table) * 26),
    )


def go_fixtures() -> None:
    st.session_state.workspace = "Fixtures"


def compare(table, games, rows, teams, team, zone, past):
    if len(teams) < 2:
        st.info("Select a competition with at least two clubs.")
        return
    a, b = st.columns(2)
    if st.session_state.get("first_club") not in teams or st.session_state.get("compare_scope") != (
        team,
        tuple(teams),
    ):
        st.session_state.pop("first_club", None)
        st.session_state.compare_scope = (team, tuple(teams))
    first = a.selectbox(
        "First club", teams, index=teams.index(team) if team in teams else 0, key="first_club"
    )
    if (
        st.session_state.get("second_club") not in teams
        or st.session_state.get("second_club") == first
    ):
        st.session_state.pop("second_club", None)
    second = b.selectbox("Second club", [t for t in teams if t != first], key="second_club")
    pair = [first, second]
    if "Crest" in table:
        logos = dict(zip(table.Team, table.Crest, strict=False))
        st.html(
            '<div class="duel">'
            + "<small>VS</small>".join(crest_html(logos.get(t), t, 36) + escape(t) for t in pair)
            + "</div>"
        )
    stats = comparison(rows, pair)
    if stats.empty:
        st.info("No scored fixtures for this pair.")
        return
    st.caption(
        "Completed matches in the selected season. Form runs from oldest to newest for each venue."
    )
    st.dataframe(stats, hide_index=True, width="stretch")
    metric = st.radio("Compare", ["Goals per match", "Record", "Points and goals"], horizontal=True)
    values = {
        "Goals per match": ["GF / match", "GA / match"],
        "Record": ["Won", "Drawn", "Lost"],
        "Points and goals": ["Points", "Goals for", "Goal difference"],
    }[metric]
    data = summarize(rows[rows.Team.isin(pair)]).melt(
        id_vars="Team", value_vars=values, var_name="Measure", value_name="Value"
    )
    chart(
        px.bar(
            data,
            x="Measure",
            y="Value",
            color="Team",
            barmode="group",
            color_discrete_sequence=PALETTE,
        )
    )
    st.subheader("Head to head")
    done = games[(games.Status == "FT") & games.Home.isin(pair) & games.Away.isin(pair)]
    match_list(done.sort_values("Date", ascending=False), zone, past)


def analysis(games, rows, team, zone, past):
    done = matches_for_view(games, "results", team=team, limit=len(games))
    if done.empty:
        st.info("No completed matches to analyze.")
        return
    records = done.to_dict("records")

    def label(i):
        r = records[i]
        return f"{r['Date'].tz_convert('UTC' if past else zone):%d %b %Y}   ·   {r['Home']}  {int(r['Home goals'])} – {int(r['Away goals'])}  {r['Away']}"

    if st.session_state.get("game_pick", 0) >= len(done):
        st.session_state.pop("game_pick", None)
    i = st.selectbox("Completed match", range(len(done)), format_func=label, key="game_pick")
    r = records[i]
    cards(done.iloc[[i]], zone, past)
    st.button("Open match details", on_click=select, args=(r,))
    form_chart(rows, r)


def form_chart(rows: pd.DataFrame, r: dict) -> None:
    st.subheader("Form entering the match")
    st.caption(
        "Up to five earlier results per club. The selected match and all later dates are excluded."
    )
    cut = (
        rows[
            (rows.Date.dt.normalize() < r["Date"].normalize())
            & rows.Team.isin([r["Home"], r["Away"]])
        ]
        .groupby("Team")
        .tail(5)
        .copy()
    )
    if cut.empty:
        st.info("No earlier results in this season.")
        return
    cut["Game"] = cut.groupby("Team").cumcount() + 1
    cut["Cumulative points"] = cut.groupby("Team").Pts.cumsum()
    chart(
        px.line(
            cut,
            x="Game",
            y="Cumulative points",
            color="Team",
            markers=True,
            color_discrete_sequence=PALETTE,
        ).update_xaxes(dtick=1)
    )
    st.dataframe(
        cut.assign(Date=cut.Date.dt.date).drop(columns="Game"), hide_index=True, width="stretch"
    )


def forecasts(league, games, team, zone, past):
    st.subheader("Match probabilities")
    if league == "MLS" or past:
        st.info(
            "Estimates require upcoming fixtures from a supported European league. Historical estimates are in Model report."
        )
        return
    state = json.loads((ROOT / "artifacts/model.json").read_text())
    p = predict_upcoming(games, league, LinearModel(state))
    if not p.empty and team != "All clubs":
        p = p[(p.Home == team) | (p.Away == team)]
    if p.empty:
        st.info("No eligible fixtures. Both clubs need three completed matches this season.")
        return
    st.caption(
        "Current form is held fixed for later fixtures. Draws rarely rank first. These estimates are uncertain."
    )
    p["Kickoff"] = p.Date.dt.tz_convert(zone).dt.strftime("%d %b %Y  %H:%M %Z")
    cols = ["Home win %", "Draw %", "Away win %"]

    def open_forecast():
        selection = st.session_state["forecast_rows"]["selection"]["rows"]
        if selection:
            item = p.iloc[selection[0]]
            matched = games[
                (games.Home == item.Home) & (games.Away == item.Away) & (games.Date == item.Date)
            ]
            if len(matched) == 1:
                select(matched.iloc[0].to_dict())

    st.caption("Select a row to open the scheduled match.")
    st.dataframe(
        p[["Kickoff", "Home", "Away", *cols]],
        key="forecast_rows",
        on_select=open_forecast,
        selection_mode="single-row",
        hide_index=True,
        width="stretch",
        column_config={
            c: st.column_config.ProgressColumn(c, format="%.1f", min_value=0, max_value=100)
            for c in cols
        },
    )
    st.caption(
        "Multinomial logistic regression · prior 3–5 matches · trained on 2021/22 through 2023/24"
    )


def report():
    doc = json.loads((ROOT / "artifacts/metrics.json").read_text(encoding="utf8"))
    st.subheader("Out-of-sample evaluation")
    st.caption("All five European leagues combined. The league and club filters do not apply here.")
    split = st.radio("Holdout", ["Test", "Validation"], horizontal=True).lower()
    meta = doc["splits"][split]
    m = doc[split]["model"]
    st.caption(
        f"{meta['start']} to {meta['end']}  ·  {meta['n']:,} eligible matches  ·  {doc['splits']['train']['n']:,} training matches"
    )
    data = []
    for k, title in [("model", "Logistic regression"), ("baseline", "Training frequencies")]:
        q = doc[split][k]
        data.append(
            [
                title,
                f"{q['accuracy']:.2%}",
                round(q["log_loss"], 4),
                round(q["brier"], 4),
                f"{q['ece']:.2%}",
            ]
        )
    st.dataframe(
        pd.DataFrame(data, columns=["Method", "Accuracy", "Log loss", "Brier", "Top-label ECE"]),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "Lower loss, Brier and calibration error are better. The baseline assigns every match the training class frequencies."
    )
    a, b = st.columns(2)
    with a:
        st.markdown("#### Confusion matrix")
        st.caption("Rows are actual outcomes. Columns are predictions.")
        labels = ["Away", "Draw", "Home"]
        chart(
            px.imshow(
                m["confusion"],
                x=labels,
                y=labels,
                text_auto=True,
                color_continuous_scale=["#14243b", "#147d72"],
            ).update_layout(coloraxis_showscale=False),
            255,
        )
    with b:
        st.markdown("#### Confidence vs accuracy")
        st.caption("Dotted line shows perfect agreement. Bins span 10 points.")
        fig = px.scatter(
            pd.DataFrame(m["calibration"]),
            x="confidence",
            y="observed",
            size="n",
            hover_name="bin",
            range_x=[0, 1],
            range_y=[0, 1],
            color_discrete_sequence=PALETTE,
        )
        fig.add_shape(type="line", x0=0, x1=1, y0=0, y1=1, line=dict(dash="dot", color="#8294b5"))
        chart(fig, 255)
    draws = m["confusion"][1]
    st.info(
        f"Draws are hard to identify. The model correctly ranked a draw first in {draws[1]} of {sum(draws)} drawn matches."
    )
    st.caption(
        "The model uses pre-match points and goals from up to five prior games. Earlier results update form during each holdout. Weights stay fixed."
    )
    pred = pd.read_csv(ROOT / "artifacts/predictions.csv")
    st.dataframe(
        pred[pred.split == split].drop(columns="split").iloc[::-1], hide_index=True, width="stretch"
    )
    st.caption(
        "A = away win · D = draw · H = home win. Historical performance does not establish future accuracy."
    )
