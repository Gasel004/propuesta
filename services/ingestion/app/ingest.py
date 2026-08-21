import os
import json
import traceback

from app.common import db, http_json, sleep_interval, utc_now
from app.providers import fetch_nasa_power_current, fetch_openweather_current
from app.scientific import validate_observation

SOURCE = "open-meteo"
URL = os.getenv("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
NASA_SOURCE = "nasa-power"
NASA_URL = os.getenv("NASA_POWER_URL", "https://power.larc.nasa.gov/api/temporal/hourly/point")
OPENWEATHER_SOURCE = "openweather"
OPENWEATHER_URL = os.getenv("OPENWEATHER_URL", "https://api.openweathermap.org/data/2.5/weather")


def enabled(variable: str) -> bool:
    return os.getenv(variable, "false").strip().lower() in {"1", "true", "yes", "on"}


def source_error(connection, source: str, error: Exception) -> None:
    connection.execute(
        """INSERT INTO source_status (source, last_error, updated_at)
           VALUES (%s, %s, %s)
           ON CONFLICT (source) DO UPDATE SET last_error = EXCLUDED.last_error,
             updated_at = EXCLUDED.updated_at""",
        (source, str(error)[:500], utc_now()),
    )


def station_id_for(connection, source: str, department: str, zone_id, latitude: float, longitude: float):
    if source == SOURCE:
        station = connection.execute(
            "SELECT id FROM stations WHERE source = %s AND external_id = %s",
            (source, f"center-{department}"),
        ).fetchone()
        if not station:
            raise ValueError(f"Station for {department} is not seeded")
        return station[0]
    station = connection.execute(
        """INSERT INTO stations (source, external_id, zone_id, location)
           VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)
           ON CONFLICT (source, external_id) DO UPDATE SET zone_id = EXCLUDED.zone_id
           RETURNING id""",
        (source, f"center-{department}", zone_id, longitude, latitude),
    ).fetchone()
    return station[0] if station else connection.execute(
        "SELECT id FROM stations WHERE source = %s AND external_id = %s",
        (source, f"center-{department}"),
    ).fetchone()[0]


def persist_observation(connection, source: str, zone_id, department: str, latitude: float, longitude: float, observation: dict) -> None:
    quality = validate_observation(observation)
    station_id = station_id_for(connection, source, department, zone_id, latitude, longitude)
    connection.execute(
        """INSERT INTO observations (
          observed_at, station_id, temperature_c, precipitation_mm, humidity_pct,
          wind_kmh, pressure_hpa, cloud_pct, uv_index, source_payload,
          quality_status, quality_flags, is_training_eligible
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (observed_at, station_id) DO UPDATE SET
          temperature_c = EXCLUDED.temperature_c,
          precipitation_mm = EXCLUDED.precipitation_mm,
          humidity_pct = EXCLUDED.humidity_pct,
          wind_kmh = EXCLUDED.wind_kmh,
          pressure_hpa = EXCLUDED.pressure_hpa,
          cloud_pct = EXCLUDED.cloud_pct,
          uv_index = EXCLUDED.uv_index,
          source_payload = EXCLUDED.source_payload,
          quality_status = EXCLUDED.quality_status,
          quality_flags = EXCLUDED.quality_flags,
          is_training_eligible = EXCLUDED.is_training_eligible""",
        (observation["observed_at"], station_id, observation.get("temperature_c"), observation.get("precipitation_mm"),
         observation.get("humidity_pct"), observation.get("wind_kmh"), observation.get("pressure_hpa"),
         observation.get("cloud_pct"), observation.get("uv_index"), json.dumps(observation.get("source_payload", {})),
         quality["quality_status"], json.dumps(quality["quality_flags"]), quality["is_training_eligible"]),
    )
    connection.execute(
        """INSERT INTO source_status (source, last_success_at, last_error, records_total, updated_at)
           VALUES (%s, %s, NULL, 1, %s)
           ON CONFLICT (source) DO UPDATE SET last_success_at = EXCLUDED.last_success_at,
             last_error = NULL, records_total = source_status.records_total + 1,
             updated_at = EXCLUDED.updated_at""",
        (source, utc_now(), utc_now()),
    )


def ingest_once() -> None:
    with db() as connection:
        zones = connection.execute("SELECT id, department, center_lat, center_lon FROM zones ORDER BY department").fetchall()
        for zone_id, department, latitude, longitude in zones:
            try:
                payload = http_json(URL, {
                    "latitude": latitude,
                    "longitude": longitude,
                    "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,surface_pressure,cloud_cover,uv_index",
                    "timezone": "UTC",
                })
                current = payload.get("current", {})
                observed_at = current.get("time")
                if not observed_at:
                    raise ValueError("Open-Meteo returned no current timestamp")
                persist_observation(connection, SOURCE, zone_id, department, latitude, longitude, {
                    "observed_at": observed_at,
                    "temperature_c": current.get("temperature_2m"),
                    "precipitation_mm": current.get("precipitation"),
                    "humidity_pct": current.get("relative_humidity_2m"),
                    "wind_kmh": current.get("wind_speed_10m"),
                    "pressure_hpa": current.get("surface_pressure"),
                    "cloud_pct": current.get("cloud_cover"),
                    "uv_index": current.get("uv_index"),
                    "source_payload": payload,
                })
                print(f"ingested {department} at {observed_at}")
            except Exception as error:
                print(f"ingestion failed for {department}: {error}")
                source_error(connection, SOURCE, error)
            optional_sources = []
            if enabled("NASA_POWER_ENABLED"):
                optional_sources.append((NASA_SOURCE, lambda: fetch_nasa_power_current(latitude, longitude, http_json, NASA_URL)))
            if enabled("OPENWEATHER_ENABLED"):
                api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
                if api_key:
                    optional_sources.append((OPENWEATHER_SOURCE, lambda: fetch_openweather_current(latitude, longitude, api_key, http_json, OPENWEATHER_URL)))
            for optional_source, fetch in optional_sources:
                try:
                    persist_observation(connection, optional_source, zone_id, department, latitude, longitude, fetch())
                    print(f"ingested {department} from {optional_source}")
                except Exception as error:
                    print(f"{optional_source} failed for {department}: {error}")
                    source_error(connection, optional_source, error)
        connection.commit()


if __name__ == "__main__":
    while True:
        try:
            ingest_once()
        except Exception:
            traceback.print_exc()
        sleep_interval("INGEST_INTERVAL_SECONDS")
