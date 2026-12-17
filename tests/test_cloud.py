import hashlib

import pytest

from src import crests, services
from src.api import FootballAPIError
from src.match_data import parse_summary
from src.standings_zones import crest_html, standings_table_html


def test_linux_paths_and_provenance():
    root = crests.ROOT / "static" / "crests"
    actual = {p.name for p in root.iterdir()}
    assert actual == {entry["file"] for entry in crests.catalog().values()}
    for entry in crests.catalog().values():
        assert entry["source"].startswith("https://commons.wikimedia.org/wiki/File:")
        data = (root / entry["file"]).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        assert hashlib.sha256(data).hexdigest()[:14] + ".png" == entry["file"]


def test_archive_render(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    table, games, _ = services.load("Bundesliga", 2023, 2026, "", "")
    url = crests.resolve("Bundesliga", "Bayern Munich")
    assert url and url in standings_table_html(table, "Bundesliga")
    assert url in games["Away crest"].values
    assert not crests.resolve("MLS", "Bayern Munich")
    monkeypatch.setattr(crests, "ROOT", tmp_path)
    assert not crests.resolve("Bundesliga", "Bayern Munich")


def test_tottenham_everton():
    _, games, _ = services.load("Premier League", 2025, 2026, "", "")
    game = games[(games.Home == "Tottenham Hotspur FC") & (games.Away == "Everton FC")].iloc[0]
    assert str(game.Date.date()) == "2026-05-24"
    teams = [
        {
            "homeAway": side,
            "team": {
                "id": uid,
                "logos": [{"href": f"https://a.espncdn.com/i/teamlogos/soccer/500/{uid}.png"}],
            },
        }
        for side, uid in [("home", "367"), ("away", "368")]
    ]
    result = parse_summary({"header": {"competitions": [{"competitors": teams}]}})
    for side, uid in [("Home", "367"), ("Away", "368")]:
        candidate = result["crests"][side.lower()]
        assert candidate.endswith(uid + ".png")
        url = crests.resolve("Premier League", game[side], candidate)
        assert not url
        assert "fiq-logo-fallback" in crest_html(url, game[side])


@pytest.mark.parametrize("status", [401, 403, 404, 429])
def test_provider_diagnostics(monkeypatch, status):
    def fail(*args):
        raise FootballAPIError("private message", status)

    monkeypatch.setattr(services, "live", fail)
    with pytest.raises(services.FeedError, match=str(status)) as error:
        services.load("Premier League", 2026, 2026, "x", "")
    assert "private" not in str(error.value)


def test_keyless_score_shapes(monkeypatch):
    from src.open_season import open_season

    rows = [
        dict(
            date="2026-09-05",
            time="15:00",
            team1="Nottingham Forest FC",
            team2="Tottenham Hotspur FC",
            score=[0, 0],
        ),
        dict(
            date="2026-08-21",
            time="20:00",
            team1="Arsenal FC",
            team2="Coventry City FC",
            score={"ft": [2, 0]},
        ),
    ]
    monkeypatch.setattr("src.open_season.fetch_json", lambda url: {"matches": rows})
    open_season.clear()
    try:
        table, games, source = services.load("Premier League", 2026, 2026, "", "")
        assert len(games) == 2 and table.Played.sum() == 4
        assert "partial" in source and "2026-09-05" in source
        assert games.Date.iloc[0].hour == 19
    finally:
        open_season.clear()
