"""Funciones científicas compartidas por ingesta, alertas y validación.

Las funciones de este módulo son deliberadamente puras cuando es posible para
que puedan probarse sin levantar PostgreSQL ni consultar proveedores externos.
"""
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt
from typing import Any


FEATURE_RANGES: dict[str, tuple[float, float]] = {
    "temperature_c": (-50.0, 60.0),
    "precipitation_mm": (0.0, 500.0),
    "humidity_pct": (0.0, 100.0),
    "wind_kmh": (0.0, 250.0),
    "pressure_hpa": (500.0, 1100.0),
    "cloud_pct": (0.0, 100.0),
    "uv_index": (0.0, 20.0),
}


def validate_observation(observation: dict[str, Any]) -> dict[str, Any]:
    """Return quality metadata without silently changing provider values.

    Invalid physical values are retained for audit but marked as rejected and
    excluded from training. Missing optional values are flagged but can still
    be used by the imputation step if the remaining variables are valid.
    """
    flags: list[dict[str, Any]] = []
    timestamp = observation.get("observed_at")
    try:
        parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        observation["observed_at"] = parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        flags.append({"code": "invalid_timestamp", "value": timestamp})

    for feature, (low, high) in FEATURE_RANGES.items():
        value = observation.get(feature)
        if value is None:
            flags.append({"code": "missing_value", "feature": feature})
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            flags.append({"code": "non_numeric", "feature": feature, "value": value})
            continue
        if numeric < low or numeric > high:
            flags.append({"code": "physical_range", "feature": feature, "value": numeric, "min": low, "max": high})

    rejected = any(flag["code"] in {"invalid_timestamp", "non_numeric", "physical_range"} for flag in flags)
    return {
        "quality_status": "rejected" if rejected else ("flagged" if flags else "valid"),
        "quality_flags": flags,
        "is_training_eligible": not rejected,
    }


def normalize(value: float | None, low: float, high: float) -> float:
    if value is None:
        return 0.0
    return max(0.0, min(1.0, (float(value) - low) / (high - low)))


def risk_score(forecast: dict[str, Any], config: tuple[float, float, float, float]) -> float:
    alpha_p, alpha_v, alpha_h, alpha_t = config
    return round(
        alpha_p * normalize(forecast.get("precipitation_mm"), 0, 50)
        + alpha_v * normalize(forecast.get("wind_kmh"), 0, 80)
        + alpha_h * normalize(forecast.get("humidity_pct"), 40, 100)
        + alpha_t * normalize(forecast.get("temperature_c"), 10, 40),
        4,
    )


def alert_level(score: float) -> str:
    if score >= 0.75:
        return "red"
    if score >= 0.50:
        return "orange"
    if score >= 0.25:
        return "yellow"
    return "green"


def haversine_km(latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float) -> float:
    earth_radius_km = 6371.0088
    lat_a, lat_b = radians(latitude_a), radians(latitude_b)
    delta_lat = radians(latitude_b - latitude_a)
    delta_lon = radians(longitude_b - longitude_a)
    value = sin(delta_lat / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin(delta_lon / 2) ** 2
    return earth_radius_km * 2 * asin(sqrt(value))


def idw_estimate(points: list[dict[str, float]], latitude: float, longitude: float, power: float = 2.0) -> dict[str, float | int | None]:
    """Estimate a value from station points using inverse-distance weighting."""
    if power <= 0:
        raise ValueError("IDW power must be greater than zero")
    valid_points = [point for point in points if point.get("value") is not None]
    if not valid_points:
        return {"value": None, "station_count": 0, "nearest_distance_km": None}

    weighted_total = 0.0
    weight_total = 0.0
    distances: list[float] = []
    for point in valid_points:
        distance = haversine_km(latitude, longitude, point["latitude"], point["longitude"])
        distances.append(distance)
        if distance < 0.001:
            return {"value": round(float(point["value"]), 4), "station_count": len(valid_points), "nearest_distance_km": 0.0}
        weight = 1.0 / distance**power
        weighted_total += weight * float(point["value"])
        weight_total += weight
    return {
        "value": round(weighted_total / weight_total, 4),
        "station_count": len(valid_points),
        "nearest_distance_km": round(min(distances), 4),
    }

