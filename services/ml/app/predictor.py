import json
import os
from pathlib import Path
from typing import Any

import numpy as np

FEATURES = [
    "temperature_c",
    "precipitation_mm",
    "humidity_pct",
    "wind_kmh",
    "pressure_hpa",
    "cloud_pct",
    "uv_index",
]
HORIZONS = [1, 6, 12, 24, 48, 72]


class Predictor:
    """Model adapter.

    Production uses a versioned Keras artifact when it exists. Until the offline
    training job produces that artifact, persistence is a deterministic and
    transparent baseline suitable for the MVP and integration tests.
    """

    def __init__(self) -> None:
        self.model = None
        self.version = "baseline-persistence"
        self.metadata: dict[str, Any] = {}
        self.scaler_min: np.ndarray | None = None
        self.scaler_max: np.ndarray | None = None
        model_path = Path(os.getenv("MODEL_PATH", "/models/climasense.keras"))
        metadata_path = Path(os.getenv("MODEL_METADATA_PATH", "/models/metadata.json"))
        if metadata_path.exists():
            try:
                self.metadata = json.loads(metadata_path.read_text())
                self.version = self.metadata.get("model_version", self.version)
                self._load_scaler()
            except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
                print(f"Model metadata could not be loaded; using baseline: {exc}")
                self.metadata = {}
                self.version = "baseline-persistence"
        if model_path.exists():
            try:
                import tensorflow as tf  # type: ignore

                if self.scaler_min is None or self.scaler_max is None:
                    raise ValueError("metadata must include scaler_min and scaler_max for a trained model")
                self.model = tf.keras.models.load_model(model_path)
                self.version = self.metadata.get("model_version", model_path.stem)
            except Exception as exc:  # pragma: no cover - depends on optional artifact
                print(f"Model artifact found but could not be loaded; using baseline: {exc}")

    def predict(self, latest: dict[str, float | None], sequence: list[dict[str, float | None]] | None = None) -> dict[str, Any]:
        values = self._values(latest)
        if self.model is not None:
            history = sequence or [latest]
            matrix = np.array([self._values(item) for item in history], dtype=np.float32)
            lookback = int(self.metadata.get("lookback", 168))
            if len(matrix) < lookback:
                matrix = np.vstack([np.tile(matrix[0], (lookback - len(matrix), 1)), matrix])
            raw = self.model.predict(self._scale(matrix[-lookback:])[None, ...], verbose=0)
            flattened = np.asarray(raw).reshape(-1)
            if len(flattened) >= len(HORIZONS) * len(FEATURES):
                outputs = flattened[: len(HORIZONS) * len(FEATURES)].reshape(len(HORIZONS), len(FEATURES))
                outputs = self._unscale(outputs)
            else:
                outputs = np.tile(values, (len(HORIZONS), 1))
        else:
            outputs = np.tile(values, (len(HORIZONS), 1))
            # Small deterministic trend makes the fallback useful for demos while
            # remaining clearly inferior to a trained model.
            for index, horizon in enumerate(HORIZONS):
                outputs[index, 0] += 0.015 * np.sin(horizon / 12.0)
                outputs[index, 1] = max(0.0, outputs[index, 1] * (1 + 0.08 * np.cos(horizon / 8.0)))
                outputs[index, 2] = np.clip(outputs[index, 2] - 0.5 * np.sin(horizon / 18.0), 0, 100)
                outputs[index, 5] = np.clip(outputs[index, 5], 0, 100)
                outputs[index, 6] = max(0.0, outputs[index, 6])

        forecasts = []
        for index, horizon in enumerate(HORIZONS):
            row = outputs[index]
            forecasts.append({
                "horizon_hours": horizon,
                "temperature_c": round(float(row[0]), 3),
                "precipitation_mm": round(float(max(0, row[1])), 3),
                "humidity_pct": round(float(np.clip(row[2], 0, 100)), 3),
                "wind_kmh": round(float(max(0, row[3])), 3),
                "pressure_hpa": round(float(row[4]), 3),
                "cloud_pct": round(float(np.clip(row[5], 0, 100)), 3),
                "uv_index": round(float(max(0, row[6])), 3),
                "confidence_low": {name: round(float(value - self._margin(name, horizon)), 3) for name, value in zip(FEATURES, row)},
                "confidence_high": {name: round(float(value + self._margin(name, horizon)), 3) for name, value in zip(FEATURES, row)},
            })
        return {"model_version": self.version, "forecasts": forecasts}

    @staticmethod
    def _values(item: dict[str, float | None]) -> np.ndarray:
        values: list[float] = []
        for name in FEATURES:
            value = item.get(name)
            try:
                number = float(value) if value is not None else 0.0
            except (TypeError, ValueError):
                number = 0.0
            values.append(number if np.isfinite(number) else 0.0)
        return np.asarray(values, dtype=np.float32)

    def _load_scaler(self) -> None:
        metadata_features = self.metadata.get("features")
        if metadata_features is not None and metadata_features != FEATURES:
            raise ValueError("model feature order does not match the inference contract")
        scaler_min = self.metadata.get("scaler_min")
        scaler_max = self.metadata.get("scaler_max")
        if scaler_min is None or scaler_max is None:
            return
        if len(scaler_min) != len(FEATURES) or len(scaler_max) != len(FEATURES):
            raise ValueError(f"scaler metadata must contain {len(FEATURES)} values per bound")
        self.scaler_min = np.asarray(scaler_min, dtype=np.float32)
        self.scaler_max = np.asarray(scaler_max, dtype=np.float32)
        if not np.all(np.isfinite(self.scaler_min)) or not np.all(np.isfinite(self.scaler_max)):
            raise ValueError("scaler metadata contains non-finite values")
        if np.any(self.scaler_max < self.scaler_min):
            raise ValueError("scaler_max cannot be lower than scaler_min")

    def _scale(self, values: np.ndarray) -> np.ndarray:
        if self.scaler_min is None or self.scaler_max is None:
            return values
        data_range = self.scaler_max - self.scaler_min
        safe_range = np.where(data_range == 0, 1.0, data_range)
        return (values - self.scaler_min) / safe_range

    def _unscale(self, values: np.ndarray) -> np.ndarray:
        if self.scaler_min is None or self.scaler_max is None:
            return values
        data_range = self.scaler_max - self.scaler_min
        safe_range = np.where(data_range == 0, 1.0, data_range)
        return values * safe_range + self.scaler_min

    @staticmethod
    def _margin(feature: str, horizon: int) -> float:
        base = {"temperature_c": 0.7, "precipitation_mm": 1.5, "humidity_pct": 4.0,
                "wind_kmh": 3.0, "pressure_hpa": 1.5, "cloud_pct": 8.0, "uv_index": 0.8}[feature]
        return base * (1 + horizon / 72)
