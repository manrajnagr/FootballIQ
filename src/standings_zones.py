"""Accessible, FotMob-inspired league tables with provisional UEFA qualification zones.

These highlights approximate typical position-based routes, not confirmed awards.
Actual UCL performance berths, domestic cups, and title winners can change access.
"""

import math
import re
from html import escape
from urllib.parse import urlsplit

# UCL baseline / European league-position guidance; not official confirmed qualifiers.
BASE_UCL = {"Premier League": 4, "Ligue 1": 3, "Bundesliga": 4, "La Liga": 4, "Serie A": 4}
# Total places at the bottom that are relegated outright.
DIRECT_RELEGATION = {"Premier League": 3, "Ligue 1": 2, "Bundesliga": 2, "La Liga": 3, "Serie A": 3}
PLAYOFF_LEAGUES = {"Ligue 1", "Bundesliga"}

COLORS = {
    "ucl": ("Champions League", "UCL", "#4e72ff", "rgba(78,114,255,.15)"),
    "ucl_qualifier": ("UCL qualifying", "UCL Q", "#9a82ff", "rgba(154,130,255,.13)"),
    "europa": ("Europa League", "UEL", "#ff8a3d", "rgba(255,138,61,.12)"),
    "conference": ("Conference League", "UECL", "#22bb78", "rgba(34,187,120,.12)"),
    "playoff": ("Relegation playoff", "PO", "#e6b75b", "rgba(230,183,91,.13)"),
    "relegation": ("Relegation", "REL", "#f46c7b", "rgba(244,108,123,.14)"),
    "normal": ("Other positions", "", "#71839b", "transparent"),
}


def classify_zone(league_name: str, position: int, team_count: int, *, extra_ucl=False) -> str:
    """Return an illustrative position-only zone; cups/EPS can change results."""
    if league_name not in BASE_UCL or not 1 <= position <= team_count:
        return "normal"
    ucl = BASE_UCL[league_name] + (1 if extra_ucl and league_name != "Ligue 1" else 0)
    if position <= ucl:
        return "ucl"
    if league_name == "Ligue 1" and position == 4:
        return "ucl_qualifier"
    relegated = DIRECT_RELEGATION[league_name]
    if position > team_count - relegated:
        return "relegation"
    if league_name in PLAYOFF_LEAGUES and position == team_count - relegated:
        return "playoff"
    # Illustrative European league-position slots. Cup winners may alter them.
    if league_name == "Ligue 1":
        if position == 5:
            return "europa"
        if position == 6:
            return "conference"
    else:
        if position in (ucl + 1, ucl + 2):
            return "europa"
        if position == ucl + 3:
            return "conference"
    return "normal"


def safe_image_url(value):
    """Restrict externally provided crest image links to known football image CDNs."""
    if not isinstance(value, str):
        return ""
    if re.fullmatch(r"app/static/crests/[0-9a-f]{14}\.png", value):
        return value
    try:
        u = urlsplit(value.strip())
        host = (u.hostname or "").lower()
        allowed = (
            host == "crests.football-data.org"
            or host == "a.espncdn.com"
            or host.endswith(".espncdn.com")
        )
        if u.scheme != "https" or not allowed or u.username or u.password:
            return ""
        return escape(value.strip(), quote=True)
    except (ValueError, TypeError):
        return ""


def crest_html(src, name="Club", size=25):
    url = safe_image_url(src)
    if url:
        return (
            f'<img src="{url}" alt="" loading="lazy" width="{int(size)}" '
            f'height="{int(size)}" style="object-fit:contain;flex-shrink:0"/>'
        )
    return f'<span class="fiq-logo-fallback" aria-hidden="true">{escape(str(name)[:1])}</span>'


def _number(value, fallback="—"):
    if value is None:
        return fallback
    try:
        if math.isnan(value):
            return fallback
    except TypeError:
        pass
    try:
        n = float(value)
        return f"{int(n)}" if n.is_integer() else escape(str(value))
    except (TypeError, ValueError):
        return escape(str(value))


