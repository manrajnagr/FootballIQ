"""Local-time fixtures and results cards. All input dates arrive in UTC."""

from datetime import UTC, datetime
from html import escape
from zoneinfo import ZoneInfo

import pandas as pd

from src.standings_zones import crest_html

TIMEZONES = {
    "New York (ET)": "America/New_York",
    "Los Angeles (PT)": "America/Los_Angeles",
    "London": "Europe/London",
    "Paris / Berlin / Rome / Madrid": "Europe/Paris",
    "UTC": "UTC",
}


FIXTURE_CSS = """
<style>
.fiq-fixtures {display:grid;gap:9px;}
.fiq-date-heading{font-size:13px;font-weight:800;letter-spacing:.02em;color:#d1deef;margin:18px 2px 5px;}
.fiq-match{display:grid;grid-template-columns:minmax(0,1fr) 122px minmax(0,1fr);align-items:center;gap:10px;
 padding:16px 18px;background:#152137;border:1px solid #2a3851;border-radius:13px;min-height:88px;}
.fiq-match:hover {border-color:#50617f;background:#192942;}
.fiq-match .fiq-side{display:flex;align-items:center;gap:11px;min-width:0;font-weight:680;font-size:13px;}
.fiq-match .fiq-home{justify-content:flex-end;text-align:right;}
.fiq-match .fiq-away{justify-content:flex-start;text-align:left;}
.fiq-match .fiq-team-name{overflow-wrap:anywhere;}
.fiq-center{text-align:center;display:flex;flex-direction:column;align-items:center;gap:3px;}
.fiq-center .fiq-time{font-size:17px;font-weight:850;letter-spacing:-.03em;color:#e9f0ff;}
.fiq-center .fiq-match-label{font-size:10px;color:#9baec8;text-transform:uppercase;font-weight:750;}
.fiq-center .fiq-score{font-size:22px;letter-spacing:.025em;color:#f4f8ff;font-weight:850;}
.fiq-center .fiq-tz{font-size:11px;font-weight:650;color:#b2c4df;}
.fiq-logo-fallback {display:inline-flex;align-items:center;justify-content:center;height:25px;width:25px;border-radius:50%;background:#2b3a50;font-size:12px;}
@media(max-width:720px) {.fiq-match {grid-template-columns:minmax(0,1fr) 74px minmax(0,1fr);padding:13px 9px;gap:5px;}
.fiq-match .fiq-side{font-size:11px;gap:5px;}.fiq-center .fiq-time{font-size:13px}.fiq-center .fiq-score{font-size:17px}.fiq-match .fiq-team-name{max-width:100%}}
</style>
"""


def local_kickoff(value, tz_name):
    """Return timezone-aware datetime, honoring daylight savings (EDT/EST)."""
    moment = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(moment):
        return None
    return moment.to_pydatetime().astimezone(ZoneInfo(tz_name))


def display_kickoff(value, tz_name):
    local = local_kickoff(value, tz_name)
    if local is None:
        return "TBD"
    return f"{local.strftime('%I:%M').lstrip('0')} {local.strftime('%p')} {local.strftime('%Z')}"


def recent_form(fixtures):
    """From FINISHED games only, form for both clubs; no use of future results."""
    forms = {}
    if fixtures is None or fixtures.empty:
        return forms
    completed = fixtures[fixtures["Status"] == "FT"].sort_values("Date")
    for game in completed.to_dict(orient="records"):
        h, a = game.get("Home"), game.get("Away")
        hg, ag = game.get("Home goals"), game.get("Away goals")
        if not h or not a or pd.isna(hg) or pd.isna(ag):
            continue
        hr = "W" if hg > ag else "L" if hg < ag else "D"
        ar = "L" if hr == "W" else "W" if hr == "L" else "D"
        forms.setdefault(h, []).append(hr)
        forms.setdefault(a, []).append(ar)
    return {club: results[-5:] for club, results in forms.items()}


def matches_for_view(fixtures, kind, *, team=None, now_utc=None, limit=20):
    """Choose future kickoffs or most recent finished results, without fabricated games."""
    if fixtures is None or fixtures.empty:
        return pd.DataFrame()
    matches = fixtures.dropna(subset=["Date"]).copy()
    if team and team != "All clubs":
        matches = matches[(matches["Home"] == team) | (matches["Away"] == team)]
    if kind == "upcoming":
        now = pd.Timestamp(now_utc if now_utc is not None else datetime.now(UTC))
        if now.tzinfo is None:
            now = now.tz_localize("UTC")
        else:
            now = now.tz_convert("UTC")
        matches = matches[(matches["Status"] == "NS") & (matches["Date"] >= now)]
        return matches.sort_values("Date").head(limit)
    if kind == "results":
        matches = matches[matches["Status"] == "FT"]
        return matches.sort_values("Date", ascending=False).head(limit)
    raise ValueError("kind must be upcoming or results")


def _score(value):
    if value is None or pd.isna(value):
        return "–"
    try:
        return str(int(value))
    except (ValueError, TypeError):
        return "–"


def fixtures_html(fixtures, *, tz_name="America/New_York", kind="upcoming"):
    if fixtures is None or fixtures.empty:
        return FIXTURE_CSS + "<p>No fixtures to display.</p>"
    lines, last_day = [], None
    for match in fixtures.to_dict(orient="records"):
        local = local_kickoff(match.get("Date"), tz_name)
        if local is None:
            continue
        day = local.strftime("%A, %B") + f" {local.day}"
        if local.year != datetime.now(UTC).year:
            day += f", {local.year}"
        if day != last_day:
            lines.append(f'<div class="fiq-date-heading">{escape(day)}</div>')
            last_day = day
        home, away = str(match.get("Home") or "TBD"), str(match.get("Away") or "TBD")
        home_logo = crest_html(match.get("Home crest"), home, size=31)
        away_logo = crest_html(match.get("Away crest"), away, size=31)
        if kind == "results":
            mid = f'<span class="fiq-score">{_score(match.get("Home goals"))} – {_score(match.get("Away goals"))}</span><span class="fiq-match-label">Full time</span>'
        else:
            kickoff = display_kickoff(match["Date"], tz_name)
            clock, abbr = kickoff.rsplit(" ", 1) if kickoff != "TBD" else ("TBD", "")
            mid = f'<span class="fiq-time">{escape(clock)}</span><span class="fiq-tz">{escape(abbr)}</span>'
        lines.append(
            f'<article class="fiq-match"><div class="fiq-side fiq-home"><span class="fiq-team-name">{escape(home)}</span>{home_logo}</div>'
            f'<div class="fiq-center">{mid}</div><div class="fiq-side fiq-away">{away_logo}<span class="fiq-team-name">{escape(away)}</span></div></article>'
        )
    return FIXTURE_CSS + '<div class="fiq-fixtures">' + "".join(lines) + "</div>"
