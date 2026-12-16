import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, log_loss

from aws.lambda_handler import lambda_handler, local_writer, refresh
from src.analytics import archive, comparison, perspectives, summarize
from src.api import FootballAPIError, _common_match, fetch_json
from src.data import fixtures_frame
from src.evaluation import LinearModel, evaluate, fit
from src.model import FEATURES, create_training_rows, percentages, predict_upcoming

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def history():
    return pd.read_csv(ROOT / "data/history.csv")


def read(name):
    return json.loads((ROOT / f"artifacts/{name}.json").read_text(encoding="utf8"))


def test_provenance(history):
    meta = json.loads((ROOT / "data/sources.json").read_text())
    assert sum(x["used"] for x in meta) == len(history) == read("metrics")["matches"]
    assert (
        read("metrics")["sha256"]
        == hashlib.sha256((ROOT / "data/history.csv").read_bytes()).hexdigest()
    )
    assert not history.isna().any().any()
    assert len(meta) == 25
    assert not history.duplicated(["league", "date", "home", "away"]).any()


def test_holdouts(history):
    rows = create_training_rows(history)
    m = read("metrics")
    lr = LinearModel(read("model"))
    pred = pd.read_csv(ROOT / "artifacts/predictions.csv")
    assert (
        m["splits"]["train"]["end"]
        < m["splits"]["validation"]["start"]
        < m["splits"]["validation"]["end"]
        < m["splits"]["test"]["start"]
    )
    for year, key in [(2024, "validation"), (2025, "test")]:
        subset = rows[rows.season == year]
        p = lr.predict_proba(subset)
        np.testing.assert_allclose(p.sum(axis=1), 1)
        assert (p >= 0).all()
        np.testing.assert_allclose(p, pred[pred.split == key][["prob_A", "prob_D", "prob_H"]])
        actual = subset.actual
        report = m[key]["model"]
        assert log_loss(actual, p) == pytest.approx(report["log_loss"])
        assert accuracy_score(actual, np.array(lr.classes_)[p.argmax(axis=1)]) == report["accuracy"]
        assert sum(map(sum, report["confusion"])) == len(subset) == m["splits"][key]["n"]
        assert sum(b["n"] for b in report["calibration"]) == len(subset)


def test_team_totals(history):
    for league, y in history.groupby(["league", "season"]).groups:
        g = archive(history, league, y)
        t = summarize(perspectives(g))
        assert (t.Played == t.Won + t.Drawn + t.Lost).all()
        assert t.Played.sum() == 2 * len(g)
        assert t.Won.sum() == t.Lost.sum()
        assert (
            t["Goals for"].sum()
            == t["Goals against"].sum()
            == g["Home goals"].sum() + g["Away goals"].sum()
        )
        assert (t.Points == 3 * t.Won + t.Drawn).all()


def test_venue():
    g = fixtures_frame(
        [
            _common_match("2024-01-01", "a", "b", 2, 1, "FT"),
            _common_match("2024-01-02", "b", "a", 0, 0, "FT"),
        ]
    )
    t = comparison(perspectives(g), ["a", "b"]).set_index(["Team", "Venue"])
    assert t.loc[("a", "Overall"), "GF / match"] == 1
    assert t.loc[("a", "Home"), "Won"] == 1
    assert t.loc[("a", "Away"), "Drawn"] == 1
    assert t.loc[("a", "Overall"), "Last five"] == "W D"


@pytest.mark.parametrize("score", [None, -1, 1.5, "bad"])
def test_invalid(score):
    assert fixtures_frame([_common_match("2024-01-01", "a", "b", score, 1, "FT")]).empty


def test_duplicate():
    g = _common_match("2025-02-10", "a", "b", 1, 2, "FT")
    assert len(fixtures_frame([g, g])) == 1
    assert fixtures_frame([g, _common_match("2025-02-10", "a", "b", 0, 2, "FT")]).empty


def test_time_boundary():
    d = pd.DataFrame(
        [
            dict(league="x", home="a", away="b", date=f"2024-10-{i:02}", home_goals=1, away_goals=0)
            for i in range(1, 8)
        ]
    )
    d.loc[6, ["date", "home", "away"]] = ["2024-10-06", "b", "a"]
    original = create_training_rows(d)
    d.loc[5, "home_goals"] = 0
    changed = create_training_rows(d.sample(frac=1, random_state=5))
    pd.testing.assert_frame_equal(original[FEATURES], changed[FEATURES])
    d.loc[6, "date"] = "2025-09-10"
    assert len(create_training_rows(d)) == 3


def test_perfect_calibration():
    m = evaluate(pd.Series(list("ADH")), np.eye(3))
    assert m["accuracy"] == 1 and m["brier"] == m["ece"] == 0
    with pytest.raises(ValueError):
        fit(pd.DataFrame())


def test_real_inference(history):
    g = archive(history, "Premier League", 2025)
    g.loc[g.Date >= pd.Timestamp("2026-01-01", tz="UTC"), "Status"] = "NS"
    m = LinearModel(read("model"))
    p = predict_upcoming(g, "Premier League", m, "2026-01-01")
    assert len(p) > 0
    np.testing.assert_allclose(p.filter(like="%").sum(axis=1), 100)
    g.loc[g.Status == "NS", ["Home goals", "Away goals"]] = 99
    pd.testing.assert_frame_equal(p, predict_upcoming(g, "Premier League", m, "2026-01-01"))
    with pytest.raises(ValueError):
        percentages(dict(A=1, H=1, D=0))


def test_provider_error(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        "src.api.requests.get",
        lambda *a, **kw: SimpleNamespace(is_redirect=False, status_code=429, headers={}),
    )
    with pytest.raises(FootballAPIError, match="rate limit"):
        fetch_json("https://example.invalid")


def test_refresh(tmp_path):
    def fetch(spec, token):
        return dict(standings=[1], fixtures=[2], season=spec["season"])

    refresh("Premier League", 2026, "", local_writer(tmp_path), fetch)
    f = tmp_path / "latest/PL.json"
    old = f.read_bytes()
    with pytest.raises(ValueError):
        refresh("Premier League", 2026, "", local_writer(tmp_path), lambda *_: {})
    assert f.read_bytes() == old
    with pytest.raises(ValueError):
        refresh("MLS", 2026, "", local_writer(tmp_path), fetch)


def test_lambda(monkeypatch):
    from unittest.mock import Mock

    client = Mock()
    monkeypatch.setattr("boto3.client", lambda *_: client)
    for key, value in dict(
        S3_BUCKET="example", FOOTBALL_DATA_TOKEN="test", FIQ_SEASON="2026"
    ).items():
        monkeypatch.setenv(key, value)

    def fake(league, season, token, write):
        write("latest/PL.json", b"{}")

    monkeypatch.setattr("aws.lambda_handler.refresh", fake)
    lambda_handler({"league": "Premier League"}, None)
    assert client.put_object.call_args.kwargs["Key"] == "latest/PL.json"