def _int(value, fallback=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return fallback


def zone_legend(league_name):
    if league_name not in BASE_UCL:
        return '<p class="fiq-note">MLS uses conferences and playoffs; no European qualification or relegation zones.</p>'
    tags = ["ucl", "europa", "conference", "relegation"]
    if league_name == "Ligue 1":
        tags.insert(1, "ucl_qualifier")
    if league_name in PLAYOFF_LEAGUES:
        tags.insert(-1, "playoff")
    return (
        '<div class="fiq-legend">'
        + "".join(
            f'<span class="fiq-legend-item"><i style="background:{COLORS[z][2]}"></i>{escape(COLORS[z][0])}</span>'
            for z in tags
        )
        + "</div>"
    )


STANDINGS_CSS = """
<style>
.fiq-table-wrap, .fiq-fixtures {font-family:inherit;color:#e5edfb;}
.fiq-legend {display:flex;flex-wrap:wrap;gap:10px 19px;padding:12px 2px 17px;}
.fiq-legend-item {font-size:12px;color:#b8c6dc;display:inline-flex;align-items:center;gap:7px;}
.fiq-legend-item i {width:8px;height:13px;display:inline-block;border-radius:3px;}
.fiq-table-scroller {overflow-x:auto;border-radius:14px;border:1px solid #27344c;background:#111b2b;}
.fiq-table {width:100%;min-width:760px;border-collapse:collapse;font-size:13px;}
.fiq-table thead th {padding:13px 10px;text-align:center;font-weight:600;color:#98a9bf;background:#182439;border-bottom:1px solid #304058;white-space:nowrap;}
.fiq-table thead th:nth-child(2){text-align:left;}
.fiq-table tbody td {padding:11px 10px;text-align:center;border-bottom:1px solid rgba(150,175,210,.09);white-space:nowrap;}
.fiq-table tbody tr:last-child td {border-bottom:0;}
.fiq-table tbody tr:hover {background:rgba(255,255,255,.045);}
.fiq-table tbody td:first-child {border-left:4px solid transparent;font-weight:750;}
.fiq-table td:nth-child(2) {text-align:left;min-width:196px;font-weight:620;}
.fiq-table .fiq-club {display:flex;align-items:center;gap:11px;}
.fiq-table .fiq-pts {font-weight:800;color:#f8fbff;}
.fiq-table .fiq-zone-cell {text-align:center;}
.fiq-pill {display:inline-block;border-radius:6px;font-size:10px;letter-spacing:.025em;padding:4px 6px;font-weight:800;}
.fiq-form {display:inline-flex;align-items:center;gap:4px;}
.fiq-form span{height:19px;width:19px;border-radius:5px;display:inline-grid;place-items:center;font-size:10px;font-weight:800;}
.fiq-form .W{background:#138b63;color:#e4fff3}.fiq-form .D{background:#58697e;color:#fff}.fiq-form .L{background:#bc4258;color:#fff}
.fiq-logo-fallback {display:inline-flex;align-items:center;justify-content:center;height:25px;width:25px;border-radius:50%;background:#2b3a50;font-size:12px;}
.fiq-note {color:#a6b7cd;font-size:12px;line-height:1.55;margin:12px 2px 0;}
@media(max-width:700px){.fiq-table tbody td,.fiq-table th{padding:10px 7px}.fiq-legend{gap:8px 12px}}
</style>
"""


def standings_table_html(standings, league_name: str, *, extra_ucl=False, forms=None):
    """Render a responsive complete table with authenticated-provider crests."""
    forms = forms or {}
    if standings is None or standings.empty:
        return STANDINGS_CSS + "<p>No standings available.</p>"
    table = standings.copy()
    table["_sort"] = table["Position"].apply(lambda v: _int(v, 10000))
    table = table.sort_values("_sort", kind="stable")
    # The maximum published position is the league size even early in the season.
    team_count = max(len(table), max((x for x in table["_sort"] if x < 10000), default=0))
    headers = ["#", "Club", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "Last 5", "Zone"]
    rows = []
    for entry in table.to_dict(orient="records"):
        position = _int(entry.get("Position"))
        zone = classify_zone(league_name, position, team_count, extra_ucl=extra_ucl)
        name = str(entry.get("Team") or "Unknown club")
        accent = COLORS[zone][2]
        background = COLORS[zone][3]
        dots = "".join(
            f'<span class="{escape(result)}" title="{escape({"W": "Win", "D": "Draw", "L": "Loss"}.get(result, ""))}">{escape(result)}</span>'
            for result in forms.get(name, [])[-5:]
            if result in {"W", "D", "L"}
        )
        pill = (
            (
                f'<span class="fiq-pill" style="background:{background};color:{accent};border:1px solid {accent}55">'
                f"{COLORS[zone][1]}</span>"
            )
            if zone != "normal"
            else ""
        )
        values = [
            escape(str(position or "—")),
            f'<span class="fiq-club">{crest_html(entry.get("Crest"), name)}<span>{escape(name)}</span></span>',
            *[
                _number(entry.get(key))
                for key in (
                    "Played",
                    "Won",
                    "Drawn",
                    "Lost",
                    "Goals for",
                    "Goals against",
                    "Goal difference",
                    "Points",
                )
            ],
            f'<span class="fiq-form">{dots}</span>'
            if dots
            else '<span style="color:#73839c">—</span>',
            pill,
        ]
        cells = "".join(
            f"<td{(' class="fiq-pts"' if idx == 9 else '')}>{value}</td>"
            for idx, value in enumerate(values)
        )
        rows.append(
            f'<tr style="background:{background}"><td style="display:none"></td>{cells}</tr>'
        )
        # Move left colored stripe onto the first visible position cell using row decoration CSS.
        rows[-1] = (
            rows[-1]
            .replace('<td style="display:none"></td>', "", 1)
            .replace(
                f"<td>{escape(str(position or '—'))}</td>",
                f'<td style="border-left:4px solid {accent if zone != "normal" else "transparent"}">{escape(str(position or "—"))}</td>',
                1,
            )
        )
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    return (
        STANDINGS_CSS
        + '<div class="fiq-table-wrap">'
        + '<div class="fiq-table-scroller"><table class="fiq-table" aria-label="'
        + escape(league_name, quote=True)
        + ' standings"><thead><tr>'
        + head
        + "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
        + zone_legend(league_name)
        + "</div>"
    )
