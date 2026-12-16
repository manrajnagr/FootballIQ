import pandas as pd

from src.data import fixtures_frame, standings_frame
from src.model import create_training_rows, normalize_team, pair_features


def test_normalize_team():
    assert normalize_team("Atlético-Madrid") == "atleticomadrid"


def test_pair_features():
    data = pair_features([(3, 2, 1)] * 5, [(0, 0, 2)] * 5)
    assert data["home_pts5"] == 3
    assert data["away_ga5"] == 2


def test_training_features_only_from_prior_games():
    scores = pd.DataFrame(
        [
            {
                "league": "Test",
                "date": f"2026-01-{i:02d}",
                "home": "Alpha",
                "away": "Beta",
                "home_goals": 2,
                "away_goals": 0,
            }
            for i in range(1, 6)
        ]
    )
    generated = create_training_rows(scores)
    assert len(generated) == 2
    assert generated.iloc[0]["home_pts5"] == 3.0
    assert generated.iloc[0]["away_pts5"] == 0.0


def test_missing_standings():
    assert standings_frame([]).empty


def test_missing_fixtures():
    assert fixtures_frame([]).empty


def test_upcoming_forecasts_require_prior_results():
    from src.model import predict_upcoming

    class FakeModel:
        classes_ = ["A", "D", "H"]

        def predict_proba(self, features):
            assert len(features) == 1
            return [[0.2, 0.3, 0.5]]

    rows = []
    for i in range(1, 5):
        rows.append(
            {
                "Date": pd.Timestamp(f"2026-01-{i:02d}", tz="UTC"),
                "Home": "Home FC",
                "Away": "Away FC",
                "Home goals": 2,
                "Away goals": 1,
                "Status": "FT",
            }
        )
    rows.append(
        {
            "Date": pd.Timestamp("2026-02-01", tz="UTC"),
            "Home": "Home FC",
            "Away": "Away FC",
            "Home goals": None,
            "Away goals": None,
            "Status": "NS",
        }
    )
    result = predict_upcoming(pd.DataFrame(rows), "Premier League", FakeModel(), now="2026-01-15")
    assert len(result) == 1
    assert result.iloc[0]["Home win %"] == 50.0
    assert predict_upcoming(pd.DataFrame(rows), "MLS", FakeModel(), now="2026-01-15").empty
