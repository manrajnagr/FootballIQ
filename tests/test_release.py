"""Verify the distributed data and predictions without fitting a new model."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss

from src.model import create_training_rows

ROOT = Path(__file__).resolve().parents[1]
CLASSES = ["A", "D", "H"]


def test_runtime_files():
    for name in (
        "app.py",
        "style.css",
        ".streamlit/config.toml",
        "data/history.csv",
        "data/sources.json",
        "artifacts/model.json",
        "artifacts/metrics.json",
        "artifacts/predictions.csv",
    ):
        path = ROOT / name
        assert path.is_file() and path.stat().st_size > 0, name
        with path.open("rb") as source:
            assert not source.read(64).startswith(b"version https://git-lfs"), name


def check_scores(actual, probabilities, report):
    assert np.isfinite(probabilities).all()
    assert ((probabilities >= 0) & (probabilities <= 1)).all()
    np.testing.assert_allclose(probabilities.sum(axis=1), 1, atol=1e-12, rtol=0)
    labels = np.array(CLASSES)[probabilities.argmax(axis=1)]
    encoded = np.column_stack([actual == c for c in CLASSES])
    assert log_loss(actual, probabilities, labels=CLASSES) == pytest.approx(report["log_loss"])
    assert accuracy_score(actual, labels) == pytest.approx(report["accuracy"])
    assert np.square(probabilities - encoded).sum() / len(actual) == pytest.approx(report["brier"])
    assert confusion_matrix(actual, labels, labels=CLASSES).tolist() == report["confusion"]
    confidence = probabilities.max(axis=1)
    bins = np.searchsorted(np.arange(1, 10) / 10, confidence, side="right")
    error = 0.0
    observed = []
    for i in np.unique(bins):
        mask = bins == i
        correct = labels[mask] == actual[mask]
        error += abs(correct.sum() - confidence[mask].sum())
        observed.append((int(mask.sum()), confidence[mask].mean(), correct.mean()))
    assert error / len(actual) == pytest.approx(report["ece"])
    np.testing.assert_allclose(
        observed, [(r["n"], r["confidence"], r["observed"]) for r in report["calibration"]]
    )


def test_release_scores():
    doc = json.loads((ROOT / "artifacts/metrics.json").read_text(encoding="utf8"))
    saved = pd.read_csv(ROOT / "artifacts/predictions.csv", parse_dates=["date"])
    source = create_training_rows(pd.read_csv(ROOT / "data/history.csv"))
    train = source[source.season.between(2021, 2023)]
    assert len(train) == doc["splits"]["train"]["n"]
    prior = train.actual.value_counts(normalize=True).reindex(CLASSES).to_numpy()
    np.testing.assert_allclose(prior, doc["prior"])
    assert set(saved.split) == {"validation", "test"}
    for year, split in [(2024, "validation"), (2025, "test")]:
        rows = saved[saved.split == split].reset_index(drop=True)
        truth = source[source.season == year].reset_index(drop=True)
        assert len(rows) == len(truth) == doc["splits"][split]["n"]
        for column in ["league", "date", "home", "away", "actual"]:
            assert rows[column].eq(truth[column]).all(), column
        p = rows[["prob_A", "prob_D", "prob_H"]].to_numpy()
        assert (rows.predicted.to_numpy() == np.array(CLASSES)[p.argmax(axis=1)]).all()
        actual = truth.actual.to_numpy()
        check_scores(actual, p, doc[split]["model"])
        check_scores(actual, np.tile(prior, (len(rows), 1)), doc[split]["baseline"])
