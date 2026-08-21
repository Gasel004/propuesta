import json
import os
import urllib.error
import urllib.request
from datetime import timedelta

import redis

from app.common import db, http_json, sleep_interval, utc_now
from app.scientific import alert_level, normalize, risk_score

ML_URL = os.getenv("ML_URL", "http://ml:8000")
HORIZONS = [1, 6, 12, 24, 48, 72]


norm = normalize
level_for = alert_level


def ml_predict(latest: dict) -> dict:
    body = json.dumps({"latest": latest, "sequence": []}).encode("utf-8")
    request = urllib.request.Request(f"{ML_URL}/predict", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def publish_alert(alert_id: str, department: str, level: str, score: float) -> None:
    try:
        client = redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"))
        client.xadd("climasense:alerts", {"id": alert_id, "department": department, "level": level, "score": str(score)}, maxlen=1000, approximate=True)
        client.close()
    except Exception as error:
        print(f"redis alert publication skipped: {error}")


def process_once() -> None:
    issued_at = utc_now()
    with db() as connection:
        zones = connection.execute("SELECT id, department FROM zones ORDER BY department").fetchall()
        for zone_id, department in zones:
            row = connection.execute(
                """SELECT o.temperature_c, o.precipitation_mm, o.humidity_pct, o.wind_kmh,
                   o.pressure_hpa, o.cloud_pct, o.uv_index
                   FROM observations o JOIN stations s ON s.id = o.station_id
                   WHERE s.zone_id = %s
                     AND o.is_training_eligible = TRUE
                   ORDER BY o.observed_at DESC,
                     CASE s.source
                       WHEN 'open-meteo' THEN 0
                       WHEN 'openweather' THEN 1
                       WHEN 'nasa-power' THEN 2
                       WHEN 'open-meteo-archive' THEN 3
                       ELSE 9
                     END,
                     s.source
                   LIMIT 1""", (zone_id,)
            ).fetchone()
            if not row:
                continue
            latest = {"temperature_c": row[0], "precipitation_mm": row[1], "humidity_pct": row[2],
                      "wind_kmh": row[3], "pressure_hpa": row[4], "cloud_pct": row[5], "uv_index": row[6]}
            result = ml_predict(latest)
            config = connection.execute("SELECT alpha_p, alpha_v, alpha_h, alpha_t FROM alert_config WHERE zone_id = %s", (zone_id,)).fetchone() or (0.4, 0.25, 0.2, 0.15)
            for forecast in result["forecasts"]:
                horizon = int(forecast["horizon_hours"])
                valid_at = issued_at + timedelta(hours=horizon)
                connection.execute(
                    """INSERT INTO predictions (issued_at, valid_at, zone_id, horizon_hours,
                      temperature_c, precipitation_mm, humidity_pct, wind_kmh, pressure_hpa,
                      cloud_pct, uv_index, confidence_low, confidence_high, model_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (issued_at, zone_id, horizon_hours) DO NOTHING""",
                    (issued_at, valid_at, zone_id, horizon, forecast.get("temperature_c"), forecast.get("precipitation_mm"),
                     forecast.get("humidity_pct"), forecast.get("wind_kmh"), forecast.get("pressure_hpa"), forecast.get("cloud_pct"),
                     forecast.get("uv_index"), json.dumps(forecast.get("confidence_low", {})), json.dumps(forecast.get("confidence_high", {})), result["model_version"]),
                )
                score = risk_score(forecast, config)
                level = level_for(score)
                dedupe_key = f"{zone_id}:{valid_at.isoformat()}:{level}"
                alert = connection.execute(
                    """INSERT INTO alerts (zone_id, level, score, title, message, valid_from, valid_until, dedupe_key, metadata)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (dedupe_key) DO NOTHING RETURNING id""",
                    (zone_id, level, score, f"Nivel {level} para {department}",
                     f"IRC estimado {score:.2f}; predicción a {horizon} horas. Consulte fuentes oficiales para decisiones de emergencia.",
                     issued_at, valid_at, dedupe_key, json.dumps({"horizon_hours": horizon, "model_version": result["model_version"]})),
                ).fetchone()
                if alert and level != "green":
                    publish_alert(str(alert[0]), department, level, score)
        connection.commit()
    print(f"prediction cycle completed at {issued_at.isoformat()}")


if __name__ == "__main__":
    while True:
        try:
            process_once()
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"prediction cycle failed: {error}")
        except Exception as error:
            print(f"prediction cycle failed: {error}")
        sleep_interval("PREDICTION_INTERVAL_SECONDS")
