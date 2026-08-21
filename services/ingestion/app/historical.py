"""Carga series horarias históricas de Open-Meteo Archive.

Ejemplo:
  python -m app.historical --start 2021-01-01 --end 2025-12-31
"""
import argparse
import json
import os
from datetime import date, datetime, timedelta, timezone

from app.common import db, http_json, utc_now
from app.scientific import validate_observation

SOURCE = "open-meteo-archive"
URL = os.getenv("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive")
HOURLY = "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,surface_pressure,cloud_cover,shortwave_radiation"
MAX_CHUNK_DAYS = 31


def parse_date(value: str) -> str:
    date.fromisoformat(value)
    return value


def uv_from_radiation(value):
    if value is None:
        return None
    return round(max(0.0, min(14.0, float(value) * 0.025)), 3)


def load_once(start: str, end: str) -> int:
    start_date = date.fromisoformat(start)
    end_date = date.fromisoformat(end)
    if (end_date - start_date).days > MAX_CHUNK_DAYS:
        total = 0
        chunk_start = start_date
        while chunk_start <= end_date:
            chunk_end = min(chunk_start + timedelta(days=MAX_CHUNK_DAYS - 1), end_date)
            total += load_once(chunk_start.isoformat(), chunk_end.isoformat())
            chunk_start = chunk_end + timedelta(days=1)
        return total

    total = 0
    with db() as connection:
        zones = connection.execute("SELECT id, department, center_lat, center_lon FROM zones ORDER BY department").fetchall()
        for zone_id, department, latitude, longitude in zones:
            payload = http_json(URL, {
                "latitude": latitude,
                "longitude": longitude,
                "start_date": start,
                "end_date": end,
                "hourly": HOURLY,
                "timezone": "UTC",
            })
            hourly = payload.get("hourly", {})
            timestamps = hourly.get("time", [])
            if not timestamps:
                raise ValueError(f"Open-Meteo Archive returned no timestamps for {department}")

            station = connection.execute(
                """INSERT INTO stations (source, external_id, zone_id, location)
                   VALUES (%s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)
                   ON CONFLICT (source, external_id) DO UPDATE SET zone_id = EXCLUDED.zone_id
                   RETURNING id""",
                (SOURCE, f"center-{department}", zone_id, longitude, latitude),
            ).fetchone()
            station_id = station[0] if station else connection.execute(
                "SELECT id FROM stations WHERE source = %s AND external_id = %s",
                (SOURCE, f"center-{department}"),
            ).fetchone()[0]

            rows = []
            for index, timestamp in enumerate(timestamps):
                parsed_timestamp = datetime.fromisoformat(timestamp)
                if parsed_timestamp.tzinfo is None:
                    parsed_timestamp = parsed_timestamp.replace(tzinfo=timezone.utc)
                else:
                    parsed_timestamp = parsed_timestamp.astimezone(timezone.utc)
                observed_at = parsed_timestamp.isoformat()
                radiation = hourly.get("shortwave_radiation", [None] * len(timestamps))[index]
                rows.append((
                    observed_at,
                    station_id,
                    hourly.get("temperature_2m", [None] * len(timestamps))[index],
                    hourly.get("precipitation", [None] * len(timestamps))[index],
                    hourly.get("relative_humidity_2m", [None] * len(timestamps))[index],
                    hourly.get("wind_speed_10m", [None] * len(timestamps))[index],
                    hourly.get("surface_pressure", [None] * len(timestamps))[index],
                    hourly.get("cloud_cover", [None] * len(timestamps))[index],
                    uv_from_radiation(radiation),
                    json.dumps({"source": SOURCE, "start": start, "end": end}),
                ))

            quality_rows = []
            for row in rows:
                quality = validate_observation({
                    "observed_at": row[0],
                    "temperature_c": row[2],
                    "precipitation_mm": row[3],
                    "humidity_pct": row[4],
                    "wind_kmh": row[5],
                    "pressure_hpa": row[6],
                    "cloud_pct": row[7],
                    "uv_index": row[8],
                })
                quality_rows.append(row + (
                    quality["quality_status"],
                    json.dumps(quality["quality_flags"]),
                    quality["is_training_eligible"],
                ))

            with connection.cursor() as cursor:
                cursor.executemany(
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
                    quality_rows,
                )
            total += len(rows)
            connection.execute(
                """INSERT INTO source_status (source, last_success_at, last_error, records_total, updated_at)
                   VALUES (%s, %s, NULL, %s, %s)
                   ON CONFLICT (source) DO UPDATE SET last_success_at = EXCLUDED.last_success_at,
                     last_error = NULL, records_total = source_status.records_total + EXCLUDED.records_total,
                     updated_at = EXCLUDED.updated_at""",
                (SOURCE, utc_now(), len(rows), utc_now()),
            )
            print(f"loaded {len(rows)} historical rows for {department}")
        connection.commit()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga histórica horaria desde Open-Meteo Archive")
    parser.add_argument("--start", required=True, type=parse_date, help="Fecha inicial YYYY-MM-DD")
    parser.add_argument("--end", required=True, type=parse_date, help="Fecha final YYYY-MM-DD")
    args = parser.parse_args()
    if args.start > args.end:
        raise SystemExit("--start no puede ser posterior a --end")
    print(f"loaded {load_once(args.start, args.end)} rows in total")


if __name__ == "__main__":
    main()
