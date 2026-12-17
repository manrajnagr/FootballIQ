"""FootballIQ · local Streamlit entry point."""

from html import escape

import streamlit as st

from src import views
from src.analytics import perspectives
from src.config import LEAGUES
from src.fixtures_ui import TIMEZONES, matches_for_view
from src.match_view import close, details, match_list, select
from src.services import ROOT, FeedError, history, load, setting

st.set_page_config(page_title="FootballIQ", layout="wide")


def main() -> None:
    st.html(ROOT / "style.css")
    token = setting("FOOTBALL_DATA_TOKEN")
    bucket = setting("S3_BUCKET") if setting("FIQ_USE_S3") == "1" else ""
    value = setting("FIQ_SEASON", "2026")
    current = (
        int(value)
        if len(value) == 4 and value.isascii() and value.isdigit() and 2026 <= int(value) <= 2100
        else 2026
    )
    with st.sidebar:
        st.html('<div class="wordmark">Football<span>IQ</span></div>')
        league = st.selectbox("Competition", list(LEAGUES), on_change=close)
        years = (
            [current, current - 1]
            if league == "MLS"
            else list(dict.fromkeys([current, 2025, 2024, 2023, 2022, 2021]))
        )

        def label(y):
            return str(y) if league == "MLS" else f"{y}/{str(y + 1)[-2:]}"

        year = st.selectbox(
            "Season",
            years,
            on_change=close,
            index=0 if token or bucket or league == "MLS" else 1,
            format_func=label,
        )
    past = league != "MLS" and year != current
    try:
        table, games, source = load(league, year, current, token, bucket)
    except (RuntimeError, OSError, ValueError) as exc:
        st.warning(
            str(exc)
            if isinstance(exc, FeedError)
            else "Competition data unavailable. Try an archive season."
        )
        try:
            views.report()
        except (OSError, ValueError, KeyError):
            st.info("Model files unavailable.")
        return
    if not past and source.startswith("OpenFootball"):
        st.warning(
            f"{source}. Kickoffs may change. Only timed fixtures are listed. Configure FOOTBALL_DATA_TOKEN in Streamlit Secrets for the live feed."
        )
    teams = sorted(
        set(table.get("Team", [])) | set(games.get("Home", [])) | set(games.get("Away", []))
    )
    with st.sidebar:
        team = st.selectbox("Club", ["All clubs", *teams], on_change=close)
        zone = "UTC" if past else TIMEZONES[st.selectbox("Kickoff time zone", list(TIMEZONES))]
        st.divider()
        st.html('<div class="feature"><b>Leverkusen 3–0 Bayern</b><br>10 February 2024</div>')
        if st.button("Player heatmaps", key="lab", icon=":material/grid_on:", width="stretch"):
            st.session_state.demo = True
            close()
        st.divider()
        st.caption(f"Data provided by {source}")
    for key in [
        "workspace",
        "schedule",
        "per_page",
        "fixture_page",
        "first_club",
        "second_club",
        "game_pick",
    ]:
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    rows = perspectives(games)
    if st.session_state.get("demo") or (
        st.session_state.get("example") and st.session_state.get("focus")
    ):
        from src.analytics import archive

        frame = archive(history((ROOT / "data/history.csv").stat().st_mtime_ns), "Bundesliga", 2023)
        if st.session_state.pop("demo", False):
            sample = frame[
                (frame.Date.dt.strftime("%Y-%m-%d") == "2024-02-10")
                & frame.Home.str.contains("Leverkusen")
            ]
            if sample.empty:
                st.info("Featured archive match unavailable.")
                return
            select(sample.iloc[0].to_dict(), "Heatmaps")
            st.session_state.example = True

        details(st.session_state.focus, "Bundesliga", 2023, "UTC", True, perspectives(frame))
        return
    st.session_state.example = False
    if st.session_state.get("focus"):
        g = st.session_state.focus
        details(g, league, year, zone, past, rows)
        return
    finished = len(rows) // 2
    scheduled = len(matches_for_view(games, "upcoming", limit=len(games)))
    future = f"<span><b>{scheduled}</b> upcoming</span>" if not past else ""
    st.html(f"""<div class="mast">
      <div class="league"><div><h1>{escape(league)}</h1><small>{label(year)}{" archive" if past else ""}</small></div></div>
      <div class="figures"><span><b>{len(teams)}</b> clubs</span><span><b>{finished}</b> played</span><span><b>{int(rows.GF.sum())}</b> goals</span>{future}</div>
    </div>""")
    if past and finished != len(teams) * (len(teams) - 1):
        st.warning(
            f"Incomplete archive. {finished} scored fixtures of {len(teams) * (len(teams) - 1)} expected. All totals use available scores."
        )
    if league == "MLS":
        st.info(
            "Experimental ESPN feed. Conference ranks repeat. Match totals may include playoffs and omit unrecognized clubs."
        )
    pages = ["Overview", "Fixtures", "Compare clubs", "Match analysis", "Forecasts", "Model report"]
    page = st.radio(
        "Workspace",
        pages,
        on_change=close,
        key="workspace",
        horizontal=True,
        label_visibility="collapsed",
    )
    if page == pages[0]:
        views.overview(table, games, rows, league, team, zone, past)
    elif page == pages[1]:
        if past and st.session_state.get("schedule") == "Upcoming":
            st.session_state.pop("schedule")
        schedule_col, count_col, page_col = st.columns([2, 1, 1])
        kind = schedule_col.radio(
            "Schedule",
            ["Results"] if past else ["Upcoming", "Results"],
            key="schedule",
            horizontal=True,
        ).lower()
        count = count_col.selectbox("Matches", [10, 20, 30, 50], key="per_page", index=1)
        filtered = matches_for_view(games, kind, team=team, limit=len(games))
        total = max(1, (len(filtered) + count - 1) // count)
        if st.session_state.get("fixture_page", 1) > total:
            st.session_state.fixture_page = 1
        num = (
            page_col.selectbox(
                "Page",
                range(1, total + 1),
                key="fixture_page",
                format_func=lambda n: f"{n} of {total}",
            )
            if total > 1
            else 1
        )
        match_list(filtered.iloc[(num - 1) * count : num * count], zone, past, kind)
    elif page == pages[2]:
        views.compare(table, games, rows, teams, team, zone, past)
    elif page == pages[3]:
        views.analysis(games, rows, team, zone, past)
    else:
        try:
            if page == pages[4]:
                views.forecasts(league, games, team, zone, past)
            else:
                views.report()
        except (OSError, ValueError, KeyError):
            st.warning("Missing or incompatible model files. Run python scripts/train_model.py.")
    st.divider()
    st.caption("Match reports from ESPN · Historical scores from OpenFootball")


main()
