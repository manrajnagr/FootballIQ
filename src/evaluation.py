"""Fixed season holdouts and portable linear classifier."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.preprocessing import StandardScaler

from src.model import FEATURES

ORDER = list("ADH")


class LinearModel:
    classes_ = ORDER

    def __init__(self, state: dict):
        self.weights = np.array(state["weights"])
        self.bias = np.array(state["bias"])
        if (
            state["features"] != FEATURES
            or state["classes"] != ORDER
            or self.weights.shape != (3, len(FEATURES))
            or self.bias.shape != (3,)
        ):
            raise ValueError("Incompatible model")

    def predict_proba(self, x: pd.DataFrame) -> np.ndarray:
        z = x[FEATURES].to_numpy() @ self.weights.T + self.bias
        exp = np.exp(z - z.max(axis=1, keepdims=True))
        return exp / exp.sum(axis=1, keepdims=True)


def evaluate(y: pd.Series, p: np.ndarray) -> dict:
    if (
        p.shape != (len(y), 3)
        or not np.allclose(p.sum(axis=1), 1)
        or (p < 0).any()
        or not y.isin(ORDER).all()
    ):
        raise ValueError("Invalid evaluation data")
    truth = (y.to_numpy()[:, None] == np.array(ORDER)).astype(float)
    labels = np.array(ORDER)[p.argmax(axis=1)]
    correct = labels == y.to_numpy()
    conf = p.max(axis=1)
    bins = []
    for i in range(10):
        mask = np.minimum((conf * 10).astype(int), 9) == i
        if mask.any():
            bins.append(
                dict(
                    bin=f"{10 * i}–{10 * i + 10}%",
                    n=int(mask.sum()),
                    confidence=float(conf[mask].mean()),
                    observed=float(correct[mask].mean()),
                )
            )
    return dict(
        accuracy=float(correct.mean()),
        log_loss=float(-np.log(np.clip(p[truth == 1], 1e-15, 1)).mean()),
        brier=float(((p - truth) ** 2).sum(axis=1).mean()),
        ece=sum(abs(b["observed"] - b["confidence"]) * b["n"] for b in bins) / len(y),
        calibration=bins,
        confusion=confusion_matrix(y, labels, labels=ORDER).tolist(),
    )


def fit(rows: pd.DataFrame) -> tuple:
    if len(rows) < 200:
        raise ValueError("Insufficient scored matches")
    parts = {
        "train": rows[rows.season.between(2021, 2023)],
        "validation": rows[rows.season == 2024],
        "test": rows[rows.season == 2025],
    }
    train, val, test = parts.values()
    if not (train.date.max() < val.date.min() and val.date.max() < test.date.min()) or set(
        train.actual
    ) != set(ORDER):
        raise ValueError("Invalid chronological partitions")
    scaler = StandardScaler().fit(train[FEATURES])
    lr = LogisticRegression(max_iter=2000, random_state=42).fit(
        scaler.transform(train[FEATURES]), train.actual
    )
    w = lr.coef_ / scaler.scale_
    state = dict(
        features=FEATURES,
        classes=lr.classes_.tolist(),
        weights=w.tolist(),
        bias=(lr.intercept_ - w @ scaler.mean_).tolist(),
    )
    model = LinearModel(state)
    prior = train.actual.value_counts(normalize=True).reindex(ORDER).to_numpy()
    metrics = {
        "prior": prior.tolist(),
        "splits": {
            k: dict(n=len(g), start=str(g.date.min().date()), end=str(g.date.max().date()))
            for k, g in parts.items()
        },
    }
    predictions = []
    for key, g in [("validation", val), ("test", test)]:
        p = model.predict_proba(g)
        np.testing.assert_allclose(p, lr.predict_proba(scaler.transform(g[FEATURES])), atol=1e-12)
        metrics[key] = {
            "model": evaluate(g.actual, p),
            "baseline": evaluate(g.actual, np.tile(prior, (len(g), 1))),
        }
        frame = g[["date", "league", "home", "away", "actual"]].copy()
        frame["split"] = key
        frame["predicted"] = np.array(ORDER)[p.argmax(axis=1)]
        frame[["prob_A", "prob_D", "prob_H"]] = p
        predictions.append(frame)
    return state, metrics, pd.concat(predictions)
