"""Load confirmed climate events from a CSV into risk_events.

Required columns: department, occurred_at, event_type, severity, source.
Optional: confirmed, precipitation_mm, wind_kmh, temperature_c, notes.
"""
import argparse
import csv
import json
import os

import psycopg


def as_bool(value: str | None) -> bool:
    return str(value or "true").lower() in {"1", "true", "yes", "si"}


def as_float(value: str | None):
    return None if value in {None, ""} else float(value)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection, open(args.input, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"department", "occurred_at", "event_type", "severity", "source"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"CSV de eventos incompleto: faltan {', '.join(sorted(missing))}")
        inserted = 0
        for row in reader:
            zone = connection.execute("SELECT id FROM zones WHERE department = %s", (row["department"],)).fetchone()
            if not zone:
                raise SystemExit(f"Departamento no encontrado: {row['department']}")
            result = connection.execute("""
              INSERT INTO risk_events (zone_id, occurred_at, event_type, severity, confirmed, source,
                precipitation_mm, wind_kmh, temperature_c, notes, metadata)
              SELECT %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
              WHERE NOT EXISTS (
                SELECT 1 FROM risk_events WHERE zone_id = %s AND occurred_at = %s
                  AND event_type = %s AND source = %s
              ) RETURNING id
            """, (zone[0], row["occurred_at"], row["event_type"], row["severity"], as_bool(row.get("confirmed")), row["source"],
                   as_float(row.get("precipitation_mm")), as_float(row.get("wind_kmh")), as_float(row.get("temperature_c")),
                   row.get("notes"), json.dumps({"import": args.input}), zone[0], row["occurred_at"], row["event_type"], row["source"])).fetchone()
            inserted += int(result is not None)
        connection.commit()
        print(f"eventos insertados: {inserted}")


if __name__ == "__main__":
    main()

