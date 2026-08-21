import json
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from app import ingest


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class FakeConnection:
    def __init__(self):
        self.calls = []
        self.committed = False

    def execute(self, statement, params=None):
        self.calls.append((statement, params))
        normalized = " ".join(statement.split()).lower()
        if normalized.startswith("select id, department"):
            return FakeResult([("zone-1", "Guatemala", 14.6349, -90.5069)])
        if normalized.startswith("select id from stations"):
            return FakeResult([("station-1",)])
        return FakeResult([])

    def commit(self):
        self.committed = True


def fake_db(connection):
    @contextmanager
    def context():
        yield connection

    return context()


class IngestionTest(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "current": {
                "time": "2026-08-16T19:00",
                "temperature_2m": 27.0,
                "precipitation": 0.2,
                "relative_humidity_2m": 55,
                "wind_speed_10m": 12.6,
                "surface_pressure": 860.0,
                "cloud_cover": 34,
                "uv_index": 6.65,
            }
        }

    def test_ingest_persists_observation_and_payload(self):
        connection = FakeConnection()
        with patch.object(ingest, "db", side_effect=lambda: fake_db(connection)), patch.object(
            ingest, "http_json", return_value=self.payload
        ):
            ingest.ingest_once()

        observation_call = next(call for call in connection.calls if "INSERT INTO observations" in call[0])
        params = observation_call[1]
        self.assertEqual(params[1], "station-1")
        self.assertEqual(json.loads(params[9]), self.payload)
        self.assertTrue(connection.committed)

    def test_ingest_records_source_error_without_aborting_cycle(self):
        connection = FakeConnection()
        with patch.object(ingest, "db", side_effect=lambda: fake_db(connection)), patch.object(
            ingest, "http_json", side_effect=TimeoutError("simulated provider timeout")
        ):
            ingest.ingest_once()

        error_call = next(
            call for call in connection.calls
            if "INSERT INTO source_status" in call[0] and "last_error" in call[0]
        )
        self.assertIn("simulated provider timeout", error_call[1][1])
        self.assertTrue(connection.committed)


if __name__ == "__main__":
    unittest.main()
