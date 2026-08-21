"""Preprocesamiento temporal reproducible para el entrenamiento."""
from __future__ import annotations

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL


def regularize_hourly(frame: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    """Sort, deduplicate and resample the observations to an hourly grid."""
    working = frame.copy()
    working["timestamp"] = pd.to_datetime(working["timestamp"], utc=True, errors="raise")
    working = working.sort_values("timestamp").set_index("timestamp")
    working = working[features].apply(pd.to_numeric, errors="coerce")
    working = working.groupby(level=0).mean()
    return working.resample("1h").mean().interpolate(method="time", limit_direction="both")


def stl_filter(frame: pd.DataFrame, features: list[str], period: int = 24) -> tuple[pd.DataFrame, dict[str, int]]:
    """Use STL to identify extreme residuals and replace only those outliers.

    The signal is reconstructed as trend + seasonal + clipped residual, so the
    model remains in physical units while STL removes sensor/provider spikes.
    """
    result = frame.copy()
    anomaly_counts: dict[str, int] = {}
    for feature in features:
        series = result[feature].astype(float)
        if len(series) < period * 2:
            anomaly_counts[feature] = 0
            continue
        decomposition = STL(series, period=period, robust=True).fit()
        residual = decomposition.resid.to_numpy()
        median = float(np.median(residual))
        mad = float(np.median(np.abs(residual - median)))
        threshold = max(6.0 * mad, float(np.std(residual)) * 4.0, 1e-6)
        mask = np.abs(residual - median) > threshold
        clean = series.to_numpy().copy()
        clean[mask] = (decomposition.trend + decomposition.seasonal + median).to_numpy()[mask]
        result[feature] = clean
        anomaly_counts[feature] = int(mask.sum())
    return result, anomaly_counts


def make_sequences(values: np.ndarray, lookback: int, horizons: list[int]) -> tuple[np.ndarray, np.ndarray]:
    """Create multi-horizon sliding windows from an hourly normalized matrix."""
    x: list[np.ndarray] = []
    y: list[np.ndarray] = []
    max_horizon = max(horizons)
    for index in range(len(values) - lookback - max_horizon + 1):
        x.append(values[index:index + lookback])
        y.append(np.stack([values[index + lookback + horizon - 1] for horizon in horizons]))
    if not x:
        return np.empty((0, lookback, values.shape[1])), np.empty((0, len(horizons), values.shape[1]))
    return np.asarray(x), np.asarray(y)

