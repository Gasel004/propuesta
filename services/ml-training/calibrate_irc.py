"""Calibrate IRC weights from confirmed risk events and historical observations.

The script intentionally refuses to calibrate with too few confirmed events.
Run after loading an event CSV with load_events.py.
"""
import argparse
import json
import os
from datetime import datetime

import numpy as np
import psycopg
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score

RANGES = {"precipitation_mm": (0, 50), "wind_kmh": (0, 80), "humidity_pct": (40, 100), "temperature_c": (10, 40)}


def normalize(value: float | None, bounds: tuple[float, float]) -> float:
    if value is None:
        return 0.0
    low, high = bounds
    return max(0.0, min(1.0, (float(value) - low) / (high - low)))


def load_samples(connection):
    positives = connection.execute("""
      SELECT e.id, e.zone_id, COALESCE(e.precipitation_mm, o.precipitation_mm),
        COALESCE(e.wind_kmh, o.wind_kmh), o.humidity_pct,
        COALESCE(e.temperature_c, o.temperature_c)
      FROM risk_events e
      LEFT JOIN LATERAL (
        SELECT o.precipitation_mm, o.wind_kmh, o.humidity_pct, o.temperature_c
        FROM observations o JOIN stations s ON s.id = o.station_id
        WHERE s.zone_id = e.zone_id AND o.observed_at BETWEEN e.occurred_at - interval '3 hours' AND e.occurred_at + interval '3 hours'
        ORDER BY abs(extract(epoch FROM (o.observed_at - e.occurred_at))) LIMIT 1
      ) o ON TRUE
      WHERE e.confirmed = TRUE
      ORDER BY e.occurred_at
    """).fetchall()
    controls = connection.execute("""
      SELECT o.zone_id, o.precipitation_mm, o.wind_kmh, o.humidity_pct, o.temperature_c
      FROM (
        SELECT s.zone_id, o.* FROM observations o JOIN stations s ON s.id = o.station_id
        WHERE o.quality_status <> 'rejected'
      ) o
      WHERE NOT EXISTS (
        SELECT 1 FROM risk_events e
        WHERE e.zone_id = o.zone_id AND e.confirmed = TRUE
          AND e.occurred_at BETWEEN o.observed_at - interval '24 hours' AND o.observed_at + interval '24 hours'
      )
      ORDER BY random() LIMIT 10000
    """).fetchall()
    samples = []
    labels = []
    for row in positives:
        samples.append([normalize(row[index], RANGES[name]) for index, name in enumerate(RANGES, start=2)])
        labels.append(1)
    for row in controls:
        samples.append([normalize(row[index], RANGES[name]) for index, name in enumerate(RANGES, start=1)])
        labels.append(0)
    return np.asarray(samples, dtype=np.float64), np.asarray(labels, dtype=np.int64)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-events", type=int, default=10)
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        features, labels = load_samples(connection)
        positive_count = int(labels.sum()) if len(labels) else 0
        if positive_count < args.min_events or len(set(labels.tolist())) < 2:
            raise SystemExit(f"Se requieren al menos {args.min_events} eventos confirmados y controles; encontrados {positive_count} eventos y {len(labels) - positive_count} controles")
        model = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)
        model.fit(features, labels)
        coefficients = np.maximum(model.coef_[0], 0)
        if float(coefficients.sum()) == 0:
            coefficients = np.abs(model.coef_[0])
        coefficients = coefficients / coefficients.sum()
        probabilities = model.predict_proba(features)[:, 1]
        metrics = {
            "sample_count": int(len(labels)),
            "confirmed_events": positive_count,
            "controls": int(len(labels) - positive_count),
            "accuracy": round(float(accuracy_score(labels, probabilities >= 0.5)), 6),
            "roc_auc": round(float(roc_auc_score(labels, probabilities)), 6),
            "trained_at": datetime.utcnow().isoformat() + "Z",
        }
        connection.execute("""
          UPDATE alert_config SET alpha_p = %s, alpha_v = %s, alpha_h = %s, alpha_t = %s,
            calibration_version = 'logistic-regression-v1', calibration_samples = %s,
            calibrated_at = now(), calibration_metrics = %s
        """, (*coefficients.tolist(), len(labels), json.dumps(metrics)))
        connection.commit()
        print(json.dumps({"weights": dict(zip(RANGES, coefficients.tolist())), **metrics}, indent=2))


if __name__ == "__main__":
    main()

