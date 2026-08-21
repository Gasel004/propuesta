import unittest

import numpy as np

from app.predictor import FEATURES, HORIZONS, Predictor


class FakeModel:
    def __init__(self, output: np.ndarray) -> None:
        self.output = output
        self.input: np.ndarray | None = None

    def predict(self, input_values: np.ndarray, verbose: int = 0) -> np.ndarray:
        self.input = input_values
        return self.output


class PredictorTest(unittest.TestCase):
    def test_baseline_returns_all_horizons_and_features(self):
        predictor = Predictor()
        result = predictor.predict({feature: 1.0 for feature in FEATURES})
        self.assertEqual([item["horizon_hours"] for item in result["forecasts"]], HORIZONS)
        self.assertEqual(len(result["forecasts"]), 6)
        self.assertIn("temperature_c", result["forecasts"][0])
        self.assertIn("confidence_low", result["forecasts"][0])

    def test_trained_model_scales_input_and_restores_output(self):
        predictor = Predictor()
        predictor.model = FakeModel(np.zeros((1, len(HORIZONS), len(FEATURES)), dtype=np.float32))
        predictor.version = "lstm-test"
        predictor.metadata = {"lookback": 2}
        predictor.scaler_min = np.zeros(len(FEATURES), dtype=np.float32)
        predictor.scaler_max = np.full(len(FEATURES), 10.0, dtype=np.float32)

        result = predictor.predict({feature: 5.0 for feature in FEATURES}, sequence=[])

        self.assertIsNotNone(predictor.model.input)
        np.testing.assert_allclose(predictor.model.input, 0.5)
        self.assertEqual(result["model_version"], "lstm-test")
        self.assertEqual(result["forecasts"][0]["temperature_c"], 0.0)
        self.assertEqual(result["forecasts"][0]["pressure_hpa"], 0.0)

    def test_invalid_numeric_input_uses_zero(self):
        predictor = Predictor()
        values = predictor._values({"temperature_c": float("nan")})
        self.assertEqual(float(values[0]), 0.0)


if __name__ == "__main__":
    unittest.main()
