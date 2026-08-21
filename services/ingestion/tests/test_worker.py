import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import patch

from app import worker


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self):
        self.alert_keys = set()
        self.committed = False
        self.prediction_inserts = 0

    def execute(self, statement, params=None):
        normalized = " ".join(statement.split()).lower()
        if normalized.startswith("select id, department"):
            return FakeResult([("zone-1", "Guatemala")])
        if normalized.startswith("select o.temperature_c"):
            return FakeResult([(27.0, 50.0, 60.0, 10.0, 860.0, 30.0, 5.0)])
        if normalized.startswith("select alpha_p"):
            return FakeResult([(0.4, 0.25, 0.2, 0.15)])
        if normalized.startswith("insert into predictions"):
            self.prediction_inserts += 1
            return FakeResult([])
        if normalized.startswith("insert into alerts"):
            dedupe_key = params[7]
            if dedupe_key in self.alert_keys:
                return FakeResult([])
            self.alert_keys.add(dedupe_key)
            return FakeResult([("alert-1",)])
        return FakeResult([])

    def commit(self):
        self.committed = True


def fake_db(connection):
    @contextmanager
    def context():
        yield connection

    return context()


class WorkerTest(unittest.TestCase):
    def test_alert_is_published_once_for_repeated_cycle(self):
        connection = FakeConnection()
        prediction = {
            "horizon_hours": 1,
            "temperature_c": 40.0,
            "precipitation_mm": 50.0,
            "humidity_pct": 100.0,
            "wind_kmh": 80.0,
            "pressure_hpa": 860.0,
            "cloud_pct": 100.0,
            "uv_index": 10.0,
            "confidence_low": {},
            "confidence_high": {},
        }
        generated_at = datetime(2026, 8, 16, 19, 0, tzinfo=timezone.utc)

        with patch.object(worker, "db", side_effect=lambda: fake_db(connection)), patch.object(
            worker, "ml_predict", return_value={"model_version": "test-model", "forecasts": [prediction]}
        ), patch.object(worker, "utc_now", return_value=generated_at), patch.object(
            worker, "publish_alert"
        ) as publish_alert:
            worker.process_once()
            worker.process_once()

        self.assertEqual(connection.prediction_inserts, 2)
        self.assertEqual(len(connection.alert_keys), 1)
        self.assertEqual(publish_alert.call_count, 1)
        self.assertTrue(connection.committed)


if __name__ == "__main__":
    unittest.main()
