"""Error, rank and classification metrics for validation."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.stats import spearmanr


def _numeric_pair(
    actual: ArrayLike, predicted: ArrayLike
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    try:
        observed = np.asarray(actual, dtype=float)
        forecast = np.asarray(predicted, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("actual and predicted values must be numeric") from exc
    if observed.ndim != 1 or forecast.ndim != 1:
        raise ValueError("actual and predicted values must be one-dimensional")
    if observed.size == 0:
        raise ValueError("actual and predicted values must not be empty")
    if observed.shape != forecast.shape:
        raise ValueError("actual and predicted values must have the same length")
    if not np.isfinite(observed).all() or not np.isfinite(forecast).all():
        raise ValueError("actual and predicted values must be finite")
    return observed, forecast


def mae(actual: ArrayLike, predicted: ArrayLike) -> float:
    """Return mean absolute error across the supplied scored customers.

    Basis: manuscript §3.2.6, Eq. (28); Stage 2 SPEC §4.4; T2.13.
    """
    observed, forecast = _numeric_pair(actual, predicted)
    return float(np.mean(np.abs(forecast - observed)))


def rmse(actual: ArrayLike, predicted: ArrayLike) -> float:
    """Return root mean squared error across the supplied scored customers.

    Basis: manuscript §3.2.6, Eq. (29); Stage 2 SPEC §4.4; T2.13.
    """
    observed, forecast = _numeric_pair(actual, predicted)
    return float(np.sqrt(np.mean(np.square(forecast - observed))))


def spearman(actual: ArrayLike, predicted: ArrayLike) -> float:
    """Return Spearman rank correlation, including average ranks for ties.

    Basis: Stage 2 SPEC 4.6; D2.11.
    """
    observed, forecast = _numeric_pair(actual, predicted)
    if np.all(observed == observed[0]) or np.all(forecast == forecast[0]):
        raise ValueError("Spearman correlation is undefined for constant input")
    return float(spearmanr(observed, forecast).statistic)


def confusion(actual: ArrayLike, predicted: ArrayLike) -> dict[str, int]:
    """Return true-positive, false-positive, true-negative and false-negative counts.

    Basis: Stage 2 SPEC 4.4; D2.6; T2.15.
    """
    observed, forecast = _numeric_pair(actual, predicted)
    if np.any(~np.isin(observed, (0.0, 1.0))) or np.any(~np.isin(forecast, (0.0, 1.0))):
        raise ValueError("classification values must contain only booleans or 0/1")
    observed_positive = observed == 1
    predicted_positive = forecast == 1
    return {
        "tp": int(np.count_nonzero(observed_positive & predicted_positive)),
        "fp": int(np.count_nonzero(~observed_positive & predicted_positive)),
        "tn": int(np.count_nonzero(~observed_positive & ~predicted_positive)),
        "fn": int(np.count_nonzero(observed_positive & ~predicted_positive)),
    }


def classification_scores(counts: Mapping[str, int]) -> dict[str, float]:
    """Return classification scores from confusion counts.

    Basis: Stage 2 SPEC 4.4, 4.6; D2.6; T2.15, T2.21.
    """
    tp, fp, tn, fn = (counts[name] for name in ("tp", "fp", "tn", "fn"))
    if any(count < 0 for count in (tp, fp, tn, fn)):
        raise ValueError("classification counts must be non-negative")
    total = tp + fp + tn + fn
    if total == 0:
        raise ValueError("classification counts must not be empty")
    recall = tp / (tp + fn) if tp + fn else 0.0
    specificity = tn / (tn + fp) if tn + fp else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    present_scores = []
    if tp + fn:
        present_scores.append(recall)
    if tn + fp:
        present_scores.append(specificity)
    balanced_accuracy = sum(present_scores) / len(present_scores) if present_scores else 0.0
    return {
        "accuracy": (tp + tn) / total,
        "balanced_accuracy": balanced_accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def classification_metrics(actual: ArrayLike, predicted: ArrayLike) -> dict[str, float | int]:
    """Return confusion counts, accuracy, balanced accuracy, precision, recall and F1.

    Basis: Stage 2 SPEC 4.4; D2.6; T2.15.
    """
    counts = confusion(actual, predicted)
    return {**counts, **classification_scores(counts)}
