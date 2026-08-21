"""Adaptadores de fuentes meteorológicas externas.

Cada adaptador devuelve el mismo contrato que usa la tabla observations. Las
fuentes opcionales no se activan si no están configuradas explícitamente.
"""
from datetime import datetime, timedelta, timezone
from typing import Callable


HttpJson = Callable[[str, dict[str, str | float | int]], dict]


def _number(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number <= -900 else number


def _estimated_uv_from_radiation(radiation):
    """Approximate UV index from global radiation when a source lacks UV.

    This is a display/training fallback, not a certified UV measurement. The
    original radiation value remains available in source_payload.
    """
    value = _number(radiation)
    if value is None:
        return None
    return round(max(0.0, min(14.0, value * 0.025)), 3)


def fetch_nasa_power_current(latitude: float, longitude: float, http_get: HttpJson, url: str) -> dict:
    today = datetime.now(timezone.utc).date()
    payload = http_get(url, {
        "parameters": "T2M,RH2M,WS10M,PS,PRECTOTCORR,ALLSKY_SFC_SW_DWN",
        "community": "RE",
        "longitude": longitude,
        "latitude": latitude,
        "start": (today - timedelta(days=1)).strftime("%Y%m%d"),
        "end": today.strftime("%Y%m%d"),
        "format": "JSON",
        "time-standard": "UTC",
    })
    parameters = payload.get("properties", {}).get("parameter", {})
    keys = sorted(set().union(*(values.keys() for values in parameters.values())))
    if not keys:
        raise ValueError("NASA POWER returned no hourly values")

    def raw_value(name: str, timestamp: str):
        return _number(parameters.get(name, {}).get(timestamp))

    key = next(
        (candidate for candidate in reversed(keys)
         if raw_value("T2M", candidate) is not None or raw_value("RH2M", candidate) is not None),
        None,
    )
    if key is None:
        raise ValueError("NASA POWER returned no valid meteorological hour")

    def value(name: str):
        return raw_value(name, key)

    observed_at = datetime.strptime(key, "%Y%m%d%H").replace(tzinfo=timezone.utc).isoformat()
    return {
        "observed_at": observed_at,
        "temperature_c": value("T2M"),
        "precipitation_mm": value("PRECTOTCORR"),
        "humidity_pct": value("RH2M"),
        "wind_kmh": None if value("WS10M") is None else value("WS10M") * 3.6,
        "pressure_hpa": value("PS"),
        "cloud_pct": None,
        "uv_index": _estimated_uv_from_radiation(value("ALLSKY_SFC_SW_DWN")),
        "source_payload": payload,
    }


def fetch_openweather_current(latitude: float, longitude: float, api_key: str, http_get: HttpJson, url: str) -> dict:
    payload = http_get(url, {
        "lat": latitude,
        "lon": longitude,
        "appid": api_key,
        "units": "metric",
    })
    main = payload.get("main", {})
    wind = payload.get("wind", {})
    rain = payload.get("rain", {})
    timestamp = payload.get("dt")
    if timestamp is None:
        raise ValueError("OpenWeatherMap returned no timestamp")
    precipitation = rain.get("1h")
    if precipitation is None and rain.get("3h") is not None:
        precipitation = float(rain["3h"]) / 3
    return {
        "observed_at": datetime.fromtimestamp(float(timestamp), timezone.utc).isoformat(),
        "temperature_c": _number(main.get("temp")),
        "precipitation_mm": _number(precipitation) or 0.0,
        "humidity_pct": _number(main.get("humidity")),
        "wind_kmh": None if _number(wind.get("speed")) is None else _number(wind.get("speed")) * 3.6,
        "pressure_hpa": _number(main.get("pressure")),
        "cloud_pct": _number(payload.get("clouds", {}).get("all")),
        "uv_index": None,
        "source_payload": payload,
    }
