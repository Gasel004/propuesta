import unittest

from app.scientific import alert_level, idw_estimate, validate_observation


class ScientificQualityTest(unittest.TestCase):
    def test_valid_observation_is_training_eligible(self):
        result = validate_observation({
            "observed_at": "2026-08-20T12:00:00Z",
            "temperature_c": 24,
            "precipitation_mm": 2,
            "humidity_pct": 65,
            "wind_kmh": 12,
            "pressure_hpa": 850,
            "cloud_pct": 30,
            "uv_index": 5,
        })

        self.assertEqual(result["quality_status"], "valid")
        self.assertTrue(result["is_training_eligible"])
        self.assertEqual(result["quality_flags"], [])

    def test_physical_range_error_is_rejected(self):
        result = validate_observation({
            "observed_at": "2026-08-20T12:00:00Z",
            "temperature_c": 120,
            "humidity_pct": 50,
        })

        self.assertEqual(result["quality_status"], "rejected")
        self.assertFalse(result["is_training_eligible"])
        self.assertTrue(any(flag["code"] == "physical_range" for flag in result["quality_flags"]))

    def test_missing_value_is_flagged_but_not_rejected(self):
        result = validate_observation({
            "observed_at": "2026-08-20T12:00:00Z",
            "temperature_c": 24,
        })

        self.assertEqual(result["quality_status"], "flagged")
        self.assertTrue(result["is_training_eligible"])


class IdwTest(unittest.TestCase):
    def test_exact_station_returns_station_value(self):
        result = idw_estimate([
            {"latitude": 14.6, "longitude": -90.5, "value": 25},
            {"latitude": 14.7, "longitude": -90.4, "value": 35},
        ], 14.6, -90.5)

        self.assertEqual(result["value"], 25.0)
        self.assertEqual(result["station_count"], 2)

    def test_idw_uses_multiple_points(self):
        result = idw_estimate([
            {"latitude": 14.6, "longitude": -90.5, "value": 20},
            {"latitude": 14.6, "longitude": -90.4, "value": 30},
        ], 14.6, -90.45)

        self.assertAlmostEqual(float(result["value"]), 25.0, places=2)

    def test_alert_thresholds_are_ordered(self):
        self.assertEqual([alert_level(score) for score in (0.1, 0.3, 0.6, 0.8)], ["green", "yellow", "orange", "red"])


if __name__ == "__main__":
    unittest.main()
