"""Probabilities for the next hour: up (at least +5%), down (at least -5%, or the market disappears), or in between.

Two models answer this. "formula-1" is a fixed statistical formula that works from the first day and says so. A trained model
(multinomial logistic regression on the platform's own resolved predictions) replaces it only after it did better on data it had
never seen, in walk-forward order. Models are stored as plain numbers, not as pickles, so loading one cannot run code."""

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression

from .features import NAMES

HORIZON_MIN = 60
MOVE = 0.05
CLASSES = ["down", "flat", "up"]
MIN_ROWS = 600
FOLDS = 5
FORMULA = "formula-1"


@dataclass(frozen=True)
class Probabilities:
    up: float
    down: float
    model: str


def outcome(change: float | None) -> str:
    if change is None:
        return "gone"
    return "up" if change >= MOVE else "down" if change <= -MOVE else "flat"


def formula(f: dict[str, float | None], score: float) -> Probabilities:
    """Volatility decides how likely a move of 5% is at all; score and risk decide the direction. Deliberately cautious: the share of
    'up' among all moves stays between 25% and 60%."""
    vol = f.get("volatility") or 0.25
    z = np.log1p(MOVE) / max(vol, 0.005)
    move = float(2 * (1 - _phi(z)))
    risk = f.get("risk")
    tilt = 0.03 * (score - 60) - 1.2 * ((risk if risk is not None else 0.5) - 0.3)
    up = 0.25 + 0.35 / (1 + np.exp(-tilt))
    return Probabilities(round(move * up, 4), round(move * (1 - up), 4), FORMULA)


def _phi(x: float) -> float:
    from math import erf, sqrt

    return 0.5 * (1 + erf(x / sqrt(2)))


def _matrix(rows: list[dict[str, Any]]) -> np.ndarray:
    return np.array([[np.nan if r.get(n) is None else float(r[n]) for n in NAMES] for r in rows], dtype=float)


def _fit(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    with np.errstate(all="ignore"):
        fill = np.array([np.nanmedian(c) if np.isfinite(c).any() else 0.0 for c in x.T])
    x = np.where(np.isnan(x), fill, x)
    mean, sd = x.mean(0), x.std(0)
    sd = np.where(sd < 1e-9, 1.0, sd)
    lr = LogisticRegression(alpha=10.0, max_iter=2000).fit((x - mean) / sd, y)
    return {
        "names": NAMES,
        "fill": fill.tolist(),
        "mean": mean.tolist(),
        "sd": sd.tolist(),
        "classes": lr.classes_.tolist(),
        "coef": lr.coef_.tolist(),
        "intercept": lr.intercept_.tolist(),
    }


def _apply(p: dict[str, Any], x: np.ndarray) -> np.ndarray:
    """Columns in the order of CLASSES."""
    x = (np.where(np.isnan(x), p["fill"], x) - np.array(p["mean"])) / np.array(p["sd"])
    z = x @ np.array(p["coef"]).T + np.array(p["intercept"])
    z -= z.max(1, keepdims=True)
    e = np.exp(z)
    e /= e.sum(1, keepdims=True)
    out = np.zeros((len(x), 3))
    for i, c in enumerate(p["classes"]):
        out[:, CLASSES.index(c)] = e[:, i]
    return out


def predict(params: dict[str, Any], f: dict[str, float | None], name: str) -> Probabilities:
    down, _, up = _apply(params, _matrix([f]))[0]
    return Probabilities(round(float(up), 4), round(float(down), 4), name)


def _log_loss(p: np.ndarray, y: np.ndarray) -> float:
    idx = np.array([CLASSES.index(c) for c in y])
    return float(-np.log(np.clip(p[np.arange(len(y)), idx], 1e-6, 1)).mean())


def _brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(((p - np.array([[c == k for k in CLASSES] for c in y], dtype=float)) ** 2).sum(1).mean())


def walk_forward(rows: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """rows, oldest first: {ts, features, result, p_up, p_down}. Returns the model (None when it did not earn its place) and the report.

    Every test block lies after its training data. Rows whose outcome was not yet known when the block began are left out
    of the training (embargo), because using them would be a look into the future."""
    if len(rows) < MIN_ROWS:
        return None, {"rows": len(rows), "needed": MIN_ROWS, "accepted": False, "reason": "not enough resolved predictions"}
    x, y = _matrix([r["features"] for r in rows]), np.array(["down" if r["result"] == "gone" else r["result"] for r in rows])
    ts = np.array([r["ts"] for r in rows], dtype=float)
    issued = np.array([[r["p_down"], max(0.0, 1 - r["p_down"] - r["p_up"]), r["p_up"]] for r in rows])
    start = len(rows) // 3
    edges = np.linspace(start, len(rows), FOLDS + 1, dtype=int)
    ours, base, used = [], [], []
    for a, b in zip(edges, edges[1:], strict=False):
        train = np.flatnonzero(ts[:a] <= ts[a] - HORIZON_MIN * 60)
        if len(train) < 100 or len(set(y[train])) < 2:
            continue
        ours.append(_apply(_fit(x[train], y[train]), x[a:b]))
        share = np.array([(np.sum(y[train] == c) + 1) / (len(train) + 3) for c in CLASSES])
        base.append(np.tile(share, (b - a, 1)))
        used.append(np.arange(a, b))
    if not used:
        return None, {"rows": len(rows), "accepted": False, "reason": "no usable test block"}
    idx = np.concatenate(used)
    p, q, truth = np.concatenate(ours), np.concatenate(base), y[idx]
    report = {
        "rows": len(rows),
        "tested": len(idx),
        "folds": len(used),
        "log_loss": _log_loss(p, truth),
        "log_loss_base": _log_loss(q, truth),
        "log_loss_issued": _log_loss(issued[idx], truth),
        "brier": _brier(p, truth),
        "brier_base": _brier(q, truth),
        "share": {c: float(np.mean(truth == c)) for c in CLASSES},
    }
    report["accepted"] = report["log_loss"] < 0.98 * report["log_loss_base"] and report["log_loss"] < report["log_loss_issued"]
    report["reason"] = (
        "better than the base rate and than the current model on unseen data"
        if report["accepted"]
        else "not better on unseen data, so the current model stays"
    )
    return (_fit(x, y) if report["accepted"] else None), report
