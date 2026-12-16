"""FootballIQ competition and data-provider configuration.

For European leagues, the 2026 season means 2026/27.
MLS 2026 uses a separate, unofficial ESPN read-only feed (experimental).
'code' is OpenFootball's historical dataset identifier; 'id' is the live API code.
"""

LEAGUES = {
    "Premier League": {"provider": "football-data.org", "id": "PL", "season": 2026, "code": "en.1"},
    "Ligue 1": {"provider": "football-data.org", "id": "FL1", "season": 2026, "code": "fr.1"},
    "Bundesliga": {"provider": "football-data.org", "id": "BL1", "season": 2026, "code": "de.1"},
    "MLS": {"provider": "espn-experimental", "id": "usa.1", "season": 2026, "code": None},
    "La Liga": {"provider": "football-data.org", "id": "PD", "season": 2026, "code": "es.1"},
    "Serie A": {"provider": "football-data.org", "id": "SA", "season": 2026, "code": "it.1"},
}
EUROPEAN_CODES = {name: spec["code"] for name, spec in LEAGUES.items() if spec["code"]}
