import unittest

from app.worker import level_for, norm, risk_score


class RiskTest(unittest.TestCase):
    def test_norm_is_bounded(self):
        self.assertEqual(norm(-10, 0, 100), 0)
        self.assertEqual(norm(110, 0, 100), 1)

    def test_alert_thresholds(self):
        self.assertEqual(level_for(0.1), "green")
        self.assertEqual(level_for(0.3), "yellow")
        self.assertEqual(level_for(0.6), "orange")
        self.assertEqual(level_for(0.8), "red")

    def test_score_uses_normalized_inputs(self):
        score = risk_score({"precipitation_mm": 50, "wind_kmh": 80, "humidity_pct": 100, "temperature_c": 40}, (0.4, 0.25, 0.2, 0.15))
        self.assertEqual(score, 1.0)


if __name__ == "__main__":
    unittest.main()

