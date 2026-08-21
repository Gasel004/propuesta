import unittest
from contextlib import contextmanager
from unittest.mock import patch

from app import historical


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class FakeConnection:
    def __init__(self):
        self.rows = []
        self.committed = False

    def execute(self, statement, params=None):
        normalized = " ".join(statement.split()).lower()
        if normalized.startswith("select id, department"):
            return FakeResult([("zone-1", "Guatemala", 14.6, -90.5)])
        if normalized.startswith("insert into stations"):
            return FakeResult([("archive-station",)])
        return FakeResult([])

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.committed = True


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        return False

    def executemany(self, _statement, rows):
        self.connection.rows.extend(rows)


def fake_db(connection):
    @contextmanager
    def context():
        yield connection

    return context()


class HistoricalTest(unittest.TestCase):
    def test_archive_rows_are_converted_to_observations(self):
        connection = FakeConnection()
        payload = {
            "hourly": {
                "time": ["2025-01-01T00:00", "2025-01-01T01:00"],
                "temperature_2m": [20.0, 20.5],
                "relative_humidity_2m": [70, 71],
                "precipitation": [0, 0.2],
                "wind_speed_10m": [5, 6],
                "surface_pressure": [850, 851],
                "cloud_cover": [40, 45],
                "shortwave_radiation": [400, 0],
            }
        }

        with patch.object(historical, "db", side_effect=lambda: fake_db(connection)), patch.object(
            historical, "http_json", return_value=payload
        ):
            total = historical.load_once("2025-01-01", "2025-01-01")

        self.assertEqual(total, 2)
        self.assertEqual(len(connection.rows), 2)
        self.assertEqual(connection.rows[0][0], "2025-01-01T00:00:00+00:00")
        self.assertEqual(connection.rows[0][8], 10.0)
        self.assertTrue(connection.committed)


if __name__ == "__main__":
    unittest.main()
