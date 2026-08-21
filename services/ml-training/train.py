"""Entrenamiento reproducible mínimo para un modelo multi-horizonte LSTM.

Uso: python train.py --input observations.csv --output ../models
El CSV debe contener timestamp y las siete columnas climáticas definidas en FEATURES.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import MinMaxScaler
from science import make_sequences as make_science_sequences
from science import regularize_hourly, stl_filter

FEATURES = ["temperature_c", "precipitation_mm", "humidity_pct", "wind_kmh", "pressure_hpa", "cloud_pct", "uv_index"]
HORIZONS = [1, 6, 12, 24, 48, 72]
LOOKBACK = 168


def make_sequences(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return make_science_sequences(values, LOOKBACK, HORIZONS)


def metric_value(value: float) -> float | None:
    return None if not np.isfinite(value) else round(float(value), 6)


def mape_value(actual: np.ndarray, predicted: np.ndarray) -> float | None:
    mask = np.abs(actual) > 1e-6
    if not np.any(mask):
        return None
    return metric_value(np.mean(np.abs((actual[mask] - predicted[mask]) / actual[mask])) * 100)


def evaluate_predictions(actual: np.ndarray, predicted: np.ndarray) -> dict:
    metrics = {}
    for horizon_index, horizon in enumerate(HORIZONS):
        metrics[str(horizon)] = {}
        for feature_index, feature in enumerate(FEATURES):
            actual_feature = actual[:, horizon_index, feature_index]
            predicted_feature = predicted[:, horizon_index, feature_index]
            metrics[str(horizon)][feature] = {
                "mae": metric_value(mean_absolute_error(actual_feature, predicted_feature)),
                "rmse": metric_value(np.sqrt(mean_squared_error(actual_feature, predicted_feature))),
                "r2": metric_value(r2_score(actual_feature, predicted_feature)) if len(actual_feature) > 1 else None,
                "mape": mape_value(actual_feature, predicted_feature),
            }
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="../models")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(args.input)
    missing = sorted(set(["timestamp", *FEATURES]) - set(frame.columns))
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    if frame["timestamp"].isna().any():
        raise ValueError("CSV contains invalid timestamps")
    try:
        numeric = regularize_hourly(frame, FEATURES)
    except (TypeError, ValueError) as error:
        raise ValueError(f"could not regularize hourly series: {error}") from error
    if numeric.isna().all(axis=None):
        raise ValueError("CSV does not contain any numeric climate observations")
    cleaned = numeric.ffill().bfill()
    if cleaned.isna().any().any():
        missing_features = ", ".join(cleaned.columns[cleaned.isna().any()])
        raise ValueError(f"climate features contain no usable values: {missing_features}")
    cleaned, stl_anomalies = stl_filter(cleaned, FEATURES, period=24)
    scaler = MinMaxScaler()
    values = scaler.fit_transform(cleaned)
    x, y = make_sequences(values)
    if len(x) < 2:
        raise ValueError(f"at least {LOOKBACK + max(HORIZONS) + 1} valid rows are required for training")
    split = min(max(1, int(len(x) * 0.8)), len(x) - 1)
    model = tf.keras.Sequential([
        tf.keras.layers.Input((LOOKBACK, len(FEATURES))),
        tf.keras.layers.LSTM(128),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.Dense(len(HORIZONS) * len(FEATURES)),
        tf.keras.layers.Reshape((len(HORIZONS), len(FEATURES))),
    ])
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=0.001), loss="mse")
    validation_targets = y[split:].reshape(len(x) - split, len(HORIZONS), len(FEATURES))
    model.fit(
        x[:split],
        y[:split].reshape(split, len(HORIZONS), len(FEATURES)),
        validation_data=(x[split:], validation_targets),
        epochs=args.epochs,
        batch_size=args.batch_size,
        callbacks=[tf.keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True)],
    )
    normalized_predictions = model.predict(x[split:], verbose=0)
    actual_physical = scaler.inverse_transform(validation_targets.reshape(-1, len(FEATURES))).reshape(validation_targets.shape)
    predicted_physical = scaler.inverse_transform(normalized_predictions.reshape(-1, len(FEATURES))).reshape(normalized_predictions.shape)
    metrics = {
        "model_version": "lstm-v1",
        "sample_count": len(validation_targets),
        "training_rows": len(cleaned),
        "units": "physical",
        "by_horizon": evaluate_predictions(actual_physical, predicted_physical),
    }
    model.save(output / "climasense.keras")
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2))
    (output / "metadata.json").write_text(json.dumps({
        "model_version": "lstm-v1",
        "lookback": LOOKBACK,
        "features": FEATURES,
        "horizons": HORIZONS,
        "scaler_min": scaler.data_min_.tolist(),
        "scaler_max": scaler.data_max_.tolist(),
        "metrics_file": "metrics.json",
        "regularized_frequency": "1h",
        "stl_period": 24,
        "stl_anomalies": stl_anomalies,
        "sequence_count": len(x),
    }, indent=2))


if __name__ == "__main__":
    main()
